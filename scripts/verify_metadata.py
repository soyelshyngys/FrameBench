"""Verify a local CSV against the pinned FrameBench research config."""

import argparse
import json
import tomllib
from dataclasses import asdict
from pathlib import Path

from framebench.rewardbench import verify_snapshot


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, help="local videogen-rewardbench.csv")
    args = parser.parse_args()
    config = Path(__file__).resolve().parents[1] / "configs" / "research.toml"
    try:
        with config.open("rb") as source:
            dataset = tomllib.load(source)["dataset"]
        summary = verify_snapshot(args.csv, dataset["sha256"])
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"{exc}\n")
    print(json.dumps({"event": "metadata_verified", **asdict(summary)}, sort_keys=True))


if __name__ == "__main__":
    main()
