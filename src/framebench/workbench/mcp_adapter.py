"""Local MCP projections over the shared workbench. The SDK is an optional adapter dependency."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Annotated, Literal, NotRequired, TypedDict

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.mcpserver.tools import Tool
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field, create_model

from framebench.workbench.contemporary import Policy as ResearchPolicy
from framebench.workbench.contemporary import probability
from framebench.workbench.service import MissingArtifact, Mode, SavedRun, Workbench

RunID = Annotated[str, Field(pattern=r"^[0-9a-f]{32}$")]
CaseID = Annotated[str, Field(pattern=r"^prompt_[0-9a-f]{24}$")]


class BenchmarkInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    case_id: CaseID


class NewPromptInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    prompt: Annotated[str, Field(max_length=16000)]


class DatapointPrompt(NewPromptInput):
    study: Literal["datapoint"]
    policy: ResearchPolicy


class DatapointCase(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    study: Literal["datapoint"]
    policy: ResearchPolicy
    case_id: Annotated[str, Field(min_length=1, max_length=80)]


class Case(TypedDict):
    case_id: str
    prompt: str
    generators: list[str]
    complete_slate: bool
    selected_clips_cached: bool


class CasePage(TypedDict):
    partition: Literal["validation"]
    total_matches: int
    next_offset: int | None
    cases: list[Case]


class DecisivePrediction(TypedDict):
    generator_a: str
    generator_b: str
    p_a_preferred_given_decisive: float


class Policy(TypedDict):
    status: Literal["reference", "experimental"]
    selected_generator: str | None
    decision_rule: str


class DecisionResult(TypedDict):
    study: str
    recommendation_policy: str
    experimental: NotRequired[Policy]
    ranking: NotRequired[list[str]]
    mean_predicted_vote_shares: NotRequired[dict[str, float]]
    probability_against_fixed: NotRequired[dict[str, dict[str, float]]]
    limitations: NotRequired[str]
    truncated: NotRequired[bool]
    run_id: str
    created_at: str
    persisted: bool
    mode: Mode
    partition: Literal["validation"] | None
    case_id: str | None
    prompt: str
    candidate_generators: list[str]
    fixed: Policy
    lexical: Policy
    lexical_ranking: list[str]
    lexical_ranking_scores: dict[str, float]
    retained_lexical_features: int
    decisive_prediction: DecisivePrediction | None
    provenance: dict
    reveal_status: Literal["sealed", "revealed", "no_recorded_outcome"]


class ClipReference(TypedDict):
    clip_id: str
    generator: str
    selected_by: list[str]
    local_availability: Literal["verified", "missing", "unverified", "integrity_failure"]
    mime_type: str
    byte_size: int | None
    sha256: str | None
    archive_member: str | None
    local_review_url: str | None


class Outcome(TypedDict):
    source: Literal["historical_human_annotations"]
    state: str
    scores_against_complete_slate: bool
    opponents_per_generator: int | None
    usable_edges_on_complete_slate: int | None
    win_tie_loss_credit: dict[str, float]
    fixed_generator: str | None
    lexical_generator: str
    fixed_mean_preference_credit: float | None
    lexical_mean_preference_credit: float | None
    lexical_minus_fixed: float | None
    result_artifact: str
    result_sha256: str


class RunResult(DecisionResult):
    recorded_vote_shares: NotRequired[dict]
    selected_clips: list[ClipReference]
    revealed_at: NotRequired[str]
    outcome: NotRequired[Outcome]


def decision_result(run: SavedRun) -> DecisionResult:
    d = run["decision"]
    if d.get("study") == "datapoint":
        lexical = d["forecasts"]["lexical"]
        chosen = d["forecasts"][d["policy"]]
        return dict(
            study="datapoint",
            recommendation_policy=d["policy"],
            run_id=run["run_id"],
            created_at=run["created_at"],
            persisted=True,
            reveal_status=run["reveal_status"],
            mode=d["mode"],
            partition="validation" if d["mode"] == "benchmark" else None,
            case_id=d["case_id"],
            prompt=d["prompt"],
            candidate_generators=d["generators"],
            fixed=dict(
                status="reference",
                selected_generator=d["fixed"],
                decision_rule="Highest training group-macro utility.",
            ),
            lexical=dict(
                status="experimental",
                selected_generator=lexical["selected"],
                decision_rule="Highest mean forecast vote share with TF-IDF.",
            ),
            experimental=dict(
                status="experimental",
                selected_generator=d["selected"],
                decision_rule="Highest mean predicted vote share across 13 opponents.",
            ),
            lexical_ranking=lexical["ranking"],
            lexical_ranking_scores=lexical["means"],
            retained_lexical_features=d["retained_features"],
            decisive_prediction=None,
            ranking=chosen["ranking"],
            mean_predicted_vote_shares=chosen["means"],
            probability_against_fixed={
                k: {
                    m: probability(d, k, m, d["fixed"]) for m in d["generators"] if m != d["fixed"]
                }
                for k in d["forecasts"]
            },
            limitations=d["limitations"],
            truncated=(d["tokens"] or 0) > 256,
            provenance=d["provenance"],
        )
    decisive = d["decisive_probability_lexical_over_fixed"]
    return {
        "study": "historical",
        "recommendation_policy": "lexical",
        "run_id": run["run_id"],
        "created_at": run["created_at"],
        "persisted": True,
        "reveal_status": run["reveal_status"],
        "mode": d["mode"],
        "partition": "validation" if d["mode"] == "benchmark" else None,
        "case_id": d["case_id"],
        "prompt": d["prompt"],
        "candidate_generators": d["generators"],
        "fixed": {
            "status": "reference",
            "selected_generator": d["fixed"],
            "decision_rule": (
                f"Select {d['fixed_generator']}, the training-slate utility maximizer, "
                "when available."
            ),
        },
        "lexical": {
            "status": "experimental",
            "selected_generator": d["lexical"],
            "decision_rule": (
                "Select the highest frozen lexical score. Generator ID breaks ties. "
                "Zero retained features use fitted intercepts."
            ),
        },
        "lexical_ranking": d["ranking"],
        "lexical_ranking_scores": d["scores"],
        "retained_lexical_features": d["retained_features"],
        "decisive_prediction": None
        if decisive is None
        else {
            "generator_a": d["lexical"],
            "generator_b": d["fixed"],
            "p_a_preferred_given_decisive": decisive,
        },
        "provenance": d["provenance"],
    }


def run_result(app: Workbench, run: SavedRun, review_port: int) -> RunResult:
    refs: list[ClipReference] = []
    for asset in app.media(run["run_id"]):
        original = asset.get("provenance", {})
        state = (
            "verified"
            if original
            else "integrity_failure"
            if asset["issue"]
            else "unverified"
            if asset["cached"]
            else "missing"
        )
        refs.append(
            {
                "clip_id": asset["clip_id"],
                "generator": asset["generator"],
                "selected_by": asset["policies"],
                "local_availability": state,
                "mime_type": "video/mp4",
                "byte_size": original.get("size"),
                "sha256": original.get("sha256"),
                "archive_member": original.get("archive_member"),
                "local_review_url": f"http://127.0.0.1:{review_port}{asset['url']}"
                if original
                else None,
            }
        )
    result: RunResult = {**decision_result(run), "selected_clips": refs}
    if "outcome" in run:
        d, o = run["decision"], run["outcome"]
        if d.get("study") == "datapoint":
            result["recorded_vote_shares"] = o
            result["revealed_at"] = run["revealed_at"]
            return result
        complete = o["state"] == "complete"
        n = len(d["supported_generators"])
        result["revealed_at"] = run["revealed_at"]
        result["outcome"] = {
            "source": "historical_human_annotations",
            "state": o["state"],
            "scores_against_complete_slate": complete,
            "opponents_per_generator": n - 1 if complete else None,
            "usable_edges_on_complete_slate": n * (n - 1) // 2 if complete else None,
            "win_tie_loss_credit": {"win": 1.0, "tie": 0.5, "loss": 0.0},
            "fixed_generator": d["fixed"],
            "lexical_generator": d["lexical"],
            "fixed_mean_preference_credit": o.get("fixed_credit"),
            "lexical_mean_preference_credit": o.get("lexical_credit"),
            "lexical_minus_fixed": o.get("difference"),
            "result_artifact": o["source"],
            "result_sha256": o["source_sha256"],
        }
    return result


@contextmanager
def workbench_errors() -> Iterator[None]:
    try:
        yield
    except (KeyError, ValueError, MissingArtifact) as exc:
        raise ToolError(str(exc.args[0])) from exc


def strict_tool(fn: Callable, annotations: ToolAnnotations) -> Tool:
    """Reject unknown arguments in both the advertised schema and the actual SDK validator."""
    tool = Tool.from_function(fn, annotations=annotations)
    args = tool.fn_metadata.arg_model
    tool.fn_metadata.arg_model = create_model(
        args.__name__, __base__=args, __config__=ConfigDict(extra="forbid", strict=True)
    )
    tool.parameters["additionalProperties"] = False
    return tool


def server(app: Workbench, review_port: int = 8765) -> MCPServer:
    read = ToolAnnotations(read_only_hint=True, open_world_hint=False)
    create = ToolAnnotations(
        read_only_hint=False, destructive_hint=False, idempotent_hint=False, open_world_hint=False
    )
    reveal = ToolAnnotations(
        read_only_hint=False, destructive_hint=False, idempotent_hint=True, open_world_hint=False
    )

    def list_benchmark_cases(
        study: Literal["historical", "datapoint"] = "historical",
        search: Annotated[str, Field(max_length=256)] = "",
        complete_only: bool = True,
        cached_only: bool = False,
        limit: Annotated[int, Field(ge=1, le=20)] = 10,
        offset: Annotated[int, Field(ge=0)] = 0,
    ) -> CasePage:
        """Find validation cases by literal prompt substring. Pages use stable case ID order."""
        with workbench_errors():
            cached = set(app.available_cases()) if study == "historical" else set()
            cases = app.cases(complete_only=complete_only, study=study)
        matches = [
            case
            for case in cases
            if search.casefold() in case.prompt.casefold()
            and (not cached_only or case.case_id in cached)
        ]
        end = offset + limit
        return {
            "partition": "validation",
            "total_matches": len(matches),
            "next_offset": end if end < len(matches) else None,
            "cases": [
                {
                    "case_id": c.case_id,
                    "prompt": c.prompt,
                    "generators": c.generators,
                    "complete_slate": c.complete,
                    "selected_clips_cached": c.case_id in cached,
                }
                for c in matches[offset:end]
            ],
        }

    def create_run(
        request: BenchmarkInput | NewPromptInput | DatapointPrompt | DatapointCase,
    ) -> DecisionResult:
        """Save one decision. For contemporary use study=datapoint, policy=semantic (MiniLM)
        or lexical (TF-IDF) and a prompt or validation case_id. Otherwise historical v1."""
        with workbench_errors():
            return decision_result(app.decide(**request.model_dump()))

    def get_run(run_id: RunID) -> RunResult:
        """Read a saved decision, its local clip references and any previously revealed credit."""
        with workbench_errors():
            return run_result(app, app.get(run_id), review_port)

    def reveal_benchmark_outcome(run_id: RunID) -> RunResult:
        """Reveal a saved benchmark run. Free text has no recorded benchmark outcome."""
        with workbench_errors():
            return run_result(app, app.reveal(run_id), review_port)

    return MCPServer(
        "FrameBench",
        tools=[
            strict_tool(list_benchmark_cases, read),
            strict_tool(create_run, create),
            strict_tool(get_run, read),
            strict_tool(reveal_benchmark_outcome, reveal),
        ],
        instructions=(
            "For contemporary work use study datapoint and an explicit experimental policy. "
            "Neither challenger improved validation selection. Both modern reserves are closed. "
            "Datapoint uses predicted vote shares and has no clips. For historical v1 only: "
            "Replay historical validation cases. Save the decision, retrieve clip references, "
            "then reveal recorded human credit separately. A reference identifies a recording "
            "for local review. The lexical policy is experimental. Routing v1 missed its "
            "primary objective and its secondary selection gain remains uncertain. "
            "The test partition has been evaluated. The six cached cases are curated examples. "
            "Replay supplies no new performance estimate, generation or visual assessment."
        ),
    )
