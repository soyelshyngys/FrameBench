"""Shared application operations. Decisions and their subsequent reveals are separate records."""

import hashlib
import json
import sqlite3
import tomllib
from contextlib import closing
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from functools import cached_property
from pathlib import Path
from typing import TYPE_CHECKING, Literal, NotRequired, TypedDict
from uuid import uuid4

from framebench.dataset import checksum
from framebench.lexical import Router
from framebench.readout.frozen import GRID, INPUTS, A, B, file_json

if TYPE_CHECKING:
    from framebench.workbench.contemporary import Datapoint, Policy

Mode = Literal["benchmark", "new"]
RESULTS = Path("reports/evidence/phase3c/results.json")
CATALOG = Path("experiments/workbench-v1")
RUN_DB = Path("experiments/runs/workbench/runs.sqlite3")


class MissingArtifact(RuntimeError):
    pass


@dataclass(frozen=True)
class BenchmarkCase:
    case_id: str
    prompt: str
    generators: list[str]
    complete: bool


@dataclass(frozen=True)
class Decision:
    mode: Mode
    case_id: str | None
    prompt: str
    generators: list[str]
    supported_generators: list[str]
    fixed: str | None
    fixed_generator: str
    lexical: str
    ranking: list[str]
    scores: dict[str, float]
    retained_features: int
    decisive_probability_lexical_over_fixed: float | None
    provenance: dict


class SavedRun(TypedDict):
    run_id: str
    created_at: str
    decision: dict
    reveal_status: Literal["sealed", "revealed", "no_recorded_outcome"]
    revealed_at: NotRequired[str]
    outcome: NotRequired[dict]


class HistoryItem(TypedDict):
    study: str
    run_id: str
    created_at: str
    mode: Mode
    prompt: str
    revealed: bool


class Archives:
    def __init__(self, root: Path) -> None:
        self.root = root
        if not (root / CATALOG / "manifest.json").is_file():
            raise MissingArtifact("Workbench catalog missing. Use a complete FrameBench checkout.")
        self.manifest = file_json(root / CATALOG / "manifest.json")
        if (
            not (root / CATALOG / "cases.json").is_file()
            or checksum(root / CATALOG / "cases.json") != self.manifest["catalog_sha256"]
        ):
            raise MissingArtifact(
                "Workbench case catalog is missing or differs from its fingerprint."
            )
        self.catalog = file_json(root / CATALOG / "cases.json")
        self.inputs = file_json(self.path(INPUTS))
        self.router = Router.restore(
            file_json(self.path(B / "fit.json.gz"))["models"]["lexical"]["model"]
        )
        self.fixed = file_json(self.path(A / "fit.json"))["fixed"]["selections"][
            "training_utility"
        ]
        if self.router.generators != self.inputs["registry"] or self.fixed != self.inputs["fixed"]:
            raise MissingArtifact("Frozen generator mapping or fixed policy differs.")
        self.provenance = {
            "dataset": self.inputs["dataset"],
            "split_sha256": self.inputs["split_sha256"],
            "catalog_sha256": self.manifest["catalog_sha256"],
            "research_commit": self.manifest["research_commit"],
            "policies": {
                "training_selected_fixed": self.manifest["files_sha256"][str(A / "fit.json")],
                "experimental_lexical": self.inputs["model_sha256"]["lexical"],
            },
            "lexical_fit_sha256": self.manifest["files_sha256"][str(B / "fit.json.gz")],
            "vocabulary_sha256": self.inputs["vocabulary_sha256"],
            "idf_sha256": self.inputs["idf_sha256"],
        }
        self.clip_ids = {
            cid for case in self.catalog["validation"].values() for cid in case["clips"].values()
        }

    def path(self, relative: Path) -> Path:
        p = self.root / relative
        if not p.is_file() or checksum(p) != self.manifest["files_sha256"][str(relative)]:
            raise MissingArtifact(f"Missing or changed frozen artifact: {relative}")
        return p

    @cached_property
    def credits(self) -> dict:
        return file_json(self.path(A / "results.json"))["slates"]["observations"]

    @cached_property
    def study(self) -> dict:
        r = file_json(self.path(RESULTS))
        cfg = tomllib.loads(self.path(Path("configs/phase3c.toml")).read_text())
        return {
            "scope": "Completed routing v1 evaluation",
            "partition": r["partition"],
            "primary_target": cfg["primary_target"],
            "pairs": r["pairs"],
            "slates": r["slates"],
            "test_cases": [
                {"case_id": p, "prompt": s} for p, s in sorted(self.catalog["test_text"].items())
            ],
            "results_sha256": self.manifest["files_sha256"][str(RESULTS)],
        }

    @cached_property
    def test_grid(self) -> dict:
        return file_json(self.path(GRID))

    @cached_property
    def video_receipt(self) -> dict:
        path = self.root / "experiments/video-pack-v1/originals.json"
        return file_json(path) if path.is_file() else {}

    @cached_property
    def verified_files(self) -> dict[str, tuple]:
        return {}

    def clip(self, cid: str) -> Path | None:
        if cid not in self.clip_ids:
            raise KeyError("Unknown benchmark clip.")
        path = self.root / "data/cache/clips" / (cid + ".mp4")
        if path.is_symlink() or not path.is_file():
            return None
        record = self.video_receipt.get("clips", {}).get(cid)
        if record:
            metadata = path.stat()
            stamp = (metadata.st_ino, metadata.st_size, metadata.st_mtime_ns, metadata.st_ctime_ns)
            if self.verified_files.get(cid) != stamp:
                if metadata.st_size != record["size"] or checksum(path) != record["sha256"]:
                    raise MissingArtifact(f"Cached original failed integrity verification: {cid}")
                self.verified_files[cid] = stamp
        return path


