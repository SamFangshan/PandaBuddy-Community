"""Try the UI with fictional records only, even if a real model is configured."""

from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn

from guide.catalog import encode
from server import App, create_app
from tests.examples import fictional


def main():
    with TemporaryDirectory(prefix="pandabuddy-learning-") as folder:
        home = Path(folder)
        (home / "library.json").write_bytes(encode(fictional()))
        print("Fictional guide at http://127.0.0.1:8777 · Try Amber Bay for two days.", flush=True)
        print("Stays in this browser until deleted. No configured model or remote tiles.", flush=True)
        uvicorn.run(
            create_app(App(home=home, env={})),
            host="127.0.0.1",
            port=8777,
            proxy_headers=False,
            access_log=False,
        )


if __name__ == "__main__":
    main()
