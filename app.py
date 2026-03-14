from flask import Flask, request, jsonify, session, send_from_directory, redirect
from flask_cors import CORS
import sqlite3, hashlib, os, re

app = Flask(__name__)
app.secret_key = 'ccs-sit-in-secret-2026'
CORS(app, supports_credentials=True, origins=[
    'null', 'http://localhost', 'http://127.0.0.1',
    'http://127.0.0.1:5000', 'http://localhost:5000'
])

BASE = os.path.dirname(os.path.abspath(__file__))
DB   = os.path.join(BASE, 'ccs.db')

# ══════════════════════════════════════════════════════════
#  STATIC FILE SERVING
# ══════════════════════════════════════════════════════════

@app.route('/')
def index():
    return redirect('/login-register/index.html')

@app.route('/page/<path:filename>')
def serve_page(filename):
    return send_from_directory(os.path.join(BASE, 'page'), filename)

@app.route('/login-register/<path:filename>')
def serve_login(filename):
    return send_from_directory(os.path.join(BASE, 'login-register'), filename)

@app.route('/admin/<path:filename>')
def serve_admin(filename):
    return send_from_directory(os.path.join(BASE, 'admin'), filename)

@app.route('/css/<path:filename>')
def serve_css(filename):
    return send_from_directory(os.path.join(BASE, 'css'), filename)

@app.route('/js/<path:filename>')
def serve_js(filename):
    return send_from_directory(os.path.join(BASE, 'js'), filename)

@app.route('/images/<path:filename>')
def serve_images(filename):
    return send_from_directory(os.path.join(BASE, 'images'), filename)

# ══════════════════════════════════════════════════════════
#  DB INIT
# ══════════════════════════════════════════════════════════

