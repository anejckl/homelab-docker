import asyncio, os, time, requests
from datetime import datetime, timezone
from database import insert_event

URL      = os.environ.get('RADARR_URL', 'http://radarr:7878')
KEY      = os.environ.get('RADARR_KEY', '')
INTERVAL = 60

def _parse_ts(s):
    try:
        return int(datetime.fromisoformat(s.replace('Z','+00:00')).timestamp())
    except Exception:
        return int(time.time())

def _poll():
    r = requests.get(f'{URL}/api/v3/history',
        params={'pageSize': 100, 'sortDirection': 'descending', 'sortKey': 'date'},
        headers={'X-Api-Key': KEY}, timeout=10)
    if r.status_code != 200:
        return
    for item in r.json().get('records', []):
        etype = item.get('eventType', '')
        movie = item.get('movie', {}).get('title', '?')
        year  = item.get('movie', {}).get('year', '')
        ts    = _parse_ts(item.get('date', ''))

        if etype == 'downloadImported':
            title = f'Downloaded {movie} ({year})'
            level = 'info'
        elif etype in ('downloadFailed', 'importFailed'):
            title = f'Failed {movie} ({year}) — {etype}'
            level = 'error'
        elif etype == 'grabbed':
            title = f'Grabbed {movie} ({year})'
            level = 'info'
        else:
            continue

        insert_event('radarr', title, detail=etype, level=level, service='radarr',
                     raw=item, dedup_key=f'radarr-{item.get("id","")}', timestamp=ts)

async def collect_radarr():
    while True:
        try:
            _poll()
        except Exception as e:
            print(f'[radarr] {e}')
        await asyncio.sleep(INTERVAL)
