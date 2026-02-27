from flask import Flask, render_template, request, redirect, url_for, session, jsonify, send_from_directory
import sqlite3, os, hashlib, requests, subprocess, pickle, base64, re

app = Flask(__name__, template_folder='app/templates', static_folder='app/static')
app.secret_key = 'supersecretkey123'  # A01: Hardcoded secret
DB = 'owasp.db'
UPLOAD_FOLDER = 'app/uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ─── DB Setup ─────────────────────────────────────────────────────────────────
def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    db = get_db()
    db.executescript('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE,
            password TEXT,
            role TEXT DEFAULT 'user',
            email TEXT,
            credit_card TEXT,
            ssn TEXT
        );
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            price REAL,
            description TEXT
        );
        CREATE TABLE IF NOT EXISTS comments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER,
            username TEXT,
            comment TEXT
        );
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            product_id INTEGER,
            quantity INTEGER
        );
    ''')
    try:
        db.execute("INSERT INTO users (username, password, role, email, credit_card, ssn) VALUES (?,?,?,?,?,?)",
                   ('admin', hashlib.md5(b'admin123').hexdigest(), 'admin', 'admin@shop.com', '4111-1111-1111-1111', '123-45-6789'))
        db.execute("INSERT INTO users (username, password, role, email, credit_card, ssn) VALUES (?,?,?,?,?,?)",
                   ('alice', hashlib.md5(b'alice123').hexdigest(), 'user', 'alice@example.com', '4222-2222-2222-2222', '987-65-4321'))
        db.execute("INSERT INTO users (username, password, role, email, credit_card, ssn) VALUES (?,?,?,?,?,?)",
                   ('bob', hashlib.md5(b'bob123').hexdigest(), 'user', 'bob@example.com', '4333-3333-3333-3333', '555-44-3333'))
        db.execute("INSERT INTO products (name, price, description) VALUES (?,?,?)", ('Laptop', 999.99, 'High performance laptop'))
        db.execute("INSERT INTO products (name, price, description) VALUES (?,?,?)", ('Phone', 599.99, 'Latest smartphone'))
        db.execute("INSERT INTO products (name, price, description) VALUES (?,?,?)", ('Tablet', 399.99, 'Portable tablet'))
        db.commit()
    except:
        pass
    db.close()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/dashboard')
def dashboard():
    return render_template('dashboard.html', user=session.get('user'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        db = get_db()
        query = f"SELECT * FROM users WHERE username='{username}' AND password='{hashlib.md5(password.encode()).hexdigest()}'"
        try:
            user = db.execute(query).fetchone()
        except Exception as e:
            db.close()
            return render_template('login.html', error=f"DB Error: {e}", query=query)
        db.close()
        if user:
            session['user'] = dict(user)
            session['user_id'] = user['id']
            return redirect(url_for('dashboard'))
        else:
            error = 'Invalid credentials'
    return render_template('login.html', error=error)

@app.route('/register', methods=['GET', 'POST'])
def register():
    msg = None
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        email = request.form['email']
        hashed = hashlib.md5(password.encode()).hexdigest()
        db = get_db()
        try:
            db.execute("INSERT INTO users (username, password, email) VALUES (?,?,?)", (username, hashed, email))
            db.commit()
            msg = 'Registered! You can login now.'
        except:
            msg = 'Username already exists.'
        db.close()
    return render_template('register.html', msg=msg)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

@app.route('/admin')
def admin_panel():
    if not session.get('user'):
        return redirect(url_for('login'))
    db = get_db()
    users = db.execute("SELECT * FROM users").fetchall()
    db.close()
    return render_template('admin.html', users=users)

@app.route('/user/<int:user_id>')
def user_profile(user_id):
    db = get_db()
    user = db.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    db.close()
    return render_template('profile.html', profile=user)

@app.route('/api/users')
def api_users():
    db = get_db()
    users = db.execute("SELECT id, username, password, email, credit_card, ssn FROM users").fetchall()
    db.close()
    return jsonify([dict(u) for u in users])

@app.route('/search')
def search():
    query = request.args.get('q', '')
    results = []
    raw_query = ''
    if query:
        db = get_db()
        raw_query = f"SELECT * FROM products WHERE name LIKE '%{query}%' OR description LIKE '%{query}%'"
        try:
            results = db.execute(raw_query).fetchall()
        except Exception as e:
            results = []
            raw_query = f"ERROR: {e}"
        db.close()
    return render_template('search.html', results=results, query=query, raw_query=raw_query)

@app.route('/ping', methods=['GET', 'POST'])
def ping():
    output = ''
    cmd = ''
    if request.method == 'POST':
        host = request.form.get('host', '')
        cmd = f"ping -c 2 {host}"
        try:
            output = subprocess.check_output(cmd, shell=True, stderr=subprocess.STDOUT, timeout=5).decode()
        except Exception as e:
            output = str(e)
    return render_template('ping.html', output=output, cmd=cmd)

@app.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    msg = ''
    if request.method == 'POST':
        username = request.form.get('username', '')
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        db.close()
        if user:
            msg = f"Your password hash is: {user['password']} (MD5 crackable)"
        else:
            msg = 'User not found'
    return render_template('forgot_password.html', msg=msg)

@app.route('/config')
def config_dump():
    config_info = {
        'SECRET_KEY': app.secret_key,
        'DEBUG': True,
        'DATABASE': DB,
        'UPLOAD_FOLDER': UPLOAD_FOLDER,
        'ENV': 'production',
        'SERVER': 'Flask/2.x Python/3.x',
        'OS_ENV': dict(os.environ)
    }
    return jsonify(config_info)

@app.route('/components')
def components():
    vulnerable_libs = [
        {'name': 'Flask', 'version': '1.0.2', 'cve': 'CVE-2018-1000656', 'severity': 'HIGH'},
        {'name': 'Jinja2', 'version': '2.10', 'cve': 'CVE-2019-10906', 'severity': 'MEDIUM'},
        {'name': 'Werkzeug', 'version': '0.14.1', 'cve': 'CVE-2019-14806', 'severity': 'HIGH'},
        {'name': 'Pillow', 'version': '5.4.1', 'cve': 'CVE-2019-16865', 'severity': 'HIGH'},
        {'name': 'PyYAML', 'version': '3.13', 'cve': 'CVE-2017-18342', 'severity': 'CRITICAL'},
        {'name': 'requests', 'version': '2.18.4', 'cve': 'CVE-2018-18074', 'severity': 'MEDIUM'},
    ]
    return render_template('components.html', libs=vulnerable_libs)

@app.route('/api/token')
def get_token():
    username = request.args.get('username', '')
    token = base64.b64encode(f"{username}:admin:true".encode()).decode()
    return jsonify({'token': token, 'note': 'This token is just base64 encoded!'})

@app.route('/api/admin-action')
def admin_action():
    token = request.args.get('token', '')
    try:
        decoded = base64.b64decode(token).decode()
        if 'admin:true' in decoded:
            return jsonify({'status': 'success', 'message': 'Admin action performed!', 'decoded': decoded})
    except:
        pass
    return jsonify({'status': 'error', 'message': 'Invalid token'})

@app.route('/load-prefs', methods=['GET', 'POST'])
def load_prefs():
    result = ''
    payload_example = ''
    if request.method == 'POST':
        data = request.form.get('prefs', '')
        try:
            decoded = base64.b64decode(data)
            obj = pickle.loads(decoded)
            result = f"Loaded preferences: {obj}"
        except Exception as e:
            result = f"Error: {e}"
    else:
        safe = {'theme': 'dark', 'lang': 'en'}
        payload_example = base64.b64encode(pickle.dumps(safe)).decode()
    return render_template('deserialization.html', result=result, payload_example=payload_example)

@app.route('/api/transfer', methods=['POST'])
def transfer():
    amount = request.form.get('amount', 0)
    to_user = request.form.get('to', '')
    from_user = session.get('user', {}).get('username', 'anonymous')
    return jsonify({
        'status': 'success',
        'message': f'Transferred ${amount} to {to_user}',
        'from': from_user,
        'note': 'This transaction was NOT logged anywhere!'
    })

@app.route('/fetch', methods=['GET', 'POST'])
def ssrf_fetch():
    content = ''
    url = ''
    if request.method == 'POST':
        url = request.form.get('url', '')
        try:
            resp = requests.get(url, timeout=5)
            content = resp.text[:3000]
        except Exception as e:
            content = f"Error: {e}"
    return render_template('ssrf.html', content=content, url=url)

@app.route('/product/<int:pid>')
def product(pid):
    db = get_db()
    p = db.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
    comments = db.execute("SELECT * FROM comments WHERE product_id=?", (pid,)).fetchall()
    db.close()
    return render_template('product.html', product=p, comments=comments)

@app.route('/comment', methods=['POST'])
def add_comment():
    pid = request.form.get('product_id')
    comment = request.form.get('comment', '')
    username = session.get('user', {}).get('username', 'anonymous')
    db = get_db()
    db.execute("INSERT INTO comments (product_id, username, comment) VALUES (?,?,?)", (pid, username, comment))
    db.commit()
    db.close()
    return redirect(url_for('product', pid=pid))

@app.route('/upload', methods=['GET', 'POST'])
def upload():
    msg = ''
    filename = ''
    if request.method == 'POST':
        f = request.files.get('file')
        if f:
            filename = f.filename
            filepath = os.path.join(UPLOAD_FOLDER, filename)
            f.save(filepath)
            msg = f'Uploaded: {filename}'
    return render_template('upload.html', msg=msg, filename=filename)

@app.route('/uploads/<path:filename>')
def uploaded_file(filename):
    return send_from_directory(UPLOAD_FOLDER, filename)

import sys
sys.path.insert(0, 'app')
from vuln_routes import vuln_bp
app.register_blueprint(vuln_bp)

if __name__ == '__main__':
    init_db()
    app.run(debug=True, host='0.0.0.0', port=5001)