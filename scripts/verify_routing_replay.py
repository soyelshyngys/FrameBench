"""Check two completed Phase 3B runs against each other and the frozen ledger."""

import argparse
import gzip
import json
import tomllib
from collections import defaultdict
from pathlib import Path
from statistics import mean

from framebench.dataset import checksum, json_bytes, save
from framebench.development import read_edges
from framebench.routing_study import FOLDS

ROOT = Path(__file__).resolve().parents[1]


def read_rows(path: Path) -> list[dict]:
    with gzip.open(path, "rt") as stream:
        return [json.loads(line) for line in stream]


def group_accuracy(rows: list[dict], name: str) -> float:
    by_prompt = defaultdict(list)
    for r in rows:
        p = r["p_a"][name]
        correct = 0.5 if p == 0.5 else float((p > 0.5) == (r["overall"] == "A"))
        by_prompt[r["group"], r["prompt"]].append(correct)
    by_group = defaultdict(list)
    for (group, _prompt), credits in by_prompt.items():
        by_group[group].append(mean(credits))
    return mean(mean(v) for v in by_group.values())


def check(first: Path, second: Path) -> dict:
    names = [
        "cv.json",
        "fit.json.gz",
        "oof_predictions.jsonl.gz",
        "results.json",
        "validation_predictions.jsonl.gz",
        "validation_selections.json",
    ]
    for f in sorted((first / "figures").glob("*.pdf")):
        names.append(str(f.relative_to(first)))
    digests = {n: checksum(first / n) for n in names}
    if any(checksum(second / n) != h for n, h in digests.items()):
        raise ValueError("substantive replay digest mismatch")
    base = tomllib.loads((ROOT / "configs/baselines.toml").read_text())
    folds = json.loads((ROOT / FOLDS).read_bytes())["groups"]
    sizes = {}
    for part, name in (("train", "oof_predictions"), ("validation", "validation_predictions")):
        rows = read_rows(first / f"{name}.jsonl.gz")
        edges = {e.comparison: e for e in read_edges(ROOT, base, part) if e.label in ("A", "B")}
        if len(rows) != len(edges) or {r["comparison"] for r in rows} != edges.keys():
            raise ValueError("prediction coverage mismatch")
        for r in rows:
            e = edges[r["comparison"]]
            if [r[k] for k in ("partition", "prompt", "group", "a", "b", "overall")] != [
                e.partition,
                e.prompt,
                e.group,
                e.a,
                e.b,
                e.label,
            ]:
                raise ValueError("misaligned population")
            if part == "train" and r["fold"] != folds[e.group]:
                raise ValueError("OOF record outside registered holdout fold")
        sizes[part] = len(rows)
        if part == "train":
            candidates = json.loads((first / "cv.json").read_bytes())["candidates"]
            metrics = {f"{r['family']}:{r['penalty']:g}": r["accuracy"] for r in candidates}
        else:
            results = json.loads((first / "results.json").read_bytes())
            metrics = {
                m: d["accuracy"]["estimate"] for m, d in results["pairs"]["views"]["group"].items()
            }
        for key, target in metrics.items():
            if abs(group_accuracy(rows, key) - target) > 1e-12:
                raise ValueError(f"independent {part} accuracy calculation differs for {key}")
    selection = json.loads((first / "validation_selections.json").read_bytes())
    old = json.loads((ROOT / "reports/evidence/phase3a/results.json").read_bytes())["slates"]
    u = mean(
        record["utility"][selection["prompts"][pid]["lexical"]["ranking"][0]]
        for pid, record in old["observations"].items()
    )
    if abs(u - results["slates"]["utilities"]["lexical"]["estimate"]) > 1e-12:
        raise ValueError("independent slate utility calculation differs")
    receipts = [
        json.loads((directory / "run_receipt.json").read_bytes()) for directory in (first, second)
    ]
    return {
        "artifact_sha256": digests,
        "prediction_counts": sizes,
        "test_prediction_rows": 0,
        "independent_metric_atol": 1e-12,
        "runs": receipts,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", type=Path)
    parser.add_argument("second", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    save(args.output, json_bytes(check(args.first, args.second)))
    print(json.dumps({"event": "verified_routing_replay", "output": str(args.output)}))


if __name__ == "__main__":
    main()
