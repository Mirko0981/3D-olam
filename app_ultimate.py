from flask import Flask, send_from_directory, jsonify, request, session
from werkzeug.security import generate_password_hash, check_password_hash
import os, sqlite3, secrets, json, random, time

BASE = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(BASE, 'static')
DB_PATH = os.environ.get('DB_PATH', os.path.join(BASE, 'bsb.sqlite3'))
app = Flask(__name__, static_folder=STATIC)
app.secret_key = os.environ.get('SECRET_KEY', 'change-this-secret-key-in-render')


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with db() as c:
        c.execute('''CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT, first TEXT NOT NULL, last TEXT NOT NULL,
            username TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL,
            xp INTEGER NOT NULL DEFAULT 0, wins INTEGER NOT NULL DEFAULT 0,
            games INTEGER NOT NULL DEFAULT 0, best_score INTEGER NOT NULL DEFAULT 0,
            achievements TEXT NOT NULL DEFAULT '[]', created_at INTEGER NOT NULL)''')
        c.execute('''CREATE TABLE IF NOT EXISTS tournaments (
            id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,
            players TEXT NOT NULL, rounds TEXT NOT NULL, status TEXT NOT NULL,
            created_at INTEGER NOT NULL)''')
        c.execute('''CREATE TABLE IF NOT EXISTS roster_students (
            id INTEGER PRIMARY KEY AUTOINCREMENT, first TEXT NOT NULL, last TEXT NOT NULL,
            user_id INTEGER NOT NULL UNIQUE, created_at INTEGER NOT NULL)''')
        cols = {r['name'] for r in c.execute('PRAGMA table_info(users)').fetchall()}
        if 'tournament_points' not in cols:
            c.execute('ALTER TABLE users ADD COLUMN tournament_points INTEGER NOT NULL DEFAULT 0')
        if 'tournaments_played' not in cols:
            c.execute('ALTER TABLE users ADD COLUMN tournaments_played INTEGER NOT NULL DEFAULT 0')


def current_user():
    uid = session.get('uid')
    if not uid:
        return None
    with db() as c:
        return c.execute('SELECT * FROM users WHERE id=?', (uid,)).fetchone()


def public_user(u):
    return {'id': u['id'], 'first': u['first'], 'last': u['last'], 'username': u['username'],
            'xp': u['xp'], 'level': level_for(u['xp']), 'wins': u['wins'], 'games': u['games'],
            'best_score': u['best_score'], 'tournament_points': u['tournament_points'], 'tournaments_played': u['tournaments_played'], 'achievements': json.loads(u['achievements'] or '[]')}


def level_for(xp):
    levels = [(0,'Boshlovchi'),(100,'O‘rganuvchi'),(300,'Bilimdon'),(600,'Usta'),(1000,'Ekspert'),(1600,'Master'),(2500,'Grandmaster')]
    result = levels[0][1]
    for threshold, name in levels:
        if xp >= threshold: result = name
    return result


@app.get('/')
def home():
    return send_from_directory(STATIC, 'index.html')

@app.get('/health')
def health():
    return jsonify(status='ok')

@app.post('/api/register')
def register():
    data = request.get_json(silent=True) or {}
    first, last = (data.get('first') or '').strip(), (data.get('last') or '').strip()
    if not first or not last or len(first) > 40 or len(last) > 50:
        return jsonify(error='Ism va familiyangizni kiriting.'), 400
    username = 'student_' + secrets.token_hex(10)
    password_hash = secrets.token_hex(32)
    with db() as c:
        cur = c.execute('INSERT INTO users(first,last,username,password_hash,created_at) VALUES(?,?,?,?,?)',
            (first, last, username, password_hash, int(time.time())))
        uid = cur.lastrowid
    session['uid'] = uid
    return jsonify(user=public_user(current_user()))

@app.post('/api/logout')
def logout():
    session.clear()
    return jsonify(ok=True)

