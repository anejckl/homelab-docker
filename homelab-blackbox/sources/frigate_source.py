import asyncio, os, time, requests
from database import insert_event

URL      = os.environ.get('FRIGATE_URL', 'http://frigate:5000')
INTERVAL = 60

def _poll():
    r = requests.get(f'{URL}/api/events',
        params={'limit': 100, 'include_thumbnails': 0}, timeout=10)
    if r.status_code != 200:
        return
    for ev in r.json():
        eid      = ev.get('id', '')
        camera   = ev.get('camera', '')
        label    = ev.get('label', '')
        score    = ev.get('top_score', 0)
        ts       = int(ev.get('start_time', time.time()))
        has_clip = ev.get('has_clip', False)
        audio    = ev.get('data', {}).get('audio', [])

        if audio:
            sounds = ', '.join(audio)
            title  = f'{camera}: audio detected — {sounds}'
            level  = 'warning' if any(s in audio for s in ('scream','fire_alarm')) else 'info'
        else:
            pct   = int(score * 100)
            title = f'{camera}: {label} detected ({pct}% confidence)'
            level = 'info'

        detail = f'clip: {"yes" if has_clip else "no"} | score: {score:.2f}'
        insert_event('frigate', title, detail, level=level, service=camera,
                     raw=ev, dedup_key=f'frigate-{eid}', timestamp=ts)

async def collect_frigate():
    while True:
        try:
            _poll()
        except Exception as e:
            print(f'[frigate] {e}')
        await asyncio.sleep(INTERVAL)
