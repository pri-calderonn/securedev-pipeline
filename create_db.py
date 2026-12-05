import os
import sqlite3

from werkzeug.security import generate_password_hash

# V10: las contraseñas iniciales vienen del entorno, no del código
ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', 'Cambiar-Esto-123!')
USER_PASSWORD = os.environ.get('USER_PASSWORD', 'Cambiar-Esto-456!')

conn = sqlite3.connect('database.db')
c = conn.cursor()

c.execute('''
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL UNIQUE,
        password TEXT NOT NULL,
        role TEXT NOT NULL
    )
''')

# V2: hash con sal (werkzeug), distinto en cada ejecución
for username, pwd, role in (('admin', ADMIN_PASSWORD, 'admin'),
                            ('user', USER_PASSWORD, 'user')):
    c.execute(
        'INSERT OR IGNORE INTO users (username, password, role) '
        'VALUES (?, ?, ?)',
        (username, generate_password_hash(pwd), role))

c.execute('''
    CREATE TABLE IF NOT EXISTS tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        task TEXT NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users (id)
    )
''')

conn.commit()
conn.close()

print("Base de datos y tablas creadas con éxito.")