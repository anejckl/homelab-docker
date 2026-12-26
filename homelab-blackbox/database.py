import sqlite3, os, json, time

DB_PATH = os.environ.get('DB_PATH', '/data/blackbox.db')

def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute('''CREATE TABLE IF NOT EXISTS events (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp INTEGER NOT NULL,
            source    TEXT NOT NULL,
            level     TEXT DEFAULT 'info',
            service   TEXT,
            title     TEXT NOT NULL,
            detail    TEXT,
            raw       TEXT,
            dedup_key TEXT UNIQUE
        )''')
        conn.execute('CREATE INDEX IF NOT EXISTS idx_ts ON events(timestamp DESC)')
        conn.execute('CREATE INDEX IF NOT EXISTS idx_src ON events(source)')
        conn.execute('''CREATE VIRTUAL TABLE IF NOT EXISTS events_fts
            USING fts5(title, detail, content=events, content_rowid=id)''')
        conn.commit()

def insert_event(source, title, detail='', level='info', service='',
                 raw=None, dedup_key=None, timestamp=None):
    ts = timestamp or int(time.time())
    try:
        with sqlite3.connect(DB_PATH) as conn:
            cur = conn.execute(
                '''INSERT OR IGNORE INTO events
                   (timestamp,source,level,service,title,detail,raw,dedup_key)
                   VALUES (?,?,?,?,?,?,?,?)''',
                (ts, source, level, service, title, detail,
                 json.dumps(raw) if raw else None, dedup_key)
            )
            if cur.lastrowid:
                conn.execute('INSERT INTO events_fts(rowid,title,detail) VALUES (?,?,?)',
                             (cur.lastrowid, title, detail or ''))
            conn.commit()
    except Exception as e:
        print(f'[db] {e}')

def get_timeline(since=None, source=None, level=None, limit=200):
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        q = 'SELECT * FROM events WHERE 1=1'
        p = []
        if since:
            q += ' AND timestamp >= ?'; p.append(since)
        if source:
            q += ' AND source = ?'; p.append(source)
        if level:
            q += ' AND level = ?'; p.append(level)
        q += ' ORDER BY timestamp DESC LIMIT ?'; p.append(limit)
        return [dict(r) for r in conn.execute(q, p).fetchall()]

def fts_search(q, limit=100):
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        try:
            rows = conn.execute(
                '''SELECT e.* FROM events e
                   JOIN events_fts f ON e.id = f.rowid
                   WHERE events_fts MATCH ?
                   ORDER BY e.timestamp DESC LIMIT ?''',
                (q, limit)).fetchall()
            return [dict(r) for r in rows]
        except Exception:
            return []

def get_counts():
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            'SELECT source, COUNT(*) c FROM events GROUP BY source').fetchall()
        return {r[0]: r[1] for r in rows}
