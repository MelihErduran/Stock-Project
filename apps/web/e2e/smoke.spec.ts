import { expect, test } from "@playwright/test";

/**
 * Public smoke — no auth. Covers v3 landing + demo and v1 coexistence entrypoints.
 * Run with stack up: PLAYWRIGHT_BASE_URL=http://127.0.0.1:3000 npx playwright test
 */

test.describe("v3 public surfaces", () => {
  test("landing shows SignalOS hero and demo CTA", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByText("SignalOS").first()).toBeVisible();
    await expect(
      page.getByRole("heading", {
        name: /Every morning, we tell you what to pay attention to/i,
      }),
    ).toBeVisible();
    await expect(
      page.getByRole("link", { name: /Try the demo portfolio/i }),
    ).toBeVisible();
  });

  test("demo page loads without login", async ({ page }) => {
    await page.goto("/v3/demo");
    await expect(page.getByText(/demo/i).first()).toBeVisible({
      timeout: 15_000,
    });
    // Compliance footer copy
    await expect(
      page.getByText(/not investment recommendations/i).first(),
    ).toBeVisible({ timeout: 15_000 });
  });

  test("login and signup remain reachable (v1 coexistence)", async ({
    page,
  }) => {
    await page.goto("/login");
    await expect(page.getByRole("heading", { name: /sign in/i })).toBeVisible();
    await page.goto("/signup");
    await expect(
      page.getByRole("heading", { name: /create your account/i }),
    ).toBeVisible();
  });
});
