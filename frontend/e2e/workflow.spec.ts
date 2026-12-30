import { test, expect } from "@playwright/test";

test("planner, comparisons, scenarios, language and save", async ({
  page,
}, info) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Plan your next season." }),
  ).toBeVisible();
  await expect(page.getByText("historical price records")).toBeVisible({
    timeout: 30000,
  });
  await expect(page.locator(".market-report-date").first()).toBeVisible({
    timeout: 35000,
  });
  await expect(page.locator(".weather-temp").first()).toBeVisible({
    timeout: 20000,
  });
  await page.screenshot({
    path: `test-results/${info.project.name}-landing.png`,
    fullPage: true,
  });
  await page.getByRole("button", { name: "Start planning" }).click();
  await page
    .getByRole("button", { name: "Two acres • limited irrigation" })
    .click();
  await page.getByLabel("Land area (acres)").fill("2");
  await page.getByLabel("Cultivation budget (₹)").fill("65000");
  await page.getByRole("button", { name: "Analyze my farm" }).click();
  await expect(
    page.getByRole("heading", { name: "Recommendations", exact: true }),
  ).toBeVisible({ timeout: 60000 });
  await expect(page.locator(".crop-card").first()).toBeVisible();
  await page.screenshot({
    path: `test-results/${info.project.name}-dashboard.png`,
    fullPage: true,
  });
  const navigate = async (name: string) => {
    if (info.project.name === "mobile")
      await page.getByRole("button", { name: "Open menu" }).click();
    await page
      .locator("nav")
      .getByRole("button", { name, exact: true })
      .click();
  };
  await navigate("Compare crops");
  await expect(page.locator("tbody tr").first()).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Risk comparison" }),
  ).toBeVisible();
  await navigate("Profit & risk");
  await expect(
    page.getByRole("heading", { name: "Cultivation costs" }),
  ).toBeVisible();
  await navigate("What-if simulator");
  await page.getByRole("button", { name: "Price −20%" }).click();
  await expect(
    page.getByText("Break-even price", { exact: true }),
  ).toBeVisible();
  await navigate("Diversification");
  await page.getByRole("button", { name: "Check allocation" }).click();
  await expect(page.locator(".message.success")).toBeVisible();
  await navigate("Market trends");
  await expect(
    page.getByRole("heading", {
      name: /Historical price and harvest (forecast|estimate)/,
    }),
  ).toBeVisible();
  await navigate("AI assistant");
  await page
    .getByRole("button", { name: "What happens to my profit if prices fall?" })
    .click();
  await expect(page.locator(".assistant-bubble")).toBeVisible({
    timeout: 65000,
  });
  await page.getByRole("button", { name: "తెలుగు", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "AI సహాయకుడు" }).first(),
  ).toBeVisible();
  await page.getByRole("button", { name: "EN", exact: true }).click();
  await navigate("Data & methods");
  await expect(
    page.getByText("Random Forest", { exact: true }).first(),
  ).toBeVisible();
  await navigate("Recommendations");
  page.once("dialog", (d) => d.accept("Browser test plan"));
  await page.getByRole("button", { name: "Save this plan" }).click();
  await expect(page.getByText("Plan saved")).toBeVisible();
  await navigate("Saved plans");
  await expect(
    page.getByRole("heading", { name: "Browser test plan" }).first(),
  ).toBeVisible();
  await page.getByRole("button", { name: "Open plan" }).first().click();
  await expect(page.locator(".crop-card").first()).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth + 1,
    ),
  ).toBeTruthy();
  expect(errors).toEqual([]);
});

test("editing farm inputs recalculates forecasts and explains budget limits", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Start planning" }).click();
  await page
    .getByRole("button", { name: "Two acres • limited irrigation" })
    .click();
  await page.getByLabel("Sowing date").fill("2027-06-10");
  const submit = async () => {
    const response = page.waitForResponse(
      (r) =>
        r.url().endsWith("/api/recommendations") &&
        r.request().method() === "POST",
    );
    await page
      .getByRole("button", { name: "Analyze my farm", exact: true })
      .click();
    const result = await response;
    expect(result.ok()).toBeTruthy();
    await expect(
      page.getByRole("heading", { name: "Recommendations", exact: true }),
    ).toBeVisible();
    return result.json();
  };
  const first = await submit();
  expect(first.recommendations.length).toBeGreaterThan(0);
  await expect(page.getByRole("heading", { name: "More crops to consider" })).toBeVisible();
  const cropOptions = page.getByRole("region", { name: "More crops to consider" });
  await expect(cropOptions.getByText("Pearl millet (bajra)", { exact: true }).first()).toBeVisible();
  await page.getByRole("button", { name: "Edit farm", exact: true }).click();
  await page.getByLabel("Land area (acres)").fill("10");
  await expect(
    page.getByText(
      "Farm details changed. Analyze again to refresh your results.",
    ),
  ).toBeVisible();
  const large = await submit();
  expect(large.profile.acres).toBe(10);
  expect(large.recommendations).toHaveLength(0);
  expect(large.crops.some((c) => c.forecast.price > 0)).toBeTruthy();
  await expect(
    page.getByRole("heading", { name: "No crop meets every farm constraint" }),
  ).toBeVisible();
  await expect(
    page.getByText("Additional budget required").first(),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Edit farm", exact: true })
    .first()
    .click();
  await page.getByLabel("Land area (acres)").fill("2");
  await page.getByLabel("Water availability").selectOption("Medium");
  await page
    .getByRole("combobox", { name: "Season", exact: true })
    .selectOption("Rabi");
  expect(
    (await page.getByLabel("Sowing date").inputValue()).slice(5, 7),
  ).toMatch(/^(01|10|11|12)$/);
  await page.getByLabel("Sowing date").fill("2026-12-20");
  const rabi = await submit();
  expect(rabi.profile.season).toBe("Rabi");
  expect(rabi.recommendations.length).toBeGreaterThan(0);
  expect(
    rabi.crops.find((c) => c.crop === "maize").forecast.harvest_date,
  ).not.toEqual(
    first.crops.find((c) => c.crop === "maize").forecast.harvest_date,
  );
  await page.getByRole("button", { name: "Edit farm", exact: true }).click();
  await page
    .getByRole("combobox", { name: "District", exact: true })
    .selectOption("Karimnagar");
  await expect(
    page.getByRole("combobox", { name: "Market", exact: true }),
  ).toHaveValue("Karimnagar");
  await page.getByLabel("Sowing date").fill("2027-06-10");
  await expect(
    page.getByRole("combobox", { name: "Season", exact: true }),
  ).toHaveValue("Kharif");
  const district = await submit();
  const maize = district.crops.find((c) => c.crop === "maize");
  expect(maize.forecast.reference_market).toBeTruthy();
  expect(maize.forecast.estimate_type).toBe("model_forecast");
  expect(maize.forecast.price).toBeGreaterThan(0);
});
