# Known Limitations

1. **Physical Hardware Integration Pending Lab Bench Testing**: `PhysicalRobotAdapter` implements the full v1.0 MQTT/HTTP contract and strict offline isolation, but physical ESP32/Raspberry Pi bench trials on TerraScout X1 are scheduled at the robotics laboratory.
2. **Computer Vision Scope**: The OpenCV HSV pipeline screens visible chlorosis and necrotic leaf spotting and detects low-foliage/poor-lighting images (`uncertain_or_unsupported`). It is **not** a clinically validated plant disease classifier and does not replace agronomist inspection.
3. **Soil Chemistry**: Capacitive moisture and temperature probes do not measure soil pH or NPK. Unmeasured chemical channels are explicitly stored and displayed as `null`. Water/probe EC is treated strictly as a salinity risk indicator, not laboratory saturated-paste `ECe`.
4. **Rule-Based Crop Suitability**: Crop suitability scores are deterministic threshold screenings based on FAO-29, FAO-56, UAE MOCCAE, and ICBA references — not a statistically validated ML yield-prediction model.
5. **Financial Projections**: Business Intelligence ROI figures are editable hypothetical scenarios and are explicitly separated from measured platform water/mission logs.
6. **Web Speech API Browser Support**: Voice recognition relies on browser `SpeechRecognition` support (best on Chrome/Edge over HTTPS/localhost); accessible text input fallback is always available.
