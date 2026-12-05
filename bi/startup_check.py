"""Measure local process launch through the first successful dashboard HTTP response."""

import argparse
import os
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import urlopen


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("full", "demo"))
    parser.add_argument("--port", type=int, default=8052)
    args = parser.parse_args()
    environment = os.environ.copy()
    if args.mode == "demo":
        for key in ("BENEFITS_BI_DSN", "BENEFITS_WAREHOUSE_DSN", "BENEFITS_LEDGER_DSN"):
            environment.pop(key, None)
    start = time.monotonic()
    with subprocess.Popen(
        [
            sys.executable,
            "-m",
            "benefits_intelligence.bi.cli",
            "serve",
            "--mode",
            args.mode,
            "--port",
            str(args.port),
        ],
        env=environment,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    ) as process:
        try:
            while time.monotonic() - start < 10:
                try:
                    with urlopen(f"http://127.0.0.1:{args.port}/", timeout=2) as result:
                        if result.status == 200 and b"<h1>Executive Overview</h1>" in result.read():
                            print(
                                f"{args.mode} startup through first HTTP response: "
                                f"{(time.monotonic() - start) * 1000:.1f} ms"
                            )
                            return
                except (URLError, TimeoutError):
                    pass
                if process.poll() is not None:
                    break
                time.sleep(0.05)
            raise SystemExit("The dashboard did not become ready")
        finally:
            if process.poll() is None:
                process.terminate()


if __name__ == "__main__":
    main()
