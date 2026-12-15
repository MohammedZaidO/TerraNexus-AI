import { test, expect, Page } from "@playwright/test";

const OP_USER = process.env.E2E_OPERATOR_USERNAME || "operator";
const OP_PASS = process.env.E2E_OPERATOR_PASSWORD || "e2e-operator-pass";
const VW_USER = process.env.E2E_VIEWER_USERNAME || "viewer";
const VW_PASS = process.env.E2E_VIEWER_PASSWORD || "e2e-viewer-pass";

async function signIn(page: Page, username = OP_USER, password = OP_PASS) {
  await page.locator('[data-testid="login-submit"], [data-testid="auth-role-badge"]').first().waitFor({ timeout: 10000 });
  const submit = page.getByTestId("login-submit");
  if (await submit.isVisible()) {
    await page.getByTestId("login-username").fill(username);
    await page.getByTestId("login-password").fill(password);
    await submit.click();
    await expect(page.getByTestId("auth-role-badge")).toBeVisible();
  }
}

test.describe("TerraNexus AI — Auth, Hardware Wizard, Milestone 3 E2E, RTL & Viewports", () => {
  test("1. Operator sign-in + onboarding + Milestone 3 end-to-end flow", async ({ page }) => {
    await page.goto("/");

    // Interactive onboarding appears on first visit
    const modal = page.getByTestId("onboarding-modal");
    await expect(modal).toBeVisible();
    await page.getByTestId("onboarding-next").click();
    await page.getByTestId("onboarding-next").click();
    await page.getByTestId("onboarding-finish").click();
    await expect(modal).toBeHidden();

    // Sign in as Operator
    await signIn(page, OP_USER, OP_PASS);
    await expect(page.getByTestId("robot-connection-pill")).toContainText("Connected");
    await page.screenshot({ path: "/tmp/e2e_desktop_command.png", fullPage: true });

    // Soil Lab -> Zone A -> Collect sample
    await page.goto("/soil");
    await page.getByTestId("soil-zone-select").selectOption("zone-a");
    await page.getByTestId("soil-collect-btn").click();
    await expect(page.getByTestId("soil-feedback")).toContainText("SMP-");

    // Irrigation -> Approve & Execute
    await page.goto("/irrigation?zone=zone-a");
    await page.getByTestId("irrigation-approve-execute-btn").click();
    await expect(page.getByTestId("irrigation-ack-banner")).toContainText("[COMPLETED]");

    // Mission history reflects events
    await page.goto("/");
    await expect(page.getByTestId("mission-history-list")).toContainText("CMD_PUMP_ON");
  });

  test("2. Arabic RTL localization + Light/Dark theme + Expert Mode", async ({ page }) => {
    await page.addInitScript(() => localStorage.setItem("tn_onboarding_done", "1"));
    await page.goto("/");
    await signIn(page);

    // Switch to Arabic
    await page.getByTestId("lang-toggle-btn").click();
    await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
    await expect(page.locator("html")).toHaveAttribute("lang", "ar");
    await expect(page.locator("h1")).toContainText("حالة المزرعة اليومية");

    // Mobile RTL screenshot
    await page.setViewportSize({ width: 390, height: 844 });
    await page.screenshot({ path: "/tmp/e2e_arabic_rtl_mobile.png", fullPage: true });

    // Switch to Expert Mode and Dark Theme
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.getByTestId("mode-expert-btn").click();
    await page.getByTestId("theme-toggle-btn").click();
    await expect(page.locator("html")).toHaveClass(/dark/);

    // Switch back to English
    await page.getByTestId("lang-toggle-btn").click();
    await expect(page.locator("html")).toHaveAttribute("dir", "ltr");
  });

  test("3. Simulation vs Physical isolation + Emergency Stop", async ({ page }) => {
    await page.addInitScript(() => localStorage.setItem("tn_onboarding_done", "1"));
    await page.goto("/robot");
    await signIn(page);

    await page.getByTestId("hw-physical-btn").click();
    await expect(page.getByTestId("physical-offline-banner")).toBeVisible();

    await page.getByTestId("hw-sim-btn").click();
    await expect(page.getByTestId("robot-connection-pill")).toContainText("Connected");

    await page.getByTestId("header-estop-btn").click();
    await expect(page.getByTestId("header-reset-estop-btn")).toBeVisible();
    await page.getByTestId("header-reset-estop-btn").click();
    await expect(page.getByTestId("header-estop-btn")).toBeVisible();
  });

  test("4. Mobile, Tablet, Desktop responsiveness & all navigation routes", async ({ page }) => {
    await page.addInitScript(() => localStorage.setItem("tn_onboarding_done", "1"));
    await page.goto("/");
    await signIn(page);

    const routes = [
      "/",
      "/robot",
      "/hardware-setup",
      "/soil",
      "/twin",
      "/plant-health",
      "/irrigation",
      "/crops",
      "/treatments",
      "/assistant",
      "/analytics",
    ];
    for (const r of routes) {
      await page.goto(r);
      await expect(page.locator("h1")).toBeVisible();
    }

    for (const vp of [
      { width: 390, height: 844 },
      { width: 768, height: 1024 },
      { width: 1280, height: 800 },
    ]) {
      await page.setViewportSize(vp);
      await page.goto("/twin");
      await expect(page.getByTestId("digital-twin-map")).toBeVisible();
    }
  });

  test("5. Hardware Integration Wizard (pairing, interlock, bounded pump, E-stop)", async ({ page }) => {
    await page.addInitScript(() => localStorage.setItem("tn_onboarding_done", "1"));
    await page.goto("/hardware-setup");
    await signIn(page);

    // Generate 6-digit pairing code
    await page.getByTestId("wizard-generate-pairing").click();
    await expect(page.getByTestId("wizard-pairing-code")).toHaveText(/^\d{6}$/);

    // Motor test activates interlock -> servo & pump buttons disabled until Stop All
    await page.getByTestId("wizard-motor-fwd").click();
    await expect(page.getByTestId("wizard-interlock-banner")).toBeVisible();
    await expect(page.getByTestId("wizard-pump-test")).toBeDisabled();

    // Stop All clears interlock
    await page.getByTestId("wizard-stop-all").click();
    await expect(page.getByTestId("wizard-interlock-banner")).toBeHidden();
    await expect(page.getByTestId("wizard-pump-test")).toBeEnabled();

    // Run bounded plain-water pump test
    await page.getByTestId("wizard-pump-test").click();
    await expect(page.getByTestId("wizard-feedback")).toContainText("COMPLETED");

    await page.screenshot({ path: "/tmp/e2e_hardware_wizard.png", fullPage: true });
  });

  test("6. Read-only Viewer role cannot trigger physical actuators", async ({ page }) => {
    await page.addInitScript(() => localStorage.setItem("tn_onboarding_done", "1"));
    await page.goto("/hardware-setup");
    await signIn(page, VW_USER, VW_PASS);

    await expect(page.getByTestId("auth-role-badge")).toContainText("Viewer");
    await expect(page.getByTestId("wizard-motor-fwd")).toBeDisabled();
    await expect(page.getByTestId("wizard-pump-test")).toBeDisabled();
    await expect(page.getByTestId("wizard-generate-pairing")).toBeDisabled();
  });

  test("7. Network failure and recovery handling", async ({ page }) => {
    await page.addInitScript(() => localStorage.setItem("tn_onboarding_done", "1"));
    await page.goto("/");
    await signIn(page);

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

    fail = false;
    await page.getByTestId("network-error-banner").getByRole("button").click();
    await expect(page.getByTestId("network-error-banner")).toBeHidden();
  });
});
