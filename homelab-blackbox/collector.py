import asyncio
from sources.docker_source  import collect_docker
from sources.sonarr_source  import collect_sonarr
from sources.radarr_source  import collect_radarr
from sources.frigate_source import collect_frigate
from sources.alert_source   import collect_alerts
from sources.whisper_source import collect_whisper

async def start_collector():
    await asyncio.gather(
        collect_docker(),
        collect_sonarr(),
        collect_radarr(),
        collect_frigate(),
        collect_alerts(),
        collect_whisper(),
        return_exceptions=True,
    )
