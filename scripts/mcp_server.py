"""Serve the FrameBench workbench over local MCP stdio."""

import argparse
from pathlib import Path

from framebench.workbench.mcp_adapter import server
from framebench.workbench.service import RUN_DB, Archives, Workbench

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=ROOT / RUN_DB)
    parser.add_argument("--review-port", type=int, default=8765, help="Port in local review links")
    args = parser.parse_args()
    if not 1 <= args.review_port <= 65535:
        parser.error("review port must be in 1..65535")
    server(Workbench(Archives(ROOT), args.db), args.review_port).run(transport="stdio")


if __name__ == "__main__":
    main()