class Workbench:
    def __init__(self, archives: Archives, db: Path) -> None:
        self.archives = archives
        self.db = db
        db.parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as con:
            con.executescript("""
                CREATE TABLE IF NOT EXISTS decisions(
                    id TEXT PRIMARY KEY, created TEXT NOT NULL, body TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS reveals(
                    id TEXT PRIMARY KEY REFERENCES decisions(id),
                    revealed TEXT NOT NULL, body TEXT NOT NULL);
            """)

    def connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(self.db, timeout=10)
        con.execute("PRAGMA foreign_keys = ON")
        return con

    @cached_property
    def datapoint(self) -> "Datapoint":
        from framebench.workbench.contemporary import Datapoint

        return Datapoint(self.archives.root)

    def cases(
        self, *, complete_only: bool = True, study: str = "historical"
    ) -> list[BenchmarkCase]:
        if study == "datapoint":
            return self.datapoint.cases()
        if study != "historical":
            raise ValueError("Unsupported replay study.")
        return [
            BenchmarkCase(p, r["prompt"], sorted(r["clips"]), r["complete"])
            for p, r in sorted(self.archives.catalog["validation"].items())
            if r["complete"] or not complete_only
        ]

    def recommend(self, *, case_id: str | None = None, prompt: str | None = None) -> Decision:
        if (case_id is None) == (prompt is None):
            raise ValueError("Choose one validation case or enter a new prompt.")
        a = self.archives
        model = a.router
        mode: Mode = "benchmark" if case_id is not None else "new"
        if case_id is not None:
            case = a.catalog["validation"].get(case_id)
            if case is None:
                raise KeyError("Unknown validation case.")
            prompt = case["prompt"]
            candidates = sorted(case["clips"])
        else:
            candidates = list(model.generators)
        if not isinstance(prompt, str):
            raise ValueError("Expected prompt text.")
        if not candidates or set(candidates) - set(model.generators):
            raise ValueError("The case includes an unsupported historical generator.")
        docs = {"query": prompt}
        vector = model.scores(docs)[0]
        scores = {g: float(vector[i]) for i, g in enumerate(model.generators) if g in candidates}
        ranking = sorted(candidates, key=lambda g: (-scores[g], g))
        selected = ranking[0]
        fixed = a.fixed if a.fixed in candidates else None
        prob = (
            model.probability(prompt, selected, fixed)
            if fixed is not None and selected != fixed
            else None
        )
        retained = model.vocabulary.transform(docs)[0].nnz
        return Decision(
            mode,
            case_id,
            prompt,
            candidates,
            list(model.generators),
            fixed,
            a.fixed,
            selected,
            ranking,
            scores,
            retained,
            prob,
            a.provenance,
        )

    def decide(
        self,
        *,
        case_id: str | None = None,
        prompt: str | None = None,
        study: str = "historical",
        policy: "Policy | None" = None,
    ) -> SavedRun:
        if study == "datapoint" and policy is not None:
            body = self.datapoint.recommend(policy, case_id, prompt)
        elif study == "historical" and policy in (None, "lexical"):
            body = asdict(self.recommend(case_id=case_id, prompt=prompt))
            body.update(
                study="historical",
                policy="lexical",
                registry_version=hashlib.sha256(
                    json.dumps(body["supported_generators"]).encode()
                ).hexdigest(),
            )
        else:
            raise ValueError("Unsupported study or missing policy.")
        rid = uuid4().hex
        created = datetime.now(UTC).isoformat()
        with closing(self.connect()) as con, con:
            con.execute(
                "INSERT INTO decisions VALUES(?,?,?)",
                (
                    rid,
                    created,
                    json.dumps(body, allow_nan=False),
                ),
            )
        return {
            "run_id": rid,
            "created_at": created,
            "decision": body,
            "reveal_status": "sealed" if body["mode"] == "benchmark" else "no_recorded_outcome",
        }

    def get(self, rid: str) -> SavedRun:
        with closing(self.connect()) as con:
            row = con.execute(
                """SELECT d.created,d.body,r.revealed,r.body FROM decisions d
                         LEFT JOIN reveals r ON d.id=r.id WHERE d.id=?""",
                (rid,),
            ).fetchone()
        if row is None:
            raise KeyError("Saved run not found.")
        d = json.loads(row[1])
        status = (
            "revealed" if row[2] else ("no_recorded_outcome" if d["mode"] == "new" else "sealed")
        )
        run: SavedRun = {
            "run_id": rid,
            "created_at": row[0],
            "decision": d,
            "reveal_status": status,
        }
        if row[2]:
            run.update(revealed_at=row[2], outcome=json.loads(row[3]))
        return run

    def _playable(self, cid: str) -> tuple[bool, str | None]:
        try:
            return self.archives.clip(cid) is not None, None
        except MissingArtifact:
            return False, "Local original failed integrity verification."

    def available_cases(self) -> list[str]:
        """Filter by the availability of every chosen clip, without reading judgments."""
        available = []
        for case in self.cases(complete_only=False):
            clips = self.archives.catalog["validation"][case.case_id]["clips"]
            if not any(self._playable(cid)[0] for cid in clips.values()):
                continue
            d = self.recommend(case_id=case.case_id)
            if d.fixed and all(self._playable(clips[g])[0] for g in {d.fixed, d.lexical}):
                available.append(case.case_id)
        return available

    def media(self, rid: str) -> list[dict]:
        d = self.get(rid)["decision"]
        if d["mode"] != "benchmark" or d.get("study") == "datapoint":
            return []
        a = self.archives
        case = a.catalog["validation"][d["case_id"]]
        assets = []
        for g in dict.fromkeys((d["fixed"], d["lexical"])):
            if g is None:
                continue
            cid = case["clips"][g]
            cached, issue = self._playable(cid)
            asset = {
                "clip_id": cid,
                "generator": g,
                "case_id": d["case_id"],
                "policies": [k for k in ("fixed", "lexical") if d[k] == g],
                "cached": cached,
                "issue": issue,
                "url": f"/media/{cid}?run={rid}" if cached else None,
            }
            receipt = a.video_receipt
            record = receipt.get("clips", {}).get(cid)
            if record and cached:
                asset["provenance"] = {
                    **record,
                    "dataset": receipt["dataset"],
                    "license": receipt["license"],
                    "archive_url": receipt["archive_url"],
                    "publisher_lfs_sha256": receipt["publisher_lfs_sha256"],
                    "fingerprint_scope": receipt["fingerprint_scope"],
                }
            assets.append(asset)
        return assets

    def history(self) -> list[HistoryItem]:
        with closing(self.connect()) as con:
            rows = con.execute("""SELECT d.id,d.created,json_extract(d.body,'$.mode'),
                json_extract(d.body,'$.prompt'),r.id IS NOT NULL,
                coalesce(json_extract(d.body,'$.study'),'historical') FROM decisions d
                LEFT JOIN reveals r ON r.id=d.id ORDER BY d.created DESC,d.id DESC""").fetchall()
        return [
            {
                "run_id": i,
                "created_at": t,
                "mode": m,
                "prompt": p,
                "revealed": bool(v),
                "study": study,
            }
            for i, t, m, p, v, study in rows
        ]

    def reveal(self, rid: str) -> SavedRun:
        run = self.get(rid)
        if run["reveal_status"] != "sealed":
            return run
        a = self.archives
        d = run["decision"]
        if d.get("study") == "datapoint":
            outcome = self.datapoint.outcome(d)
        else:
            outcome = self._historical_outcome(d, a)
        with closing(self.connect()) as con, con:
            con.execute(
                "INSERT INTO reveals VALUES(?,?,?) ON CONFLICT(id) DO NOTHING",
                (rid, datetime.now(UTC).isoformat(), json.dumps(outcome, allow_nan=False)),
            )
        return self.get(rid)

    def _historical_outcome(self, d: dict, a: Archives) -> dict:
        if d["provenance"] != a.provenance:
            raise MissingArtifact("Saved decision and active frozen policies differ.")
        case = a.catalog["validation"][d["case_id"]]
        obs = a.credits.get(d["case_id"])
        if case["complete"] != (obs is not None):
            raise MissingArtifact("Complete-slate membership differs from the research archive.")
        clips = {g: case["clips"][g] for g in {d["fixed"], d["lexical"]} if g is not None}
        outcome = {
            "state": "complete" if obs else "incomplete_slate",
            "clips": clips,
            "source": str(A / "results.json"),
            "source_sha256": a.manifest["files_sha256"][str(A / "results.json")],
            "partition": "validation",
            "case_id": d["case_id"],
            "group": case["group"],
            "scoring": "Mean credit against 11 opponents. Win = 1, tie = 0.5, loss = 0.",
        }
        if obs:
            if obs["group"] != case["group"]:
                raise MissingArtifact("Recorded group differs from the case catalog.")
            credit = obs["utility"]
            outcome.update(
                lexical_credit=credit[d["lexical"]],
                fixed_credit=credit[d["fixed"]] if d["fixed"] else None,
                difference=credit[d["lexical"]] - credit[d["fixed"]] if d["fixed"] else None,
            )
        return outcome

    def study_prediction(self, pid: str) -> dict:
        grid = self.archives.test_grid
        if pid not in grid["prompts"]:
            raise KeyError("Unknown completed-study case.")
        return {
            "case_id": pid,
            "prompt": self.archives.catalog["test_text"][pid],
            "registry": grid["registry"],
            "pairs": grid["pairs"],
            "prediction": grid["prompts"][pid],
            "prediction_sha256": self.archives.manifest["files_sha256"][str(GRID)],
        }
