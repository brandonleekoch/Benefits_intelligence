import assert from "node:assert/strict";
import {createRequire} from "node:module";

const require = createRequire(import.meta.url);
const {chromium} = require(process.env.BI_PLAYWRIGHT_MODULE || "playwright");
const browser = await chromium.launch({executablePath: process.env.BI_CHROMIUM || "/usr/bin/chromium",
                                      args: ["--no-sandbox", "--disable-dev-shm-usage"]});
const pages = ["Executive Overview", "Billing Intelligence", "Reconciliation Center",
               "Enrollment Intelligence", "Eligibility Intelligence", "Operational Intelligence",
               "Data Observability", "Lineage & Investigation"];
const directory = process.env.BI_SCREENSHOTS || "docs/screenshots";
const errors = [];

try {
  for (const [mode, port] of [["demo", 8050], ["full", 8051]]) {
    const tab = await browser.newPage({viewport: {width: 1440, height: 1040}});
    tab.on("pageerror", error => errors.push(String(error)));
    const start = performance.now();
    const response = await tab.goto("http://127.0.0.1:" + port);
    assert.equal(response.status(), 200);
    await tab.locator("h1").waitFor();
    console.log(mode, "initial navigation milliseconds", (performance.now() - start).toFixed(1));
    for (const page of pages) {
      const begin = performance.now();
      await tab.getByRole("navigation").getByRole("link", {name: page, exact: true}).click();
      await tab.getByRole("heading", {name: page, level: 1, exact: true}).waitFor();
      assert.equal(await tab.locator("[aria-current=page]").textContent().then(s => s.trim()), page);
      assert.equal(await tab.getByRole("note").count(), 1);
      console.log(mode, page, Math.round(performance.now() - begin));
    }
    await tab.getByRole("link", {name: "Executive Overview", exact: true}).click();
    await tab.locator(".run-details summary").click();
    assert.match(await tab.locator(".run-details").innerText(), /Reconciliation run/);
    await tab.locator(".run-details summary").click();
    if (mode === "demo") {
      await tab.screenshot({path: directory + "/executive-light.jpg", type: "jpeg", quality: 83});
      const previousRun = await tab.locator("#run").inputValue();
      await tab.locator("#run").selectOption({label: "Small · 2023-01 to 2023-07 (exclusive)"});
      await tab.waitForURL(url => !!url.searchParams.get("run") && url.searchParams.get("run") !== previousRun);
      assert.match(await tab.locator(".page-heading").innerText(), /Small profile/);
    }
    await tab.getByRole("link", {name: "Billing Intelligence", exact: true}).click();
    const startFilter = performance.now();
    await tab.locator("#flow").selectOption("accounts");
    await tab.getByText("Account contributions", {exact: true}).first().waitFor();
    assert.equal(await tab.locator(".kpis").getByText("Expected insured premiums", {exact: true}).count(), 0);
    console.log(mode, "account flow filter milliseconds", (performance.now() - startFilter).toFixed(1));
    await tab.locator("#flow").selectOption("carrier detail");
    await tab.locator("#carrier").waitFor();
    await tab.locator("#carrier").selectOption({index: 1});
    await tab.getByRole("button", {name: "Apply filters"}).click();
    await tab.locator(".kpis").getByText("Carrier line total", {exact: true}).waitFor();
    assert.match(tab.url(), /carrier=/);
    await tab.getByRole("link", {name: "Reconciliation Center", exact: true}).click();
    await tab.locator("#rule").selectOption("CARRIER_HEADER");
    await tab.getByText("Carrier header controls are diagnostic.", {exact: false}).waitFor();
    assert.equal(await tab.locator(".kpis strong").filter({hasText: /^Unavailable$/}).count(), 5);
    await tab.getByRole("button", {name: "Late employment termination", exact: true}).click();
    await tab.locator(".scenario:visible").getByText("After termination receipt", {exact: true}).waitFor();
    await tab.locator("#rule").selectOption("CARRIER_PREMIUM");
    if (mode === "demo") {
      await tab.getByRole("button", {name: "Resolution and reopening", exact: true}).click();
      await tab.locator(".scenario:visible").getByText("Posted adjustment", {exact: true}).waitFor();
      await tab.locator("#theme").selectOption("dark");
      assert.equal(await tab.locator("html").getAttribute("data-theme"), "dark");
      await tab.screenshot({path: directory + "/reconciliation-dark.jpg", type: "jpeg", quality: 83});
    } else {
      await tab.getByRole("link", {name: "Data Observability", exact: true}).click();
      await tab.screenshot({path: directory + "/observability-full.jpg", type: "jpeg", quality: 83});
    }
    await tab.close();
  }

  const phone = await browser.newPage({viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true});
  phone.on("pageerror", error => errors.push(String(error)));
  await phone.goto("http://127.0.0.1:8050/enrollment");
  await phone.locator("#theme").selectOption("light");
  await phone.locator("#category").selectOption({index: 1});
  await phone.getByRole("button", {name: "Apply filters"}).click();
  await phone.getByRole("heading", {name: "Enrollment Intelligence", level: 1}).waitFor();
  assert.equal(await phone.evaluate(() => document.documentElement.scrollWidth), 390);
  await phone.screenshot({path: directory + "/enrollment-mobile.jpg", type: "jpeg", quality: 83});
  const bad = await phone.goto("http://127.0.0.1:8050/enrollment?month=1999-10-01");
  assert.equal(bad.status(), 400);
  assert.equal(errors.length, 0, errors.join("\n"));
  console.log("Passed 16 page navigations, filters, fixture scenarios, theme, mobile and invalid context.");
} finally {
  await browser.close();
}