@app.get('/api/me')
def me():
    u = current_user()
    return (jsonify(user=public_user(u)), 200) if u else (jsonify(error='Kirish talab qilinadi.'), 401)

@app.post('/api/progress')
def progress():
    u = current_user()
    if not u: return jsonify(error='Kirish talab qilinadi.'), 401
    data = request.get_json(silent=True) or {}
    xp = max(0, min(int(data.get('xp', 0)), 500))
    score = max(0, min(int(data.get('score', 0)), 1000))
    win = bool(data.get('win'))
    with db() as c:
        row = c.execute('SELECT xp,wins,games,best_score,achievements FROM users WHERE id=?', (u['id'],)).fetchone()
        achievements = json.loads(row['achievements'] or '[]')
        if xp >= 50 and 'Birinchi qadam' not in achievements: achievements.append('Birinchi qadam')
        if win and 'Birinchi g‘alaba' not in achievements: achievements.append('Birinchi g‘alaba')
        if row['games'] + 1 >= 10 and 'Faol o‘yinchi' not in achievements: achievements.append('Faol o‘yinchi')
        c.execute('UPDATE users SET xp=?, wins=?, games=?, best_score=?, achievements=? WHERE id=?',
          (row['xp']+xp, row['wins']+(1 if win else 0), row['games']+1, max(row['best_score'],score), json.dumps(achievements, ensure_ascii=False), u['id']))
        updated = c.execute('SELECT * FROM users WHERE id=?', (u['id'],)).fetchone()
    return jsonify(user=public_user(updated))

@app.get('/api/leaderboard')
def leaderboard():
    with db() as c:
        rows = c.execute('SELECT * FROM users WHERE tournaments_played > 0 ORDER BY tournament_points DESC, tournaments_played DESC, xp DESC, first COLLATE NOCASE').fetchall()
    return jsonify(users=[public_user(x) for x in rows])

@app.get('/api/students')
def students():
    u = current_user()
    if not u: return jsonify(error='Kirish talab qilinadi.'), 401
    with db() as c:
        rows = c.execute('SELECT id,first,last,username,xp,wins FROM users ORDER BY RANDOM() LIMIT 64').fetchall()
    return jsonify(students=[dict(x) for x in rows])

@app.get('/api/roster')
def roster():
    with db() as c:
        rows = c.execute('''SELECT r.id,r.first,r.last,r.user_id,
            u.tournament_points,u.tournaments_played,u.wins,u.games,u.xp
            FROM roster_students r JOIN users u ON u.id=r.user_id
            ORDER BY r.id''').fetchall()
    return jsonify(students=[dict(x) for x in rows])

@app.post('/api/roster')
def add_roster_student():
    data = request.get_json(silent=True) or {}
    first = (data.get('first') or '').strip()
    last = (data.get('last') or '').strip()
    if not first or not last:
        return jsonify(error='Ism va familiyani kiriting.'), 400
    if len(first) > 40 or len(last) > 50:
        return jsonify(error='Ism yoki familiya juda uzun.'), 400
    with db() as c:
        count = c.execute('SELECT COUNT(*) AS n FROM roster_students').fetchone()['n']
        if count >= 15:
            return jsonify(error='Ro‘yxatga eng ko‘pi bilan 15 ta o‘quvchi qo‘shish mumkin.'), 400
        duplicate = c.execute('''SELECT r.id FROM roster_students r
            WHERE LOWER(r.first)=LOWER(?) AND LOWER(r.last)=LOWER(?)''',
            (first, last)).fetchone()
        if duplicate:
            return jsonify(error='Bu o‘quvchi ro‘yxatda mavjud.'), 400
        username = 'roster_' + secrets.token_hex(10)
        cur = c.execute('''INSERT INTO users(first,last,username,password_hash,created_at)
            VALUES(?,?,?,?,?)''', (first, last, username, secrets.token_hex(32), int(time.time())))
        user_id = cur.lastrowid
        c.execute('''INSERT INTO roster_students(first,last,user_id,created_at)
            VALUES(?,?,?,?)''', (first, last, user_id, int(time.time())))
        row = c.execute('''SELECT r.id,r.first,r.last,r.user_id,
            u.tournament_points,u.tournaments_played,u.wins,u.games,u.xp
            FROM roster_students r JOIN users u ON u.id=r.user_id
            WHERE r.user_id=?''', (user_id,)).fetchone()
    return jsonify(student=dict(row), count=count + 1)

