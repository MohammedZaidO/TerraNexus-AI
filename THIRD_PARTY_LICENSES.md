# Third-Party Licenses & Asset Attribution

All redistributed weights, evaluation references, firmware libraries, and runtime dependencies used by **TerraNexus AI** are open-source and appropriately licensed for academic and competition evaluation.

## 1. Redistributed Machine-Learning Model Weights

| File in Repository | Upstream Source | License | Notes |
|---|---|---|---|
| `backend/ml/models/tomato_mobilenetv2.onnx` | [`neghani/plantvillage-mobilenetv2`](https://huggingface.co/neghani/plantvillage-mobilenetv2) (Hugging Face) | **Apache License 2.0** | Exported to dual-output ONNX (10-class tomato logits + `1280x7x7` feature map for Class Activation Map explainability). Not trained from scratch by Team The Elites. |

## 2. Evaluation Datasets (Not Redistributed in Repository)

| Dataset | Source | License / Usage |
|---|---|---|
| **PlantVillage** (tomato subset, 200 held-out deduplicated images) | Hughes & Salathé (2015) / Hugging Face mirrors | **CC0 1.0 Public Domain** — used strictly for held-out evaluation; raw images are not redistributed in this repository. |
| **PlantDoc** (`Project-AgML/plant_doc_classification`, 744 tomato field images, `train` split) | Singh et al. (2020), *PlantDoc: A Dataset for Visual Plant Disease Detection* | **CC BY 4.0** — used strictly for independent cross-domain field audit; raw images are not redistributed in this repository. |

## 3. Core Software & Firmware Dependencies

- **Backend**: FastAPI (MIT), Uvicorn (BSD-3-Clause), SQLAlchemy (MIT), Pydantic (MIT), PySerial (BSD-3-Clause), ONNX Runtime (MIT), NumPy (BSD-3-Clause), SciPy (BSD-3-Clause), Pillow (HPND), OpenCV-Python-Headless (Apache-2.0).
- **Frontend**: Next.js (MIT), React (MIT), Tailwind CSS (MIT), Lucide Icons (ISC).
- **Arduino Uno Firmware Libraries**: Adafruit `DHT sensor library` (MIT), `Adafruit Unified Sensor` (Apache-2.0), Arduino AVR Core / `EEPROM` (LGPL-2.1).
- **Video Generation Tools** (build-time scripts only, not bundled in runtime): FFmpeg (LGPL/GPL), `edge-tts` (GPL-3.0), Playwright (Apache-2.0).

## 4. Methodological References (Non-Software)

- Allen, R. G., Pereira, L. S., Raes, D., & Smith, M. (1998). *Crop Evapotranspiration — Guidelines for Computing Crop Water Requirements*, **FAO Irrigation and Drainage Paper 56**.
- **UAE National Guideline for Efficient Irrigation** (Ministry of Climate Change and Environment / Abu Dhabi Agriculture and Food Safety Authority) — cited as methodological context for arid-zone irrigation scheduling.
