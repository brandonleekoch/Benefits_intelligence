# Demo deployment

The WSGI entry in [bi/wsgi.py](../bi/wsgi.py) loads the checked-in synthetic demo. It always selects demo mode, including when a database variable happens to be set. Use the locked BI environment and Python 3.12. The root route is a readiness check because it verifies an actual publication before rendering. It has no remote database dependency.

## Local production-style smoke test

```bash
uv --directory bi sync --locked --no-dev
PYTHONPATH=src:. bi/.venv/bin/gunicorn --bind 127.0.0.1:8052 --workers 1 bi.wsgi:application
curl --fail http://127.0.0.1:8052/
```

Full mode remains a separate local workflow. Keep BENEFITS_BI_DSN, BENEFITS_WAREHOUSE_DSN, ledger credentials and cloud variables out of any demo host. Use PORT only to choose the network listener in the host's start command. The tracked demo data is 240,252 bytes. One web worker is a reasonable starting point for a low-traffic demonstration. Host memory and capacity have not been benchmarked.

## Live Render deployment

The owner deployed the synthetic demo on December 6, 2026 and confirmed Reconciliation Center in their browser. Local Chromium checks passed for all eight pages and representative filters, including analytical run, billing flow and carrier, reconciliation rule, and enrollment category. Independent verification of the hosted pages and filters remains pending. [Live Dashboard](https://benefits-intelligence.onrender.com)

The initial build succeeded but startup failed with status 127 because `bi/.venv/bin/gunicorn` was not available at that path. The following revised commands succeeded according to the owner's deployment report.

| Setting | Value |
|---|---|
| Runtime | Python 3 |
| Branch | `main` |
| Root directory | Repository root (blank) |
| Instance type | Free (selected during setup) |
| Python version | `PYTHON_VERSION=3.12.14` |
| Health check | `/` |

Build command:

```bash
UV_PROJECT_ENVIRONMENT=.venv uv --directory bi sync --locked --no-dev
```

Start command:

```bash
PYTHONPATH=src:. UV_PROJECT_ENVIRONMENT=.venv uv run --project bi --locked --no-dev gunicorn --workers 1 --bind "0.0.0.0:$PORT" bi.wsgi:application
```

Do not configure warehouse or cloud credentials. Only demo mode is intended for public hosting. The demo runs on a single web service.

### Free-tier cold starts

Render spins down free web services after 15 minutes without inbound traffic. The next request wakes the service and can take about a minute. Visitors may see a Render loading page while it starts. [Render free web service limits](https://render.com/docs/free#spinning-down-on-idle)
