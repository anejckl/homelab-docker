import asyncio, os, sqlite3, time
from database import insert_event

WHISPER_DB = os.environ.get('WHISPER_DB', '/whisper-data/transcripts.db')
INTERVAL   = 60

def _poll():
    if not os.path.exists(WHISPER_DB):
        return
    try:
        with sqlite3.connect(f'file:{WHISPER_DB}?mode=ro', uri=True) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                'SELECT * FROM transcripts ORDER BY created_at DESC LIMIT 100'
            ).fetchall()
        for row in rows:
            r = dict(row)
            if not r.get('transcript'):
                continue
            camera = r.get('camera', '')
            label  = r.get('label', '')
            text   = r.get('transcript', '').strip()
            ts     = r.get('timestamp') or r.get('created_at') or int(time.time())
            title  = f'{camera}: "{text[:80]}{"…" if len(text)>80 else ""}"'
            detail = f'label: {label} | full: {text}'
            insert_event('whisper', title, detail, level='info', service=camera,
                         raw=r, dedup_key=f'whisper-{r.get("event_id","")}', timestamp=ts)
    except Exception as e:
        print(f'[whisper] {e}')

async def collect_whisper():
    while True:
        try:
            _poll()
        except Exception as e:
            print(f'[whisper] {e}')
        await asyncio.sleep(INTERVAL)
