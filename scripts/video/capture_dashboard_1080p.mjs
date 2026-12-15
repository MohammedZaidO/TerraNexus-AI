import { chromium } from "/home/ubuntu/repos/TerraNexus-AI/frontend/node_modules/playwright/index.mjs";
import fs from "node:fs";
import path from "node:path";

const BASE = "http://127.0.0.1:3000";
const OUT_DIR = "/home/ubuntu/repos/TerraNexus-AI/docs/screenshots";
fs.mkdirSync(OUT_DIR, { recursive: true });

async function main() {
  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext({ viewport: { width: 1920, height: 1080 } });
  await context.addInitScript(() => {
    window.localStorage.setItem("terranexus_onboarded", "1");
    window.localStorage.setItem("terranexus_onboarding_done", "1");
  });
  const page = await context.newPage();

  // 1. Login as operator (dismiss onboarding modal if shown)
  await page.goto(BASE, { waitUntil: "networkidle" });
  const modal = page.locator('[data-testid="onboarding-modal"]');
  if (await modal.isVisible()) {
    const closeBtn = modal.locator("button").first();
    await closeBtn.click();
    await page.waitForTimeout(300);
  }
  await page.fill('input[type="text"], input[name="username"]', "operator");
  await page.fill('input[type="password"]', process.env.OPERATOR_PASSWORD || "terranexus-lab-op");
  await page.click('[data-testid="login-submit"]');
  await page.waitForTimeout(1800);

  // 2. Load Recorded COM6 Evidence via Hardware Setup button
  await page.goto(`${BASE}/hardware-setup`, { waitUntil: "networkidle" });
  await page.waitForTimeout(1000);
  const replayBtn = page.locator('[data-testid="toggle-com6-replay-btn"]');
  if (await replayBtn.isVisible()) {
    const txt = await replayBtn.innerText();
    if (txt.includes("Load Recorded")) {
      await replayBtn.click();
      await page.waitForTimeout(1500);
    }
  }
  await page.screenshot({ path: path.join(OUT_DIR, "03_hardware_com6_replay.png"), fullPage: false });
  await page.evaluate(() => window.scrollTo(0, 560));
  await page.waitForTimeout(600);
  await page.screenshot({ path: path.join(OUT_DIR, "03b_hardware_raw_ndjson.png"), fullPage: false });

  // 3. Scene 1 — Farm Overview with Recorded COM6 Replay active
  await page.goto(BASE, { waitUntil: "networkidle" });
  await page.waitForTimeout(1200);
  await page.screenshot({ path: path.join(OUT_DIR, "01_farm_overview.png"), fullPage: false });

  // 4. Scene 4 — Digital Twin + Soil Laboratory
  await page.goto(`${BASE}/twin`, { waitUntil: "networkidle" });
  await page.waitForTimeout(1200);
  await page.screenshot({ path: path.join(OUT_DIR, "04_digital_twin.png"), fullPage: false });

  await page.goto(`${BASE}/soil`, { waitUntil: "networkidle" });
  await page.waitForTimeout(1200);
  await page.screenshot({ path: path.join(OUT_DIR, "04b_soil_lab.png"), fullPage: false });

  // 5. Scene 5 — Live AI Vision (Real ONNX + CAM inference on licensed PlantDoc Early_blight tomato leaf)
  await page.goto(`${BASE}/plant-health`, { waitUntil: "networkidle" });
  await page.waitForTimeout(1000);
  const sampleImg = "/tmp/demo_leaf_samples/Tomato___Early_blight.jpg";
  if (fs.existsSync(sampleImg)) {
    const fileInput = page.locator('input[type="file"]').first();
    await fileInput.setInputFiles(sampleImg);
    await page.waitForTimeout(800);
    const analyzeBtn = page.locator("button", { hasText: /Analyze|Run Tomato|Infer|Scan/i }).first();
    if (await analyzeBtn.isVisible()) {
      await analyzeBtn.click();
      await page.waitForTimeout(2500);
    }
  }
  await page.screenshot({ path: path.join(OUT_DIR, "05_ai_vision_onnx_cam.png"), fullPage: false });
  await page.evaluate(() => window.scrollTo(0, 420));
  await page.waitForTimeout(500);
  await page.screenshot({ path: path.join(OUT_DIR, "05b_ai_vision_fusion.png"), fullPage: false });

  // 6. Scene 6 — Predictive Water Intelligence (SciPy HiGHS Optimizer)
  await page.goto(`${BASE}/irrigation`, { waitUntil: "networkidle" });
  await page.waitForTimeout(1500);
  await page.screenshot({ path: path.join(OUT_DIR, "06_water_intelligence.png"), fullPage: false });
  await page.evaluate(() => window.scrollTo(0, 450));
  await page.waitForTimeout(500);
  await page.screenshot({ path: path.join(OUT_DIR, "06b_water_comparison.png"), fullPage: false });

  // 7. Scene 7 — Bilingual AI Agronomist (EN + AR RTL)
  await page.goto(`${BASE}/assistant`, { waitUntil: "networkidle" });
  await page.waitForTimeout(1200);
  const chatInput = page.locator('input[type="text"], textarea').first();
  if (await chatInput.isVisible()) {
    await chatInput.fill("What do the current Zone B temperature, humidity, and VPD readings mean for irrigation?");
    await page.locator('button[type="submit"]').first().click();
    await page.waitForTimeout(1800);
  }
  await page.screenshot({ path: path.join(OUT_DIR, "07_assistant_en.png"), fullPage: false });

  // Toggle Arabic RTL
  const langBtn = page.locator('[data-testid="lang-toggle-btn"]');
  if (await langBtn.isVisible()) {
    await langBtn.click();
    await page.waitForTimeout(1000);
  }
  await page.screenshot({ path: path.join(OUT_DIR, "07b_assistant_ar_rtl.png"), fullPage: false });
  // Switch back to EN for Research & Analytics
  if (await langBtn.isVisible()) {
    await langBtn.click();
    await page.waitForTimeout(800);
  }

  // 8. Scene 8 — Research & Validation
  await page.goto(`${BASE}/research`, { waitUntil: "networkidle" });
  await page.waitForTimeout(1400);
  await page.screenshot({ path: path.join(OUT_DIR, "08_research_validation.png"), fullPage: false });
  await page.evaluate(() => window.scrollTo(0, 520));
  await page.waitForTimeout(600);
  await page.screenshot({ path: path.join(OUT_DIR, "08b_research_matrix.png"), fullPage: false });

  // 9. Scene 9 — Business Intelligence
  await page.goto(`${BASE}/analytics`, { waitUntil: "networkidle" });
  await page.waitForTimeout(1200);
  await page.screenshot({ path: path.join(OUT_DIR, "09_business_analytics.png"), fullPage: false });

  // 10. Render Architecture SVG at 1920x1080 via Chromium for razor-sharp raster
  const svgPath = "file:///home/ubuntu/repos/TerraNexus-AI/docs/TerraNexus_AI_Architecture.svg";
  const svgPage = await context.newPage();
  await svgPage.setViewportSize({ width: 1920, height: 1080 });
  await svgPage.setContent(
    `<html><body style="margin:0;background:#0B1F17;display:flex;align-items:center;justify-content:center;width:1920px;height:1080px;"><img src="${svgPath}" style="width:1860px;height:auto;"/></body></html>`
  );
  await svgPage.waitForTimeout(500);
  await svgPage.screenshot({ path: path.join(OUT_DIR, "02_architecture_1080p.png"), fullPage: false });

  await browser.close();
  console.log("CAPTURED ALL 1080p SCENES ->", OUT_DIR);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
