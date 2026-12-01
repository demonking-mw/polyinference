"""Launch the shipped workspace with an isolated copy of its example config.

Run with the project interpreter. Reuse the same directory and arguments
to inspect or restart a qualification. Never pass a production state root.
"""

import argparse
import json
import os
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("port", type=int)
    parser.add_argument("--provider", choices=("chatgpt", "exa"), default="chatgpt")
    parser.add_argument("--workers", type=int, choices=range(1, 9))
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    directory = args.directory.resolve()
    directory.mkdir(parents=True, exist_ok=True)
    config = json.loads((root / "examples/general-agents.v1.json").read_text())
    config.update(state_directory=str(directory / "state"),
                  repository=str(directory / "unused"),
                  web_search_provider=args.provider)
    if args.workers is not None:
        config["max_workers"] = args.workers
    config_path = directory / "launch.json"
    if config_path.exists():
        if json.loads(config_path.read_text()) != config:
            parser.error("existing qualification configuration differs")
    elif any(directory.iterdir()):
        parser.error("new qualification requires an empty directory")
    else:
        with config_path.open("x") as stream:
            json.dump(config, stream, indent=2)
    os.execv(sys.executable, [sys.executable, "-m", "polyinference.cli",
                              "workspace", str(config_path), "--sim-haiku",
                              "--port", str(args.port)])


if __name__ == "__main__":
    main()
