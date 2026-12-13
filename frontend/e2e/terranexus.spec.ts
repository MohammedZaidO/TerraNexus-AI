import { test, expect } from "@playwright/test";

test.describe("TerraNexus AI — Milestone 3 E2E, RTL, Viewports & Safety", () => {
  test("1. User onboarding + Milestone 3 end-to-end flow", async ({ page }) => {
    await page.goto("/");

    // Interactive onboarding appears on first visit
    const modal = page.getByTestId("onboarding-modal");
    await expect(modal).toBeVisible();
    await page.getByTestId("onboarding-next").click();
    await page.getByTestId("onboarding-next").click();
    await page.getByTestId("onboarding-finish").click();
    await expect(modal).toBeHidden();

    // Verify robot connected in simulation mode
    await expect(page.getByTestId("robot-connection-pill")).toContainText("Connected");

    // Step 2 & 3: Go to Soil Lab, select Zone A, collect soil sample
    await page.goto("/soil");
    await page.getByTestId("soil-zone-select").selectOption("zone-a");
    await page.getByTestId("soil-collect-btn").click();
    await expect(page.getByTestId("soil-feedback")).toContainText("SMP-");

    // Step 4-8: Go to Intelligent Irrigation, approve & execute bounded irrigation
    await page.goto("/irrigation?zone=zone-a");
    await page.getByTestId("irrigation-approve-execute-btn").click();
    await expect(page.getByTestId("irrigation-ack-banner")).toContainText("[COMPLETED]");

    // Step 9: Mission history reflects events
    await page.goto("/");
    await expect(page.getByTestId("mission-history-list")).toContainText("CMD_PUMP_ON");
  });

  test("2. Arabic RTL localization + Light/Dark theme + Expert Mode", async ({ page }) => {
    await page.addInitScript(() => localStorage.setItem("tn_onboarding_done", "1"));
    await page.goto("/");

    // Switch to Arabic
    await page.getByTestId("lang-toggle-btn").click();
    await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
    await expect(page.locator("html")).toHaveAttribute("lang", "ar");
    await expect(page.locator("h1")).toContainText("حالة المزرعة اليومية");

    // Switch to Expert Mode and Dark Theme
    await page.getByTestId("mode-expert-btn").click();
    await page.getByTestId("theme-toggle-btn").click();
    await expect(page.locator("html")).toHaveClass(/dark/);

    // Switch back to English & Light for clean state
    await page.getByTestId("lang-toggle-btn").click();
    await expect(page.locator("html")).toHaveAttribute("dir", "ltr");
  });

  test("3. Simulation vs Physical isolation + Emergency Stop", async ({ page }) => {
    await page.addInitScript(() => localStorage.setItem("tn_onboarding_done", "1"));
    await page.goto("/robot");

    // Switch to physical mode: must show offline banner, no silent fallback
    await page.getByTestId("hw-physical-btn").click();
    await expect(page.getByTestId("physical-offline-banner")).toBeVisible();

    // Switch back to simulation
    await page.getByTestId("hw-sim-btn").click();
    await expect(page.getByTestId("robot-connection-pill")).toContainText("Connected");

    // Trigger & reset E-STOP
    await page.getByTestId("header-estop-btn").click();
    await expect(page.getByTestId("header-reset-estop-btn")).toBeVisible();
    await page.getByTestId("header-reset-estop-btn").click();
    await expect(page.getByTestId("header-estop-btn")).toBeVisible();
  });

  test("4. Mobile, Tablet, and Desktop viewport responsiveness", async ({ page }) => {
    await page.addInitScript(() => localStorage.setItem("tn_onboarding_done", "1"));
    for (const vp of [
      { width: 390, height: 844 }, // Mobile
      { width: 768, height: 1024 }, // Tablet
      { width: 1280, height: 800 }, // Desktop
    ]) {
      await page.setViewportSize(vp);
      await page.goto("/");
      await expect(page.locator("h1")).toBeVisible();
      await page.goto("/twin");
      await expect(page.getByTestId("digital-twin-map")).toBeVisible();
    }
  });

  test("5. Network failure and recovery handling", async ({ page }) => {
    await page.addInitScript(() => localStorage.setItem("tn_onboarding_done", "1"));
    let fail = true;
    await page.route("**/api/robot/status", (route) => {
      if (fail) {
        route.abort("failed");
      } else {
        route.continue();
      }
    });

    await page.goto("/");
    await expect(page.getByTestId("network-error-banner")).toBeVisible();

    // Restore network and click Retry Now
    fail = false;
    await page.getByTestId("network-error-banner").getByRole("button").click();
    await expect(page.getByTestId("network-error-banner")).toBeHidden();
  });
});
