"""Check input-text overlap with the small VidRouteBench prompt table, offline."""

import argparse
import csv
import json
import tomllib
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

from framebench.dataset import checksum, normalize
from framebench.prompts import tokens
from framebench.rewardbench import verified_csv

ROOT = Path(__file__).resolve().parents[1]
PROMPT_SHA256 = "b14daff832227b3dfe573f36019dd2966877e34deb88aa298d3a9c4cbeb78ed8"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prompts_csv", type=Path)
    args = parser.parse_args()
    config = tomllib.loads((ROOT / "configs/research.toml").read_text())
    source = config["dataset"]
    if checksum(args.prompts_csv) != PROMPT_SHA256:
        parser.exit(1, "VidRouteBench prompt checksum mismatch\n")
    with verified_csv(ROOT / "data/raw" / source["filename"], source["sha256"]) as f:
        reward = {normalize(r["prompt"]) for r in csv.DictReader(f)}
    with args.prompts_csv.open(newline="", encoding="utf-8") as f:
        prompts = list(csv.DictReader(f))
    texts = {normalize(r["text"]) for r in prompts}
    other = [(t, tokens(t), set(tokens(t))) for t in sorted(texts)]
    hits = set()
    rule = config["grouping"]
    for p in sorted(reward):
        words = tokens(p)
        bag = set(words)
        for q, seq, terms in other:
            score = len(bag & terms) / max(1, len(bag | terms))
            if score >= rule["jaccard"] or (
                score >= rule["candidate_floor"]
                and SequenceMatcher(None, words, seq, autojunk=False).ratio() >= rule["sequence"]
            ):
                hits.add(q)
    print(
        json.dumps(
            {
                "revision": "3af5508e2f71890d357b750bfa5fff8253aff223",
                "prompt_sha256": PROMPT_SHA256,
                "rows": len(prompts),
                "normalized_texts": len(texts),
                "upstream_groups": len({r["group"] for r in prompts}),
                "normalized_overlap": len(reward & texts),
                "lexical_candidates": len(hits),
                "partition_counts": Counter(r["split"] for r in prompts),
                "sources": Counter(r["source"] for r in prompts),
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