@app.delete('/api/roster/<int:roster_id>')
def delete_roster_student(roster_id):
    with db() as c:
        row = c.execute('SELECT user_id FROM roster_students WHERE id=?', (roster_id,)).fetchone()
        if not row:
            return jsonify(error='O‘quvchi topilmadi.'), 404
        c.execute('DELETE FROM roster_students WHERE id=?', (roster_id,))
        c.execute('DELETE FROM users WHERE id=?', (row['user_id'],))
    return jsonify(ok=True)

@app.post('/api/tournament')
def create_tournament():
    u = current_user()
    if not u: return jsonify(error='Kirish talab qilinadi.'), 401
    data = request.get_json(silent=True) or {}
    requested = data.get('size', 8)
    try: requested = max(2, min(int(requested), 32))
    except Exception: requested = 8
    with db() as c:
        rows = c.execute('SELECT id,first,last,username FROM users ORDER BY RANDOM() LIMIT ?', (requested,)).fetchall()
        players = [dict(x) for x in rows]
        if len(players) < 2: return jsonify(error='Turnir uchun kamida 2 ta ro‘yxatdan o‘tgan o‘quvchi kerak.'), 400
        random.shuffle(players)
        rounds = []
        current = players[:]
        while len(current) > 1:
            if len(current) % 2: current.append({'id': None, 'first': 'Avtomatik', 'last': 'keyingi bosqich', 'username': 'BYE'})
            matches = [[current[i], current[i+1]] for i in range(0, len(current), 2)]
            rounds.append({'matches': matches, 'winners': []})
            current = [{'id': -1, 'first': 'Keyingi', 'last': 'bosqich', 'username': 'TBD'} for _ in range(len(matches))]
        for player in players:
            if player.get('id'):
                c.execute('UPDATE users SET tournaments_played=tournaments_played+1 WHERE id=?', (player['id'],))
        cur = c.execute('INSERT INTO tournaments(title,players,rounds,status,created_at) VALUES(?,?,?,?,?)',
            ('BSB tasodifiy turniri', json.dumps(players, ensure_ascii=False), json.dumps(rounds, ensure_ascii=False), 'active', int(time.time())))
        tid = cur.lastrowid
    return jsonify(id=tid, players=players, rounds=rounds, message='Tasodifiy turnir tuzildi.')

@app.get('/api/tournaments')
def tournament_history():
    with db() as c:
        rows = c.execute('SELECT id,title,status,created_at FROM tournaments ORDER BY id DESC LIMIT 10').fetchall()
    return jsonify(tournaments=[dict(x) for x in rows])


@app.post('/api/tournament_score')
def tournament_score():
    u = current_user()
    if not u: return jsonify(error='Kirish talab qilinadi.'), 401
    data = request.get_json(silent=True) or {}
    players = data.get('players') or []
    if not isinstance(players, list) or len(players) > 2:
        return jsonify(error='Natija formati noto‘g‘ri.'), 400
    updated = []
    with db() as c:
        for item in players:
            name = (item.get('name') or '').strip()
            points = max(0, min(int(item.get('points', 0)), 30))
            user_id = item.get('user_id')
            row = c.execute('SELECT id FROM users WHERE id=?', (user_id,)).fetchone() if user_id else None
            if row:
                c.execute('UPDATE users SET tournament_points=tournament_points+? WHERE id=?', (points, row['id']))
                updated.append(name)
    return jsonify(ok=True, updated=updated)

init_db()
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))
