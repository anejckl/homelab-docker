import asyncio, time, docker
from database import insert_event

def _stream():
    try:
        client = docker.DockerClient(base_url='unix://var/run/docker.sock')
        for event in client.events(decode=True, filters={'type': 'container'}):
            action  = event.get('Action', '')
            attrs   = event.get('Actor', {}).get('Attributes', {})
            name    = attrs.get('name', '')
            image   = attrs.get('image', '')
            ts      = event.get('time', int(time.time()))
            exit_code = attrs.get('exitCode', '')

            if action not in ('start','stop','die','oom','kill','restart'):
                continue

            level = 'error' if action in ('die','oom','kill') else \
                    'warning' if action in ('stop','restart') else 'info'

            title  = f'{name} {action}'
            detail = f'image: {image}' + (f' | exit: {exit_code}' if exit_code else '')
            insert_event('docker', title, detail, level=level, service=name,
                         raw=event, dedup_key=f'docker-{event.get("id","")[:12]}-{ts}',
                         timestamp=ts)
    except Exception as e:
        print(f'[docker] stream error: {e}')

async def collect_docker():
    loop = asyncio.get_event_loop()
    while True:
        try:
            await loop.run_in_executor(None, _stream)
        except Exception as e:
            print(f'[docker] {e}')
        await asyncio.sleep(10)
