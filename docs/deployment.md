# Demo deployment preparation

The candidate WSGI entry in [bi/wsgi.py](../bi/wsgi.py) loads the checked-in synthetic demo. It always selects demo mode, including when a database variable happens to be set. Use the locked BI environment and Python 3.12. The root route is a readiness check because it verifies an actual publication before rendering. It has no remote database dependency.

## Local production-style smoke test

```bash
uv --directory bi sync --locked --no-dev
PYTHONPATH=src:. bi/.venv/bin/gunicorn --bind 127.0.0.1:8052 --workers 1 bi.wsgi:application
curl --fail http://127.0.0.1:8052/
```

Full mode remains a separate local workflow. Keep BENEFITS_BI_DSN, BENEFITS_WAREHOUSE_DSN, ledger credentials and cloud variables out of any demo host. Use PORT only to choose the network listener in the host's start command. The tracked demo data is 240,252 bytes. One web worker is a reasonable starting point for a low-traffic demonstration. Host memory and capacity have not been benchmarked.

## Candidate hosting options

The verified zero-cost option is a local checkout and browser walkthrough. Render documents a free web service option that supports Python and Gunicorn, with inactivity spin-down and limits. This is a possible future demo host. Verify availability, quota, repository access, public access and costs before choosing it. [Render free service constraints](https://render.com/docs/free) · [Render deploy commands](https://render.com/docs/deploys)

With separate owner authorization, a Render-style repository setup would select the project root and Python 3.12. The build command is `uv --directory bi sync --locked --no-dev`. Start with `PYTHONPATH=src:. bi/.venv/bin/gunicorn --workers 1 --bind "0.0.0.0:$PORT" bi.wsgi:application` and use the root URL for readiness. Set no warehouse or cloud secrets. The owner would connect the repository and approve the service plan. Use a bounded test before sharing and stop if the provider requires paid resources. Existing local validation does not validate a specific provider, future pricing or retention policy.
