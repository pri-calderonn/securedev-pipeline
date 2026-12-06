import logging
import os
import sqlite3

from flask import (Flask, request, render_template_string, session,
                   redirect, url_for)
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import check_password_hash
from prometheus_client import Counter
from prometheus_flask_exporter import PrometheusMetrics

# V8: logging con formato; nunca se registran contraseñas
logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s %(levelname)s %(message)s')
logger = logging.getLogger('taskapp')

app = Flask(__name__)
# V9: la clave viene del entorno; si no existe, se genera una aleatoria
app.secret_key = os.environ.get('SECRET_KEY') or os.urandom(24)

# V7: flags de la cookie de sesión
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Lax',
    SESSION_COOKIE_SECURE=os.environ.get('COOKIE_SECURE', '0') == '1',
)

# V5: protección CSRF en todos los POST
csrf = CSRFProtect(app)

# Metricas para Prometheus (endpoint /metrics)
metrics = PrometheusMetrics(app)
LOGIN_OK = Counter('login_ok_total', 'Logins exitosos')
LOGIN_FAILED = Counter('login_failed_total', 'Intentos de login fallidos')

MAX_TASK_LEN = 200  # V11: límite de entrada

LOGIN_FORM = '''
<form method="post">
    <input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
    Username: <input type="text" name="username"><br>
    Password: <input type="password" name="password"><br>
    <input type="submit" value="Login">
</form>
'''


def get_db_connection():
    conn = sqlite3.connect('database.db')
    conn.row_factory = sqlite3.Row
    return conn


# V6: cabeceras de seguridad en todas las respuestas
@app.after_request
def set_security_headers(resp):
    resp.headers['X-Content-Type-Options'] = 'nosniff'
    resp.headers['X-Frame-Options'] = 'DENY'
    resp.headers['Content-Security-Policy'] = (
        "default-src 'self'; frame-ancestors 'none'; form-action 'self'; base-uri 'self'")
    resp.headers['Referrer-Policy'] = 'no-referrer'
    resp.headers['Permissions-Policy'] = (
        'geolocation=(), camera=(), microphone=()')
    resp.headers['Cache-Control'] = 'no-store'

    resp.headers['Cross-Origin-Embedder-Policy'] = 'require-corp'
    resp.headers['Cross-Origin-Opener-Policy'] = 'same-origin'
    resp.headers['Cross-Origin-Resource-Policy'] = 'same-origin'
    return resp


@app.route('/')
def index():
    return 'Welcome to the Task Manager Application!'


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '')
        password = request.form.get('password', '')

        # V1: consulta parametrizada; la contraseña nunca entra al SQL
        conn = get_db_connection()
        user = conn.execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()
        conn.close()

        # V2: verificación del hash con sal
        if user and check_password_hash(user['password'], password):
            session.clear()
            session['user_id'] = user['id']
            session['role'] = user['role']
            LOGIN_OK.inc()
            logger.info('login_ok user_id=%s ip=%s',
                        user['id'], request.remote_addr)
            return redirect(url_for('dashboard'))

        logger.warning('login_failed username=%r ip=%s',
                       username, request.remote_addr)
        LOGIN_FAILED.inc()
        return 'Invalid credentials!', 401
    return render_template_string(LOGIN_FORM)


@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    user_id = session['user_id']
    conn = get_db_connection()
    tasks = conn.execute(
        "SELECT * FROM tasks WHERE user_id = ?", (user_id,)).fetchall()
    conn.close()

    return render_template_string('''
        <h1>Welcome, user {{ user_id }}!</h1>
        <form action="/add_task" method="post">
            <input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
            <input type="text" name="task" placeholder="New task" maxlength="200"><br>
            <input type="submit" value="Add Task">
        </form>
        <h2>Your Tasks</h2>
        <ul>
        {% for task in tasks %}
            <li>{{ task['task'] }}
                <form action="/delete_task/{{ task['id'] }}" method="post">
                    <input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
                    <input type="submit" value="Delete">
                </form>
            </li>
        {% endfor %}
        </ul>
    ''', user_id=user_id, tasks=tasks)


@app.route('/add_task', methods=['POST'])
def add_task():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    task = request.form.get('task', '').strip()
    if not task or len(task) > MAX_TASK_LEN:
        return 'Invalid task', 400

    user_id = session['user_id']
    conn = get_db_connection()
    conn.execute(
        "INSERT INTO tasks (user_id, task) VALUES (?, ?)", (user_id, task))
    conn.commit()
    conn.close()

    return redirect(url_for('dashboard'))


# V5: solo POST (GET devuelve 405)
@app.route('/delete_task/<int:task_id>', methods=['POST'])
def delete_task(task_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    # V4 (IDOR): solo se puede borrar una tarea propia
    conn = get_db_connection()
    conn.execute("DELETE FROM tasks WHERE id = ? AND user_id = ?",
                 (task_id, session['user_id']))
    conn.commit()
    conn.close()

    return redirect(url_for('dashboard'))


@app.route('/admin')
def admin():
    if 'user_id' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))

    return 'Welcome to the admin panel!'


if __name__ == '__main__':
    app.run(debug=False)  # V3: sin modo debug