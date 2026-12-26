import os, re, json, time, requests

OLLAMA_URL = os.environ.get('OLLAMA_URL', 'http://ollama:11434')
MODEL      = os.environ.get('OLLAMA_MODEL', 'qwen2.5:7b')

def nl_to_filter(query: str) -> dict:
    prompt = f"""You extract search filters from natural language queries about a homelab event log.

Available sources: docker, sonarr, radarr, frigate, alert, whisper
Available levels: info, warning, error

User query: "{query}"

Return ONLY a JSON object with any of these optional keys:
- source: one of the sources above
- level: one of the levels above  
- since_hours: integer (how many hours back to look)

Examples:
"errors last night" -> {{"level": "error", "since_hours": 12}}
"docker restarts today" -> {{"source": "docker", "since_hours": 24}}
"what downloaded this week" -> {{"source": "sonarr", "since_hours": 168}}
"camera detections" -> {{"source": "frigate"}}

Return {{}} if no specific filter applies."""

    try:
        r = requests.post(f'{OLLAMA_URL}/api/chat', json={
            'model': MODEL,
            'messages': [{'role': 'user', 'content': prompt}],
            'stream': False,
            'options': {'temperature': 0}
        }, timeout=20)
        content = r.json()['message']['content']
        match = re.search(r'\{[^{}]*\}', content)
        if not match:
            return {}
        data = json.loads(match.group())
        result = {}
        if 'source' in data and data['source'] in ('docker','sonarr','radarr','frigate','alert','whisper'):
            result['source'] = data['source']
        if 'level' in data and data['level'] in ('info','warning','error'):
            result['level'] = data['level']
        if 'since_hours' in data:
            result['since'] = int(time.time()) - int(data['since_hours']) * 3600
        return result
    except Exception as e:
        print(f'[llm] {e}')
        return {}
