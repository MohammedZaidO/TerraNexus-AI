# TerraNexus AI 2.0 — Vercel-Only Public Demonstration Deployment Guide

> **Official Live Production URL**: [https://terra-nexus-ai.vercel.app/](https://terra-nexus-ai.vercel.app/)

This guide explains how to deploy the **zero-cost public demonstration** of TerraNexus AI 2.0 using **Vercel only** (no Render, no paid backend, no paid GPU, and **zero impact** on the full local Windows USB `COM6` hardware deployment).

## 1. Exact Vercel Project Import Settings

1. Go to [https://vercel.com/new](https://vercel.com/new) and import `MohammedZaidO/TerraNexus-AI`.
2. Configure the following exact settings:
   - **Root Directory**: `frontend`
   - **Framework Preset**: `Next.js`
   - **Install Command**: `npm install`
   - **Build Command**: `npm run build`
   - **Output Directory**: `.next` (default)
   - **Node.js Version**: `20.x`
3. Add the following **Environment Variable** (for Production & Preview):
   - **Key**: `NEXT_PUBLIC_DEMO_MODE`
   - **Value**: `vercel_static`
4. Click **Deploy**.

## 2. What Runs Live in the Public Vercel Demo (Zero Hardcoded Fake Math)

| Capability | How It Runs on Vercel | Provenance Label |
|---|---|---|
| **Recorded COM6 Physical Evidence** | Loaded from `/demo-data/TerraNexus_AI_Physical_Evidence.json` (`34` packets, `26.7°C`, `64%`, ADC `613`, `1.261 kPa VPD`) | `recorded_physical_hardware_com6` (`connected: false`, `is_replay: true`) |
| **Tomato Disease Vision** | **Real browser-side ONNX Runtime Web (WASM)** executing `/demo-data/tomato_mobilenetv2.onnx` (`8.8 MB`) directly on user-uploaded or webcam leaf images | `browser_onnx_wasm_inference` |
| **Multi-Zone Irrigation Optimization** | **Real client-side FAO-56 Table 12 Kc & Priority-Ordered Fractional-Knapsack LP solver** (mathematically identical to SciPy HiGHS for single-budget allocation) | `labeled_simulation_comparison_client_side` |
| **Bilingual AI Agronomist** | **Real client-side deterministic 6-part EN/AR RTL reasoning engine** grounded in recorded COM6 evidence and FAO-56/MOCCAE/ICBA references | `offline_deterministic_agronomist` |
| **Research & Field CV Benchmark** | Loaded from `/demo-data/evaluation_report.json` & `/demo-data/field_cv_benchmark.json` (audited 4-candidate PlantDoc test set `n=145`) | Verified held-out test metrics |
| **AED Commercial Scalability Calculator** | Real client-side TCO, BOM & ROI sensitivity model in AED | Explicitly labeled planning estimates |

## 3. Preserving Local Windows Hardware Deployment (`COM6`)

- Local Windows launchers (`SETUP_WINDOWS.bat`, `START_TERRANEXUS.bat`, `LAUNCH_CALIBRATION_WIZARD.bat`) do **not** set `NEXT_PUBLIC_DEMO_MODE=vercel_static`.
- Locally, the frontend talks directly to FastAPI (`http://127.0.0.1:8000`) + PySerial `COM6` (`115200 baud`) + SQLite + CPU `onnxruntime` with full live hardware calibration and EEPROM verification.
