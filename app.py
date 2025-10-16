from flask import Flask, g, render_template_string, request, redirect, url_for, session, flash, abort
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
import os

APP_SECRET = os.environ.get('APP_SECRET', 'dev-secret-change-me')
ADMIN_EMAIL = os.environ.get('ADMIN_EMAIL', 'ertugrulyardim00@gmail.com')
ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', '144640')
DB_PATH = os.path.join(os.path.dirname(__file__), 'school.db')

app = Flask(__name__)
app.secret_key = APP_SECRET

def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DB_PATH)
        db.row_factory = sqlite3.Row
    return db

def query_db(query, args=(), one=False):
    cur = get_db().execute(query, args)
    rv = cur.fetchall()
    cur.close()
    return (rv[0] if rv else None) if one else rv

def init_db():
    db = get_db()
    db.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT UNIQUE,
        password TEXT,
        role TEXT,
        name TEXT
    );
    CREATE TABLE IF NOT EXISTS students (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        first_name TEXT,
        last_name TEXT,
        school_number TEXT,
        class TEXT
    );
    CREATE TABLE IF NOT EXISTS results (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER,
        exam_name TEXT,
        score REAL,
        created_at TEXT,
        FOREIGN KEY(student_id) REFERENCES students(id)
    );
    """)
    db.commit()
    admin = query_db('SELECT * FROM users WHERE email = ?', (ADMIN_EMAIL,), one=True)
    if not admin:
        db.execute('INSERT INTO users (email, password, role, name) VALUES (?, ?, ?, ?)',
                   (ADMIN_EMAIL, generate_password_hash(ADMIN_PASSWORD), 'admin', 'Admin'))
        db.commit()

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()

BASE = """<!doctype html><html lang='tr'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width, initial-scale=1'><title>{{ title or 'Okul Deneme Sistemi' }}</title><link href='https://cdn.jsdelivr.net/npm/bootstrap@5.3.2/dist/css/bootstrap.min.css' rel='stylesheet'></head><body class='bg-light'><nav class='navbar navbar-expand-lg navbar-light bg-white shadow-sm mb-4'><div class='container'><a class='navbar-brand' href='{{ url_for('index') }}'>Deneme Sistemi</a>{% if session.get('user') %}<div><span class='me-2'>{{ session.user_name }}</span><a class='btn btn-outline-secondary btn-sm' href='{{ url_for('logout') }}'>Çıkış</a></div>{% endif %}</div></nav><div class='container'>{% with messages = get_flashed_messages() %}{% if messages %}{% for m in messages %}<div class='alert alert-info'>{{ m }}</div>{% endfor %}{% endif %}{% endwith %}{{ body|safe }}</div></body></html>"""

INDEX = """<div class='row justify-content-center'><div class='col-md-6'><div class='card shadow-sm'><div class='card-body'><h5 class='card-title mb-3'>Giriş</h5><form method='post' action='{{ url_for('login') }}'><div class='mb-3'><label class='form-label'>E-posta</label><input class='form-control' name='email' required></div><div class='mb-3'><label class='form-label'>Parola</label><input type='password' class='form-control' name='password' required></div><button class='btn btn-primary'>Giriş Yap</button></form><hr><p class='text-muted small'>Yönetici veya öğrenci hesabı ile giriş yapabilirsiniz.</p></div></div></div></div>"""

@app.before_first_request
def setup():
    init_db()

@app.route('/')
def index():
    return render_template_string(BASE.replace('{{ body|safe }}','{{ body|safe }}'), title='Giriş', body=INDEX)

@app.route('/login', methods=['POST'])
def login():
    email = request.form.get('email', '').strip()
    password = request.form.get('password', '').strip()
    user = query_db('SELECT * FROM users WHERE email = ?', (email,), one=True)
    if not user:
        flash('Kullanıcı bulunamadı.')
        return redirect(url_for('index'))
    if not check_password_hash(user['password'], password):
        flash('Parola hatalı.')
        return redirect(url_for('index'))
    session['user'] = user['id']
    session['role'] = user['role']
    session['user_name'] = user['name'] or user['email']
    if user['role'] == 'admin':
        return redirect(url_for('admin_dashboard'))
    return redirect(url_for('student_dashboard'))

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

@app.route('/admin')
def admin_dashboard():
    if session.get('role') != 'admin': abort(403)
    students = query_db('SELECT * FROM students ORDER BY id DESC')
    body = '<div class="d-flex justify-content-between align-items-center mb-3"><h4>Yönetici Paneli</h4><a class="btn btn-success" href="/admin/student/add">Öğrenci Ekle</a></div>'
    body += '<table class="table table-striped"><thead><tr><th>#</th><th>İsim</th><th>Soyisim</th><th>Okul No</th><th>Sınıf</th></tr></thead><tbody>'
    for s in students:
        body += f"<tr><td>{s['id']}</td><td>{s['first_name']}</td><td>{s['last_name']}</td><td>{s['school_number']}</td><td>{s['class']}</td></tr>"
    body += '</tbody></table>'
    return render_template_string(BASE, title='Yönetici Paneli', body=body)

@app.route('/student')
def student_dashboard():
    uid = session.get('user')
    if not uid:
        return redirect(url_for('index'))
    user = query_db('SELECT * FROM users WHERE id = ?', (uid,), one=True)
    if not user:
        return redirect(url_for('index'))
    if user['role'] == 'admin':
        return redirect(url_for('admin_dashboard'))
    body = '<h4>Öğrenci Paneli</h4><p>Henüz sonuç yok.</p>'
    return render_template_string(BASE, title='Öğrenci Paneli', body=body)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))
