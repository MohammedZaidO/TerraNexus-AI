# Milestone 3 Demonstration Checklist (15 December 2026)

- [ ] **1. Connect to Robot**: Verify `Connected` status in Simulation mode (or Physical mode at the robotics lab).
- [ ] **2. Onboarding & Bilingual RTL**: Open Guide modal, toggle `العربية` (verify RTL layout), toggle Light/Dark theme, toggle Farmer Mode ↔ Expert Mode.
- [ ] **3. Navigate to Dry Zone**: Open **Robot Control** or **Digital Twin** and navigate TerraScout X1 to `Zone A — North Date Palm Grove`.
- [ ] **4. Collect Soil Sample**: Click **Collect Soil Sample** in Soil Lab; confirm unique `SMP-...` ID, raw ADC vs calibrated moisture %, and explicit `null` for unmeasured pH/NPK.
- [ ] **5. Inspect Soil Condition & Recommendation**: Confirm `DRY` classification and bilingual actionable recommendation.
- [ ] **6. Review Transparent Irrigation Plan**: Open **Intelligent Irrigation** for `Zone A`; review recommended liters, duration, assumptions, confidence, and safety interlocks.
- [ ] **7. Approve & Execute Bounded Irrigation**: Click **Approve & Run Irrigation**; confirm `[COMPLETED]` command acknowledgement and measured liters delivered.
- [ ] **8. Verify Mission History**: Return to **Command Center**; confirm `CMD_SAMPLE_SOIL`, `IRRIGATION_APPROVED`, and `CMD_PUMP_ON` appear in Mission History.
- [ ] **9. Safety & Isolation Proof**:
  - Toggle **Physical Hardware** → verify offline banner and zero silent fallback to simulated telemetry.
  - Trigger **EMERGENCY STOP** → verify `MOVE` is blocked (`ESTOP_ACTIVE`), then reset with operator confirmation.
- [ ] **10. Plant Health & AI Assistant**: Capture rover leaf snapshot (OpenCV annotated evidence), ask bilingual assistant a question, and verify proposed action requires human approval.
