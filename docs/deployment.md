# Demo deployment preparation

The candidate WSGI entry in [bi/wsgi.py](../bi/wsgi.py) loads the checked-in synthetic demo. It always selects demo mode, including when a database variable happens to be set. Use the locked BI environment and Python 3.12. The root route is a readiness check because it verifies an actual publication before rendering. It has no remote database dependency.

## Local production-style smoke test

```bash
uv --directory bi sync --locked --no-dev
PYTHONPATH=src:. bi/.venv/bin/gunicorn --bind 127.0.0.1:8052 --workers 1 bi.wsgi:application
curl --fail http://127.0.0.1:8052/
```

Full mode remains a separate local workflow. Keep BENEFITS_BI_DSN, BENEFITS_WAREHOUSE_DSN, ledger credentials and cloud variables out of any demo host. Use PORT only to choose the network listener in the host's start command. The tracked demo data is 240,252 bytes. One web worker is a reasonable starting point for a low-traffic demonstration. Host memory and capacity have not been benchmarked.

## Live Render deployment

The owner successfully deployed the synthetic demo on December 6, 2026: [Live dashboard](https://benefits-intelligence.onrender.com). The Reconciliation Center was observed rendering in the owner's browser. Independent hosted checks of every page remain pending; the earlier local browser validation is recorded in the final validation report.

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

Do not configure warehouse or cloud credentials. Only demo mode is intended for public hosting. Free-tier services can spin down after inactivity and take time to restart; usage limits and pricing are subject to provider terms. See [Render free service constraints](https://render.com/docs/free) and [deployment documentation](https://render.com/docs/deploys). No additional infrastructure is required by the demo.
