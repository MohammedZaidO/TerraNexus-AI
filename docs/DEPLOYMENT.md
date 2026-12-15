# TerraNexus AI — Deployment Instructions

## Option A: Local Laptop (Zero-Infrastructure)
- Backend: Python 3.10+, SQLite (`terranexus.db`), `uvicorn app.main:app --port 8000`
- Frontend: Node.js 22+, `npm run build && npm run start` (port 3000)

## Option B: Docker Compose (Recommended for Lab & Demo)
```bash
cp .env.example .env
# Basic (SQLite + Simulator)
docker compose up --build

# Full stack (PostgreSQL/PostGIS + Mosquitto MQTT broker)
docker compose --profile full up --build
```

## Option C: Production / Field Edge Server (Raspberry Pi 5 or Mini-PC)
1. Set `DATABASE_URL` to PostgreSQL/PostGIS in `.env`.
2. Enable TLS and username/password authentication on Mosquitto MQTT (`MQTT_USERNAME`, `MQTT_PASSWORD`).
3. Serve the Next.js PWA behind HTTPS (required by browsers for PWA installation and Web Speech API on non-localhost origins).
4. Optional: point `LLM_BASE_URL` to a local Ollama instance (`http://localhost:11434/v1`) running an open-weight bilingual model (`llama3.1:8b` or `qwen2.5:7b`). If unavailable, the deterministic fallback remains 100% functional.
