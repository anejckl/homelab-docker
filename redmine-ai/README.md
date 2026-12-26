# redmine-ai

Redmine + local-LLM chat POC. FastAPI agent with 6 read-only Redmine REST tools,
qwen2.5:7b via Ollama tool-calling, guardrails ported from the homelab ops-agent.

- Redmine: http://100.99.62.65:3003 (docker-vm, compose services redmine + redmine-db)
- Chat: http://100.99.62.65:8001
- Deploy: rsync ./ docker:docker/redmine-ai/ && ssh docker "cd ~/docker && docker compose up -d --build redmine-ai"
- Demo data: seed_demo.py (resume-safe, run once against a fresh Redmine)
