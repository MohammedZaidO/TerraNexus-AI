# TerraNexus AI — Milestone 3 Demonstration Video Voiceover Script

**Duration Target:** ~3 minutes 40 seconds (10 Scenes)  
**Resolution:** 1920 × 1080 (Full HD, 30 fps, H.264 MP4)  
**Voice:** Professional English (`en-US-AndrewNeural` via free local `edge-tts`, zero paid media generation)  
**Team:** The Elites | **Track:** Environment | **Tagline:** *Every drop matters. Every plant understood.*

---

### Scene 1 — Problem & Regional Relevance (Al Dhafra, UAE)
> Across Al Dhafra and the wider UAE, agriculture operates under extreme heat, high evaporative demand, and scarce freshwater. Farmers need clear, timely answers to three daily questions: when to irrigate, how their crops are responding, and whether environmental stress demands intervention. TerraNexus AI — built by Team The Elites — is a multimodal agricultural intelligence and predictive water-management platform built around one principle: every drop matters, and every plant is understood. Following feedback from our academic supervisor, we pivoted our working core from mobile robotic soil sampling to scalable stationary sensing with TerraNode UNO, while preserving our TerraScout robotics work as a future extension.

### Scene 2 — TerraNexus System Architecture
> Rather than a simple soil-moisture gauge, TerraNexus AI integrates a complete end-to-end engineering pipeline. Stationary soil and climate sensors feed an Arduino Uno node over USB serial into a Python validation gateway, which updates a plant-level digital twin, fuses measurements with local CPU computer vision, solves constrained multi-zone water allocation with SciPy, and delivers bilingual farmer decision support. Crucially, the entire working core runs locally on a standard Windows laptop with zero paid cloud AI services.

### Scene 3 — Physical Hardware Verification (`RECORDED PHYSICAL HARDWARE SESSION — COM6`)
> Here we replay the genuine physical hardware session captured on our team leader's Windows laptop over COM6 at 115,200 baud. As clearly labeled across the interface, this is a recorded physical hardware session — never misrepresented as currently connected live USB. The original session logged 34 verified packets from device terranode-uno-01 with zero duplicate packets, zero parsing errors, and zero reconnects, recording 26.7 degrees Celsius, 64 percent relative humidity, raw soil ADC 613, and a calculated air VPD of 1.261 kilopascals. Because the soil probe was uncalibrated during this capture, the system honestly reports UNCALIBRATED instead of inventing a percentage, while supporting two-point dry and moist calibration stored to both Uno EEPROM and SQLite.

### Scene 4 — Farm Digital Twin (Zone B, Plant T-01)
> Within the Farm Digital Twin and Soil Laboratory, physical observations are bound directly to Zone B Tomatoes and Plant T-01. Operators can inspect live or recorded temperature, relative humidity, raw soil ADC, and Tetens air VPD alongside explicit data-source badges. Unmeasured channels such as electrical conductivity and pH are strictly displayed as unavailable, cleanly separating recorded physical data, calculated indicators, and simulated farm zones.

### Scene 5 — AI-Powered Crop Health (CPU ONNX + CAM + Evidence Fusion)
> On the Live AI Vision page, TerraNexus AI executes a real 8.8-megabyte MobileNetV2 ONNX model locally on CPU in roughly two milliseconds per leaf image, supporting both webcam capture and image upload. Here, running inference on a licensed field tomato leaf produces suspected classifications, confidence scores, and a Class Activation Map heatmap highlighting the exact leaf regions driving the prediction. Visual outputs are then fused with environmental evidence — temperature, humidity, VPD, and soil readings — and guarded by confidence and entropy rejection thresholds. Every result is framed as preliminary screening to support human inspection, never as a definitive agricultural diagnosis.

### Scene 6 — Predictive Water Intelligence (SciPy HiGHS Optimizer)
> On Water Intelligence, our constrained linear programming solver — built with SciPy HiGHS and aligned with FAO-56 crop coefficients and the UAE National Guideline for Efficient Irrigation — allocates limited daily water budgets across multiple farm zones. Using a clearly labeled simulated calibrated scenario, the dashboard compares conventional fixed-schedule and unconstrained threshold refills against equal splits and priority-weighted optimization under identical assumptions. The optimizer eliminates over-application and lowers stress-weighted unmet demand within budget, while strictly presenting simulated proposals that require human approval — never claiming unmeasured real-world water savings.

### Scene 7 — Bilingual Agricultural Intelligence (English & Arabic RTL)
> Accessibility matters in the field. TerraNexus AI switches seamlessly between English and full Arabic right-to-left layouts, with both Farmer and Expert views. Operators can ask the AI Agronomist about soil conditions, VPD stress, or irrigation proposals. Deterministic offline responses are grounded directly in live application measurements and agricultural guidelines, cleanly separated from optional local Ollama or cloud language models.

### Scene 8 — Research & Validation Transparency
> Scientific honesty is built directly into the Research and Validation dashboard. Judges and engineers can inspect all five compiled Arduino Uno sketches, nineteen passing backend tests, and full model provenance: our ONNX classifier is exported from the Apache-2.0 pretrained PlantVillage MobileNetV2 model, not trained from scratch by our team. While held-out PlantVillage accuracy reaches 99 percent at 2 milliseconds on CPU, our full audit across 744 in-the-wild PlantDoc field tomato images yields 30.1 percent accuracy and 0.21 macro F1 — transparently documenting lab-to-field domain shift and justifying our uncertainty rejection and human-in-the-loop safeguards.

### Scene 9 — Scalability & Business Value
> Because each stationary TerraNode uses low-cost, off-the-shelf components, farms can scale monitoring across multiple zones without complex robotics maintenance. Our Business Intelligence view separates measured session metrics from projected scenarios, while our future roadmap — clearly distinguished from implemented Milestone 3 features — outlines solar-powered wireless nodes, gravimetrically calibrated VWC and salinity probes, and human-approved drip-valve actuation alongside our preserved TerraScout X1 rover.

### Scene 10 — Physical Proof & Closing
> Next, we reserve this closing segment for our live physical Arduino Uno bench recording captured on COM6. TerraNexus AI by Team The Elites — Tatweer Hackathon Environment Track. Every drop matters. Every plant understood.
