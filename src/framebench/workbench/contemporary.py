"""Read-only Phase 6F inference. No fitting or publisher source shards in this path."""

import json
import os
import subprocess
from functools import cached_property
from itertools import combinations
from pathlib import Path
from typing import Literal

import numpy as np

from framebench.baselines import Model, choose
from framebench.dataset import checksum, json_bytes
from framebench.modern.challengers import Inputs, transform
from framebench.modern.datapoint_baselines import load_votes
from framebench.modern.datapoint_export import allowed
from framebench.modern.interactions import predict
from framebench.modern.minilm import acquire_encoder
from framebench.modern.preferences import edges, forecast, utility
from framebench.workbench.service import BenchmarkCase, MissingArtifact

Policy = Literal["lexical", "semantic"]
ARCHIVE = "experiments/modern-v2/datapoint"
PRIVATE = "experiments/runs/modern-v2/datapoint-challengers/first/private_models.json"
DEV = "data/modern-v2/development/datapoint"
SUMMARY = "e6873414d0b96b709d82b3fc561847e7f6fb41bdf37ee0b537c3e73658483ed1"
SNAPSHOT = "16be82977e841f0bcaa39f0da58fad19bb1351210155cd03fa8f95e81d058fd5"
LIMITS = (
    "These experimental policies did not improve validation selection. Seedance 2.5 "
    "was selected on training data. Vote forecasts are relative preferences among these "
    "14 benchmark versions. No video was generated or visually evaluated."
)


def checked(path: Path, digest: str) -> Path:
    if not path.is_file() or checksum(path) != digest:
        raise MissingArtifact(f"Missing or changed local artifact {path.name}.")
    return path


def snapshot(root: Path) -> dict:
    path = checked(root / "experiments/workbench-v2/sources.json", SNAPSHOT)
    return json.loads(path.read_bytes())


def results(root: Path, study: str) -> dict:
    """Only aggregate development summaries leave this projection."""
    files = snapshot(root)["files"]
    summary = root / "experiments/workbench-v2/summaries.json"
    if summary.exists() and study in ("rapidata", "datapoint"):
        return json.loads(checked(summary, SUMMARY).read_bytes())[study]
    return project_results(root, study, files)


def project_results(root: Path, study: str, files: dict[str, str]) -> dict:
    """Rebuild the release aggregates from checked validation records only."""
    if study == "rapidata":
        name = "experiments/modern-v2/rapidata/lexical/results.json"
        data = json.loads(checked(root / name, files[name]).read_bytes())["votes"]
        changes = {"lexical": data["contrasts"]}
        names = ["fixed", "identity", "lexical"]
    elif study == "datapoint":
        name = f"{ARCHIVE}/challengers/validation.json"
        data = json.loads(checked(root / name, files[name]).read_bytes())
        changes = data["contrasts"]
        names = ["fixed", "head_to_head", "bradley_terry", "lexical", "semantic"]
    else:
        raise ValueError("Unknown research study.")

    def interval(entry: dict) -> dict:
        return {k: entry[k] for k in ("mean", "ci95")}

    return dict(
        study=study,
        partition="validation",
        population=data["population"],
        selection={n: data["selection"][n]["utility"] for n in names},
        changes={
            k: {n: interval(v) for n, v in group.items() if n in names}
            for k, group in changes.items()
        },
        log_loss={n: interval(data["probability"][n]["log_loss"]) for n in names if n != "fixed"},
        source_sha256=files[name],
    )


def ranking(model: Model) -> dict:
    return forecast(model) | {"q": predict(model)["q"]}


def prompt_forecast(record: dict, prompt: str, vector: list[float]) -> tuple[dict, dict]:
    """Same frozen transform, linear scores and full-opponent ranking as 6F."""
    kind = record["kind"]
    fit = record["models"][kind]
    x, info = transform(Inputs({"p": prompt}, {"p": vector}), kind, record["transform"])
    coef = np.array(fit["coef"])
    scores = coef[:, 0] + (x @ coef[:, 1:].T)[0]
    registry = fit["registry"]
    strengths = dict(zip(registry, scores.tolist(), strict=True))
    return ranking(Model("bradley_terry", "prompt", registry, strengths, {}, {})), info


