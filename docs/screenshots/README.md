# Browser evidence

These JPEGs were captured by Playwright in local Chromium from the running application. The portfolio examples use validated aggregate snapshots.

| Capture | Mode | Viewport |
|---|---|---|
| [Executive Overview](executive-light.jpg) | Development demo, light | 1440 × 1040 |
| [Billing Intelligence](billing-light.jpg) | Development demo, insurance flow | 1440 × 1040 |
| [Lineage and Investigation](lineage-light.jpg) | Development demo, bounded source and model lineage | 1440 × 1040 |
| [Reconciliation Center](reconciliation-dark.jpg) | Small demo, dark, controlled resolution and reopening selected | 1440 × 1040 |
| [Data Observability](observability-full.jpg) | Development full PostgreSQL reader | 1440 × 1040 |
| [Enrollment on mobile](enrollment-mobile.jpg) | Development demo with a benefit category selected, light | 390 × 844 |

Run both modes on ports 8050 and 8051 and then execute `node bi/browser_checks.mjs` with Playwright and a Chromium executable. Set BI_CHROMIUM if Chromium is outside /usr/bin/chromium and BI_PLAYWRIGHT_MODULE if Playwright is installed outside the default Node module search path. The script tests navigation, run selection, filters, the controlled scenarios, evidence nulls, themes, and the mobile viewport.
