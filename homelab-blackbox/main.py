import asyncio, time
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from database import init_db, get_timeline, fts_search, get_counts
from llm import nl_to_filter
from collector import start_collector

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    task = asyncio.create_task(start_collector())
    yield
    task.cancel()

app = FastAPI(title='Homelab Black Box', lifespan=lifespan)
templates = Jinja2Templates(directory='templates')

@app.get('/', response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse('index.html', {'request': request})

@app.get('/api/timeline')
async def timeline(since: int = None, source: str = None,
                   level: str = None, limit: int = 200):
    return get_timeline(since=since, source=source, level=level, limit=limit)

@app.get('/api/search')
async def search(q: str = '', limit: int = 100):
    if not q.strip():
        return get_timeline(limit=limit)
    results = fts_search(q, limit=limit)
    if not results:
        filters = nl_to_filter(q)
        results = get_timeline(limit=limit, **filters)
    return results

@app.get('/api/counts')
async def counts():
    return get_counts()

@app.get('/health')
async def health():
    return {'status': 'ok', 'ts': int(time.time())}