def probability(decision: dict, method: str, a: str, b: str) -> float:
    if a == b or method not in decision["forecasts"]:
        raise ValueError("Expected a stored forecast and two distinct generators.")
    pair = sorted((a, b))
    try:
        i = decision["pairs"].index(pair)
    except ValueError as exc:
        raise ValueError("Unknown benchmark generator.") from exc
    q = decision["forecasts"][method]["q"][i]
    return q if a == pair[0] else 1 - q


class Datapoint:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.source = snapshot(root)
        if not (root / ARCHIVE / "split.json").is_file():
            raise MissingArtifact(
                "Contemporary inference requires separately provisioned research files. "
                "Open Study results for validation summaries or select Historical routing v1."
            )
        self.split = self.read("split.json")
        self.members = allowed(self.split, "validation")
        self.registry = self.split["primary"]
        self.names = {
            r["model_id"]: r["display_name"]
            for r in self.read("inventory.json")["registry"]
            if r["model_id"] in self.registry
        }
        self.freeze = self.read("challengers/freeze.json")
        self.exports = self.freeze["exports"]
        fit = self.read("baselines/fit.json")
        self.fixed = choose(fit["fixed_scores"])
        if (
            self.fixed != "seedance-2.5"
            or len(self.registry) != 14
            or self.registry != sorted(self.names)
            or self.freeze["split"] != self.split["split_sha256"]
            or len(self.members) != 45
        ):
            raise MissingArtifact("Unexpected Datapoint primary cohort or partition.")
        self.baselines = {}
        for key in ("head_to_head", "bradley_terry"):
            model = Model(**fit["parameters"][key])
            if model.registry != self.registry:
                raise MissingArtifact("Inconsistent generator registry.")
            self.baselines[key] = ranking(model)
        self.provenance = dict(
            research_commit=self.source["revision"],
            dataset=self.split["repo"],
            revision=self.split["revision"],
            split_sha256=self.freeze["split"],
            registry_version=self.source["files"][f"{ARCHIVE}/split.json"],
            baseline_sha256=self.source["files"][f"{ARCHIVE}/baselines/fit.json"],
            models_sha256=self.freeze["files"]["private_models.json"],
            encoder=self.read("challengers/encoder.json")["revision"],
            encoder_manifest_sha256=self.freeze["files"]["encoder.json"],
        )

    def read(self, name: str) -> dict:
        rel = f"{ARCHIVE}/{name}"
        return json.loads(checked(self.root / rel, self.source["files"][rel]).read_bytes())

    @cached_property
    def models(self) -> dict:
        path = checked(self.root / PRIVATE, self.provenance["models_sha256"])
        specs = json.loads(path.read_bytes())
        for k in ("lexical", "semantic"):
            if specs[k]["kind"] != k or specs[k]["models"][k]["registry"] != self.registry:
                raise MissingArtifact("Inconsistent interaction model.")
        return specs

    @cached_property
    def texts(self) -> dict[str, str]:
        path = checked(
            self.root / DEV / "validation_inputs.json", self.exports["validation"]["texts_sha256"]
        )
        records = json.loads(path.read_bytes())
        texts = {r["prompt_id"]: r["prompt"] for r in records}
        if len(texts) != len(records) or texts.keys() != self.members.keys():
            raise MissingArtifact("Expected only verified validation prompts.")
        return texts

    def cases(self) -> list[BenchmarkCase]:
        return [BenchmarkCase(p, self.texts[p], self.registry, True) for p in sorted(self.members)]

    def encoder(self) -> tuple[Path, Path, Path]:
        python = self.root / "research/semantic/.venv/bin/python"
        if not python.is_file():
            raise MissingArtifact("MiniLM unavailable. Install the optional semantic environment.")
        worker = "research/semantic/encode.py"
        for rel in (worker, "research/semantic/uv.lock", "configs/modern-v2/minilm.json"):
            checked(self.root / rel, self.source["files"][rel])
        pin = json.loads((self.root / "configs/modern-v2/minilm.json").read_bytes())
        base = self.root / "data/modern-v2/minilm"
        if not (base / pin["revision"]).is_dir():
            raise MissingArtifact("MiniLM unavailable. Verified local encoder files required.")
        try:
            receipt = acquire_encoder(base, pin)
        except (ValueError, OSError) as exc:
            raise MissingArtifact("MiniLM unavailable. Check the local encoder cache.") from exc
        if receipt["files"] != self.read("challengers/encoder.json")["files"]:
            raise MissingArtifact("MiniLM checkpoint differs from Phase 6F.")
        return python, self.root / worker, base / pin["revision"]

    def availability(self) -> dict:
        status = {}
        for key, probe in (
            ("models", lambda: self.models),
            ("semantic", self.encoder),
            ("replay", lambda: self.texts),
        ):
            try:
                probe()
                status[key] = dict(available=True)
            except MissingArtifact as exc:
                status[key] = dict(available=False, reason=str(exc))
        return status

    def embed(self, prompts: list[str]) -> dict:
        try:
            output = subprocess.check_output(
                [*self.encoder()],
                input=json_bytes(prompts),
                stderr=subprocess.PIPE,
                timeout=90,
                env=os.environ
                | {
                    "HF_HUB_OFFLINE": "1",
                    "TOKENIZERS_PARALLELISM": "false",
                    "OMP_NUM_THREADS": "1",
                },
            )
            data = json.loads(output)
            if data["unexpected_keys"] or np.shape(data["vectors"]) != (len(prompts), 384):
                raise ValueError("Encoder mismatch")
            return data
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            raise MissingArtifact("MiniLM unavailable. Check the locked CPU environment.") from exc

    def recommend(self, policy: Policy, case_id: str | None, prompt: str | None) -> dict:
        if policy not in ("lexical", "semantic") or (case_id is None) == (prompt is None):
            raise ValueError("Choose lexical or semantic and one validation case or new prompt.")
        if case_id is not None:
            if not isinstance(case_id, str) or case_id not in self.members:
                raise KeyError("Unknown Datapoint validation case.")
            prompt = self.texts[case_id]
        if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 16000:
            raise ValueError("Enter a nonblank prompt up to 16,000 characters.")
        lexical, info = prompt_forecast(self.models["lexical"], prompt, [])
        forecasts = self.baselines | {"lexical": lexical}
        tokens = None
        if policy == "semantic":
            encoded = self.embed([prompt])
            tokens = encoded["lengths"][0]
            forecasts["semantic"], _ = prompt_forecast(
                self.models["semantic"], prompt, encoded["vectors"][0]
            )
        chosen = forecasts[policy]
        return dict(
            study="datapoint",
            policy=policy,
            experimental=True,
            mode="benchmark" if case_id is not None else "new",
            case_id=case_id,
            prompt=prompt,
            generators=self.registry,
            display_names=self.names,
            fixed=self.fixed,
            selected=chosen["selected"],
            ranking=chosen["ranking"],
            pairs=[list(p) for p in combinations(self.registry, 2)],
            forecasts=forecasts,
            retained_features=info["by_prompt"]["p"]["features"],
            tokens=tokens,
            provenance=self.provenance,
            limitations=LIMITS,
        )

    def outcome(self, d: dict) -> dict:
        p = d["case_id"]
        if (
            p not in self.members
            or d["provenance"] != self.provenance
            or d["prompt"] != self.texts[p]
        ):
            raise MissingArtifact("Saved decision differs from the frozen study.")
        try:
            rows = load_votes(self.root / DEV, self.split, self.exports, "validation")
        except (OSError, ValueError) as exc:
            raise MissingArtifact("Recorded validation votes unavailable or changed.") from exc
        graph = edges([r for r in rows if r.prompt == p], self.registry)[p]
        values = utility(graph, self.registry)
        a, b = values[d["selected"]], values[d["fixed"]]
        return dict(
            partition="validation",
            case_id=p,
            source_sha256=self.exports["validation"]["votes_sha256"],
            fixed_credit=float(b),
            experimental_credit=float(a),
            difference=float(a - b),
            scoring="Mean recorded vote share against 13 opponents, ten choices per pair.",
        )
