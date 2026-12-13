# Technical Decision Log

| ID | Decision | Rationale | Trade-offs |
|---|---|---|---|
| TD-01 | **Shared JSON Schema v1.0 (`contracts/robot-protocol-v1.json`)** | Guarantees simulator and physical ESP32/RPi firmware obey identical telemetry/command contracts with strict `null` missing-value rules. | Requires schema version bump for breaking field changes. |
| TD-02 | **SQLite default + PostgreSQL/PostGIS via SQLAlchemy** | Allows zero-infrastructure execution on any laptop while preserving clean upgrade path to PostGIS in Docker/production. | Spatial polygon queries are computed in Python rather than PostGIS SQL when using SQLite. |
| TD-03 | **Deterministic Safety Gateway in `RobotManager`** | Enforces E-stop, command expiry, deduplication, stale-telemetry checks, and human `approval_id` independently of UI or LLM. | Adds one approval round-trip before `PUMP_ON` (intentional safety requirement). |
| TD-04 | **OpenCV HSV Foliage Screening instead of unvalidated deep disease claims** | Runs in <30ms on CPU/laptops with transparent visual evidence (bounding boxes + coverage %) and explicit `uncertain_or_unsupported` state. | Screens visible color/lesion stress only; cannot distinguish specific fungal vs bacterial pathogens without a validated dataset/model. |
| TD-05 | **Next.js API Rewrites for Runtime Hardware Switching** | Frontend calls relative `/api/*` paths; switching `simulation` ↔ `physical` happens via backend state without rebuilding the frontend. | Requires backend proxy or `NEXT_PUBLIC_API_URL` in split deployments. |
| TD-06 | **Deterministic Bilingual Assistant Fallback** | Guarantees 100% functional EN/AR tool-backed answers and safe action proposals even when no local Ollama/vLLM server is running. | Less conversational nuance than a large hosted LLM when offline, but zero hallucination risk on sensor values. |