def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as conn:
        conn.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id                INTEGER PRIMARY KEY AUTOINCREMENT,
                id_number         TEXT    UNIQUE,
                lastname          TEXT    NOT NULL,
                firstname         TEXT    NOT NULL,
                middlename        TEXT,
                fullname          TEXT    NOT NULL,
                email             TEXT    NOT NULL UNIQUE,
                password          TEXT    NOT NULL,
                course            TEXT    NOT NULL,
                level             TEXT    NOT NULL,
                remaining_session INTEGER NOT NULL DEFAULT 30,
                created           DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        conn.execute('''
            CREATE TABLE IF NOT EXISTS sitin (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id   INTEGER NOT NULL,
                id_number TEXT,
                fullname  TEXT,
                purpose   TEXT,
                lab       TEXT,
                session   INTEGER,
                status    TEXT DEFAULT 'Active',
                created   DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        ''')
        conn.execute('''
            CREATE TABLE IF NOT EXISTS announcements (
                id      INTEGER PRIMARY KEY AUTOINCREMENT,
                author  TEXT NOT NULL DEFAULT 'CCS Admin',
                content TEXT NOT NULL,
                created DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        conn.execute('''
            CREATE TABLE IF NOT EXISTS admins (
                id       INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password TEXT NOT NULL
            )
        ''')
        try:
            conn.execute(
                'INSERT INTO admins (username, password) VALUES (?,?)',
                ('admin', hashlib.sha256('admin123'.encode()).hexdigest())
            )
        except sqlite3.IntegrityError:
            pass
        conn.commit()

init_db()

def hash_pw(pw):
    return hashlib.sha256(pw.encode()).hexdigest()

def valid_email(email):
    return re.match(r'^[^\s@]+@[^\s@]+\.[^\s@]+$', email)

# ══════════════════════════════════════════════════════════
#  STUDENT AUTH
# ══════════════════════════════════════════════════════════

@app.route('/api/register', methods=['POST'])
def register():
    data       = request.get_json()
    id_number  = data.get('id_number',  '').strip()
    lastname   = data.get('lastname',   '').strip()
    firstname  = data.get('firstname',  '').strip()
    middlename = data.get('middlename', '').strip()
    email      = data.get('email',      '').strip().lower()
    password   = data.get('password',   '')
    confirm    = data.get('confirm',    '')
    course     = data.get('course',     '').strip()
    level      = data.get('level',      '').strip()

    # Build fullname: Lastname, Firstname Middlename
    fullname = f'{lastname}, {firstname}'
    if middlename:
        fullname += f' {middlename}'

    errors = {}
    if not id_number:            errors['id_number']  = 'Student ID is required.'
    if not lastname:             errors['lastname']   = 'Last name is required.'
    if not firstname:            errors['firstname']  = 'First name is required.'
    if not email:                errors['email']      = 'Email is required.'
    elif not valid_email(email): errors['email']      = 'Enter a valid email.'
    if len(password) < 6:        errors['password']   = 'At least 6 characters required.'
    if password != confirm:      errors['confirm']    = 'Passwords do not match.'
    if not course:               errors['course']     = 'Please select a course.'
    if not level:                errors['level']      = 'Please select a year level.'
    if errors:
        return jsonify({'success': False, 'errors': errors}), 400

    try:
        with get_db() as conn:
            conn.execute(
                '''INSERT INTO users
                   (id_number, lastname, firstname, middlename, fullname, email, password, course, level)
                   VALUES (?,?,?,?,?,?,?,?,?)''',
                (id_number, lastname, firstname, middlename or None,
                 fullname, email, hash_pw(password), course, level)
            )
            conn.commit()
        return jsonify({'success': True, 'message': f'Account created for {fullname}! You can now log in.'})
    except sqlite3.IntegrityError:
        return jsonify({'success': False, 'errors': {'email': 'Email or Student ID already registered.'}}), 400


@app.route('/api/login', methods=['POST'])
def login():
    data     = request.get_json()
    email    = data.get('email',    '').strip().lower()
    password = data.get('password', '')

    errors = {}
    if not email:                errors['email']    = 'Email is required.'
    elif not valid_email(email): errors['email']    = 'Enter a valid email.'
    if not password:             errors['password'] = 'Password is required.'
    if errors:
        return jsonify({'success': False, 'errors': errors}), 400

    with get_db() as conn:
        user = conn.execute(
            'SELECT * FROM users WHERE email=? AND password=?',
            (email, hash_pw(password))
        ).fetchone()

    if not user:
        return jsonify({'success': False, 'errors': {'password': 'Incorrect email or password.'}}), 401

    session['user_id'] = user['id']
    return jsonify({'success': True, 'user': {
        'id':                user['id'],
        'id_number':         user['id_number'],
        'fullname':          user['fullname'],
        'lastname':          user['lastname'],
        'firstname':         user['firstname'],
        'middlename':        user['middlename'],
        'email':             user['email'],
        'course':            user['course'],
        'level':             user['level'],
        'remaining_session': user['remaining_session']
    }})


@app.route('/api/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'success': True})


@app.route('/api/me', methods=['GET'])
def me():
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'success': False, 'message': 'Not logged in.'}), 401
    with get_db() as conn:
        user = conn.execute('SELECT * FROM users WHERE id=?', (user_id,)).fetchone()
    if not user:
        return jsonify({'success': False, 'message': 'User not found.'}), 404
    return jsonify({'success': True, 'user': {
        'id':                user['id'],
        'id_number':         user['id_number'],
        'fullname':          user['fullname'],
        'lastname':          user['lastname'],
        'firstname':         user['firstname'],
        'middlename':        user['middlename'],
        'email':             user['email'],
        'course':            user['course'],
        'level':             user['level'],
        'remaining_session': user['remaining_session']
    }})


# ══════════════════════════════════════════════════════════
#  ADMIN AUTH
# ══════════════════════════════════════════════════════════

@app.route('/api/admin/login', methods=['POST'])
def admin_login():
    data     = request.get_json()
    username = data.get('username', '').strip()
    password = data.get('password', '')
    with get_db() as conn:
        admin = conn.execute(
            'SELECT * FROM admins WHERE username=? AND password=?',
            (username, hash_pw(password))
        ).fetchone()
    if not admin:
        return jsonify({'success': False, 'message': 'Invalid credentials.'}), 401
    session['admin_id']       = admin['id']
    session['admin_username'] = admin['username']
    return jsonify({'success': True, 'admin': {'id': admin['id'], 'username': admin['username']}})


@app.route('/api/admin/logout', methods=['POST'])
def admin_logout():
    session.pop('admin_id', None)
    session.pop('admin_username', None)
    return jsonify({'success': True})


@app.route('/api/admin/me', methods=['GET'])
def admin_me():
    if not session.get('admin_id'):
        return jsonify({'success': False, 'message': 'Not logged in.'}), 401
    return jsonify({'success': True, 'admin': {
        'id': session['admin_id'], 'username': session['admin_username']
    }})


# ══════════════════════════════════════════════════════════
#  ADMIN — STATISTICS
# ══════════════════════════════════════════════════════════

@app.route('/api/admin/stats', methods=['GET'])
def get_stats():
    with get_db() as conn:
        total_students  = conn.execute('SELECT COUNT(*) FROM users').fetchone()[0]
        currently_sitin = conn.execute("SELECT COUNT(*) FROM sitin WHERE status='Active'").fetchone()[0]
        total_sitin     = conn.execute('SELECT COUNT(*) FROM sitin').fetchone()[0]
        purpose_counts  = conn.execute(
            "SELECT purpose, COUNT(*) as cnt FROM sitin GROUP BY purpose ORDER BY cnt DESC"
        ).fetchall()
    return jsonify({'success': True, 'stats': {
        'total_students':  total_students,
        'currently_sitin': currently_sitin,
        'total_sitin':     total_sitin,
        'purpose_counts':  [dict(r) for r in purpose_counts]
    }})


# ══════════════════════════════════════════════════════════
#  ADMIN — STUDENTS
# ══════════════════════════════════════════════════════════

@app.route('/api/admin/students', methods=['GET'])
def get_students():
    with get_db() as conn:
        rows = conn.execute(
            'SELECT id, id_number, lastname, firstname, middlename, fullname, email, course, level, remaining_session FROM users ORDER BY lastname, firstname'
        ).fetchall()
    return jsonify({'success': True, 'students': [dict(r) for r in rows]})


@app.route('/api/admin/students', methods=['POST'])
def add_student():
    data       = request.get_json()
    lastname   = data.get('lastname',   '').strip()
    firstname  = data.get('firstname',  '').strip()
    middlename = data.get('middlename', '').strip()
    email      = data.get('email',      '').strip().lower()
    id_number  = data.get('id_number',  '').strip()
    course     = data.get('course',     '').strip()
    level      = data.get('level',      '').strip()
    sessions   = int(data.get('remaining_session', 30))
    fullname   = f'{lastname}, {firstname}'
    if middlename:
        fullname += f' {middlename}'
    if not firstname or not lastname or not email:
        return jsonify({'success': False, 'message': 'Name and email required.'}), 400
    try:
        with get_db() as conn:
            conn.execute(
                '''INSERT INTO users (id_number, lastname, firstname, middlename, fullname, email, password, course, level, remaining_session)
                   VALUES (?,?,?,?,?,?,?,?,?,?)''',
                (id_number or None, lastname, firstname, middlename or None,
                 fullname, email, hash_pw('password123'), course, level, sessions)
            )
            conn.commit()
        return jsonify({'success': True, 'message': 'Student added.'})
    except sqlite3.IntegrityError:
        return jsonify({'success': False, 'message': 'Email or ID already exists.'}), 400


@app.route('/api/admin/students/<int:sid>', methods=['PUT'])
def edit_student(sid):
    data       = request.get_json()
    lastname   = data.get('lastname',   '').strip()
    firstname  = data.get('firstname',  '').strip()
    middlename = data.get('middlename', '').strip()
    fullname   = f'{lastname}, {firstname}'
    if middlename:
        fullname += f' {middlename}'
    with get_db() as conn:
        conn.execute(
            '''UPDATE users SET id_number=?, lastname=?, firstname=?, middlename=?, fullname=?,
               email=?, course=?, level=?, remaining_session=? WHERE id=?''',
            (data.get('id_number'), lastname, firstname, middlename or None, fullname,
             data.get('email'), data.get('course'), data.get('level'),
             int(data.get('remaining_session', 30)), sid)
        )
        conn.commit()
    return jsonify({'success': True, 'message': 'Student updated.'})


@app.route('/api/admin/students/<int:sid>', methods=['DELETE'])
def delete_student(sid):
    with get_db() as conn:
        conn.execute('DELETE FROM users WHERE id=?', (sid,))
        conn.commit()
    return jsonify({'success': True, 'message': 'Student deleted.'})


@app.route('/api/admin/students/search', methods=['GET'])
def search_students():
    q = request.args.get('q', '').strip()
    with get_db() as conn:
        rows = conn.execute(
            '''SELECT id, id_number, lastname, firstname, middlename, fullname, email, course, level, remaining_session
               FROM users WHERE fullname LIKE ? OR id_number LIKE ? OR email LIKE ?
               OR lastname LIKE ? OR firstname LIKE ?
               ORDER BY lastname, firstname''',
            (f'%{q}%', f'%{q}%', f'%{q}%', f'%{q}%', f'%{q}%')
        ).fetchall()
    return jsonify({'success': True, 'students': [dict(r) for r in rows]})


@app.route('/api/admin/students/reset-sessions', methods=['POST'])
def reset_all_sessions():
    with get_db() as conn:
        conn.execute('UPDATE users SET remaining_session = 30')
        conn.commit()
    return jsonify({'success': True, 'message': 'All sessions reset to 30.'})


# ══════════════════════════════════════════════════════════
#  ADMIN — SIT-IN
# ══════════════════════════════════════════════════════════

@app.route('/api/admin/sitin', methods=['GET'])
def get_sitin():
    with get_db() as conn:
        rows = conn.execute('SELECT * FROM sitin ORDER BY created DESC').fetchall()
    return jsonify({'success': True, 'records': [dict(r) for r in rows]})


@app.route('/api/admin/sitin', methods=['POST'])
def create_sitin():
    data      = request.get_json()
    id_number = data.get('id_number', '').strip()
    purpose   = data.get('purpose',   '').strip()
    lab       = data.get('lab',       '').strip()

    with get_db() as conn:
        user = conn.execute('SELECT * FROM users WHERE id_number=?', (id_number,)).fetchone()
        if not user:
            return jsonify({'success': False, 'message': 'Student ID not found.'}), 404
        if user['remaining_session'] <= 0:
            return jsonify({'success': False, 'message': 'No remaining sessions.'}), 400
        active = conn.execute(
            "SELECT id FROM sitin WHERE user_id=? AND status='Active'", (user['id'],)
        ).fetchone()
        if active:
            return jsonify({'success': False, 'message': 'Student already has an active sit-in.'}), 400
        conn.execute(
            'INSERT INTO sitin (user_id, id_number, fullname, purpose, lab, session, status) VALUES (?,?,?,?,?,?,?)',
            (user['id'], id_number, user['fullname'], purpose, lab, user['remaining_session'], 'Active')
        )
        conn.execute('UPDATE users SET remaining_session = remaining_session - 1 WHERE id=?', (user['id'],))
        conn.commit()
        updated = conn.execute('SELECT remaining_session FROM users WHERE id=?', (user['id'],)).fetchone()

    return jsonify({'success': True,
                    'message': f'Sit-in started for {user["fullname"]}.',
                    'student': {'fullname': user['fullname'],
                                'remaining_session': updated['remaining_session']}})


@app.route('/api/admin/sitin/<int:sit_id>/end', methods=['POST'])
def end_sitin(sit_id):
    with get_db() as conn:
        conn.execute("UPDATE sitin SET status='Done' WHERE id=?", (sit_id,))
        conn.commit()
    return jsonify({'success': True, 'message': 'Sit-in ended.'})


@app.route('/api/admin/sitin/<int:sit_id>', methods=['DELETE'])
def delete_sitin(sit_id):
    with get_db() as conn:
        conn.execute('DELETE FROM sitin WHERE id=?', (sit_id,))
        conn.commit()
    return jsonify({'success': True, 'message': 'Record deleted.'})


# ══════════════════════════════════════════════════════════
#  ADMIN — ANNOUNCEMENTS
# ══════════════════════════════════════════════════════════

@app.route('/api/admin/announcements', methods=['GET'])
def get_announcements():
    with get_db() as conn:
        rows = conn.execute('SELECT * FROM announcements ORDER BY created DESC').fetchall()
    return jsonify({'success': True, 'announcements': [dict(r) for r in rows]})


@app.route('/api/admin/announcements', methods=['POST'])
def post_announcement():
    data    = request.get_json()
    content = data.get('content', '').strip()
    if not content:
        return jsonify({'success': False, 'message': 'Content required.'}), 400
    with get_db() as conn:
        conn.execute('INSERT INTO announcements (content) VALUES (?)', (content,))
        conn.commit()
    return jsonify({'success': True, 'message': 'Announcement posted.'})


@app.route('/api/admin/announcements/<int:aid>', methods=['DELETE'])
def delete_announcement(aid):
    with get_db() as conn:
        conn.execute('DELETE FROM announcements WHERE id=?', (aid,))
        conn.commit()
    return jsonify({'success': True, 'message': 'Deleted.'})


if __name__ == '__main__':
    print("✅  CCS Backend running — open http://127.0.0.1:5000 in your browser")
    app.run(debug=True, port=5000)
