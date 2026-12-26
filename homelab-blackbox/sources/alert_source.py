import asyncio, os, time, requests
from database import insert_event

URL      = os.environ.get('ALERTMANAGER_URL', 'http://alertmanager:9093')
INTERVAL = 30

def _poll():
    r = requests.get(f'{URL}/api/v2/alerts', timeout=10)
    if r.status_code != 200:
        return
    for alert in r.json():
        labels      = alert.get('labels', {})
        annotations = alert.get('annotations', {})
        name        = labels.get('alertname', 'UnknownAlert')
        severity    = labels.get('severity', 'warning')
        summary     = annotations.get('summary', '')
        fingerprint = alert.get('fingerprint', '')
        starts_at   = alert.get('startsAt', '')
        level       = 'error' if severity == 'critical' else 'warning'

        try:
            from datetime import datetime
            ts = int(datetime.fromisoformat(
                starts_at.replace('Z', '+00:00')).timestamp())
        except Exception:
            ts = int(time.time())

        title  = f'Alert: {name}'
        detail = summary or str(labels)
        insert_event('alert', title, detail, level=level, service='alertmanager',
                     raw=alert, dedup_key=f'alert-{fingerprint}', timestamp=ts)

async def collect_alerts():
    while True:
        try:
            _poll()
        except Exception as e:
            print(f'[alerts] {e}')
        await asyncio.sleep(INTERVAL)
