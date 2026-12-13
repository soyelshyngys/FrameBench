"""Launch the local UI or use the same workbench operations from the terminal."""

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from framebench.workbench.http import LocalServer
from framebench.workbench.service import RUN_DB, Archives, MissingArtifact, Workbench

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=ROOT / RUN_DB)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("serve").add_argument("--port", type=int, default=8765)
    cases = commands.add_parser("cases")
    cases.add_argument("--all", action="store_true")
    cases.add_argument("--study", choices=["historical", "datapoint"], default="historical")
    predict = commands.add_parser("predict")
    predict.add_argument("--study", choices=["historical", "datapoint"], default="historical")
    predict.add_argument("--policy", choices=["lexical", "semantic"])
    argspec = predict.add_mutually_exclusive_group(required=True)
    argspec.add_argument("--case-id")
    argspec.add_argument("--prompt")
    for name in ("reveal", "get"):
        commands.add_parser(name).add_argument("run_id")
    commands.add_parser("history")
    commands.add_parser("study")
    args = parser.parse_args()
    try:
        app = Workbench(Archives(ROOT), args.db)
        if args.command == "serve":
            with LocalServer(app, args.port) as server:
                print(f"FrameBench workbench · http://127.0.0.1:{server.server_port}", flush=True)
                server.serve_forever()
            return
        if args.command == "predict":
            result = app.decide(
                case_id=args.case_id, prompt=args.prompt, study=args.study, policy=args.policy
            )
        elif args.command == "cases":
            result = [asdict(c) for c in app.cases(complete_only=not args.all, study=args.study)]
        elif args.command == "study":
            result = app.archives.study
        elif args.command == "history":
            result = app.history()
        else:
            result = app.reveal(args.run_id) if args.command == "reveal" else app.get(args.run_id)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, KeyError, MissingArtifact, OSError) as exc:
        sys.exit(str(exc))


if __name__ == "__main__":
    main()
