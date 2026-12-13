# Final Competition Upgrade Roadmap (16–19 December 2026)

## Phase 1 — Robotics Lab Hardware Integration (16 Dec)
- Flash ESP32/Raspberry Pi firmware implementing `contracts/robot-protocol-v1.json` over Mosquitto MQTT (QoS 1, `retain=false` on commands, LWT on status).
- Perform two-point wet/dry capacitive soil probe calibration using real Al Dhafra sandy loam soil samples.
- Verify hardware E-stop relay, 2-second movement deadman watchdog, and ultrasonic obstacle stop (<35 cm).

## Phase 2 — Controlled Irrigation & Vision Validation Trials (17 Dec)
- Run repeated trials comparing fixed-schedule irrigation vs TerraNexus physics-guided bounded irrigation (log delivered liters via inline flow sensor and post-irrigation moisture compliance).
- Evaluate lightweight pretrained ONNX leaf-stress models (e.g., MobileNetV3 trained on public PlantVillage / arid-crop leaf datasets) with held-out validation metrics before enabling any disease-class labels.

## Phase 3 — External User Testing & Arabic UX Refinement (18 Dec)
- Conduct real external-user testing sessions (target >= 2–4 participants) using `docs/EXTERNAL_USER_TESTING_TEMPLATE.md` and record real observations.
- Refine Arabic terminology and Farmer Mode touch ergonomics based on observed friction.

## Phase 4 — Final Packaging & Live Demo Rehearsal (19 Dec)
- Run full Pytest + Playwright regression suite against final release commit.
- Rehearse live end-to-end Milestone 3 + Final submission demonstration with both physical TerraScout X1 and deterministic simulator fallback toggle.
