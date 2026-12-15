# TerraNexus AI

Industrial-grade agricultural intelligence platform integrating **TerraScout X1**, calibrated soil sensing, OpenCV plant health screening, physics-guided precision irrigation, Al Dhafra farm digital twins, UAE crop suitability intelligence, plain-water precision treatment missions, and a bilingual (English / Arabic RTL) AI assistant.

Built by **Team The Elites** for **Tatweer Hackathon Edition 2 — Environment Track (Al Dhafra, UAE)**.

---

## Quick Start (Laptop Development)

### 1. Backend (FastAPI + Simulator + SQLite fallback)
```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### 2. Frontend (Next.js TypeScript PWA)
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:3000`. Switch between **Simulation** and **Physical Hardware** at runtime without rebuilding the frontend.

### 3. Docker Compose
```bash
cp .env.example .env
docker compose up --build
# Optional PostgreSQL/PostGIS + Mosquitto MQTT broker:
docker compose --profile full up --build
```

### 4. Automated Tests
```bash
# Backend Pytest (contracts, safety gateway, irrigation math, mode isolation, OpenCV vision)
cd backend && .venv/bin/pytest -v

# Frontend Playwright E2E (Milestone 3 flow, Arabic RTL, mobile/tablet/desktop, onboarding, network recovery)
cd frontend && npx playwright test
```

## Documentation
- Shared Robot Protocol v1.0: `contracts/robot-protocol-v1.json` and `docs/ROBOT_PROTOCOL.md`
- Architecture: `docs/ARCHITECTURE.md`
- API Reference: `docs/API.md`
- Hardware Integration Guide: `docs/HARDWARE_INTEGRATION.md`
- Deployment Guide: `docs/DEPLOYMENT.md`
- Milestone 3 Demo Checklist: `docs/MILESTONE_3_CHECKLIST.md`
- External-User Testing Template: `docs/EXTERNAL_USER_TESTING_TEMPLATE.md`
- Technical Decisions: `docs/TECHNICAL_DECISIONS.md`
- Known Limitations: `docs/KNOWN_LIMITATIONS.md`
- Competition Upgrade Roadmap: `docs/COMPETITION_ROADMAP.md`
- Check-in 2 Design Record: `docs/CHECKIN_2.md`
