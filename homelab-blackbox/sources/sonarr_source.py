import asyncio, os, time, requests
from datetime import datetime, timezone
from database import insert_event

URL      = os.environ.get('SONARR_URL', 'http://sonarr:8989')
KEY      = os.environ.get('SONARR_KEY', '')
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
        etype  = item.get('eventType', '')
        series = item.get('series', {}).get('title', '?')
        ep     = item.get('episode', {})
        ep_str = f"S{ep.get('seasonNumber',0):02d}E{ep.get('episodeNumber',0):02d}"
        ep_title = ep.get('title', '')
        ts     = _parse_ts(item.get('date', ''))

        if etype == 'downloadImported':
            title = f'Downloaded {series} {ep_str} – {ep_title}'
            level = 'info'
        elif etype in ('downloadFailed', 'importFailed'):
            title = f'Failed {series} {ep_str} ({etype})'
            level = 'error'
        elif etype == 'grabbed':
            title = f'Grabbed {series} {ep_str} – {ep_title}'
            level = 'info'
        else:
            continue

        insert_event('sonarr', title, detail=etype, level=level, service='sonarr',
                     raw=item, dedup_key=f'sonarr-{item.get("id","")}', timestamp=ts)

async def collect_sonarr():
    while True:
        try:
            _poll()
        except Exception as e:
            print(f'[sonarr] {e}')
        await asyncio.sleep(INTERVAL)
