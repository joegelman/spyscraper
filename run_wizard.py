"""Launch the local positioning-analysis wizard."""
from __future__ import annotations

import argparse
import threading
import webbrowser

from ci.web_wizard import create_app


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the local positioning wizard.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    url = f"http://{args.host}:{args.port}"
    if not args.no_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    print(f"Positioning wizard: {url}")
    create_app().run(host=args.host, port=args.port, debug=False, threaded=True)


if __name__ == "__main__":
    main()
