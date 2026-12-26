import os
import secrets

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import docker
import httpx
import time

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

client = docker.from_env()
PROMETHEUS = "http://localhost:9090"
TOKEN = os.environ.get("HOMELAB_API_TOKEN", "")


def require_token(authorization: str = Header("")):
    """No token configured means nobody gets in, not everybody."""
    if not TOKEN or not secrets.compare_digest(authorization.encode(), f"Bearer {TOKEN}".encode()):
        raise HTTPException(status_code=401, detail="missing or wrong token")


async def prom_query(query: str):
    async with httpx.AsyncClient(timeout=3) as h:
        r = await h.get(f"{PROMETHEUS}/api/v1/query", params={"query": query})
        data = r.json()
        results = data.get("data", {}).get("result", [])
        if results:
            return float(results[0]["value"][1])
        return None

@app.get("/health")
def health():
    return {"ok": True}

@app.get("/containers", dependencies=[Depends(require_token)])
def list_containers():
    containers = client.containers.list(all=True)
    return [
        {
            "name": c.name,
            "status": c.status,
            "image": c.image.tags[0].split(":")[0] if c.image.tags else "unknown"
        }
        for c in sorted(containers, key=lambda x: x.name)
    ]

@app.post("/containers/{name}/restart", dependencies=[Depends(require_token)])
def restart_container(name: str):
    try:
        c = client.containers.get(name)
        c.restart(timeout=10)
        return {"restarted": True, "name": name}
    except docker.errors.NotFound:
        raise HTTPException(status_code=404, detail="Container not found")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/stats", dependencies=[Depends(require_token)])
async def stats():
    cpu = await prom_query('100 - (avg(rate(node_cpu_seconds_total{mode="idle"}[1m])) * 100)')
    ram_used = await prom_query('(node_memory_MemTotal_bytes - node_memory_MemAvailable_bytes) / 1073741824')
    ram_total = await prom_query('node_memory_MemTotal_bytes / 1073741824')
    disk_used = await prom_query('(node_filesystem_size_bytes{mountpoint="/"} - node_filesystem_avail_bytes{mountpoint="/"}) / 1073741824')
    disk_total = await prom_query('node_filesystem_size_bytes{mountpoint="/"} / 1073741824')
    net_in = await prom_query('sum(rate(node_network_receive_bytes_total{device!="lo"}[1m])) / 1048576')
    net_out = await prom_query('sum(rate(node_network_transmit_bytes_total{device!="lo"}[1m])) / 1048576')

    boot_time = await prom_query('node_boot_time_seconds')
    uptime_s = int(time.time() - boot_time) if boot_time else 0

    return {
        "cpu_pct": round(cpu, 1) if cpu is not None else 0,
        "ram_used_gb": round(ram_used, 1) if ram_used is not None else 0,
        "ram_total_gb": round(ram_total, 1) if ram_total is not None else 0,
        "disk_used_gb": round(disk_used, 1) if disk_used is not None else 0,
        "disk_total_gb": round(disk_total, 1) if disk_total is not None else 0,
        "net_in_mbps": round(net_in, 2) if net_in is not None else 0,
        "net_out_mbps": round(net_out, 2) if net_out is not None else 0,
        "uptime_s": uptime_s
    }
