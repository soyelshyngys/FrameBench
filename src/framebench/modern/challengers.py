"""Phase 6F fold-local designs, independent ablations and complete-slate forecasts."""

from dataclasses import asdict, dataclass

import numpy as np
from scipy.sparse import csr_matrix, hstack, kron

from framebench.baselines import Model, weights
from framebench.lexical import Vocabulary
from framebench.modern.interactions import optimize, predict
from framebench.modern.lexical_eval import assess
from framebench.modern.pilot import folds
from framebench.modern.preferences import Vote, edges, require

KINDS = ("lexical", "semantic")


@dataclass(frozen=True)
class Inputs:
    texts: dict[str, str]
    vectors: dict[str, list[float]]

    def take(self, ids: set[str]) -> "Inputs":
        return Inputs(
            {p: self.texts[p] for p in sorted(ids)}, {p: self.vectors[p] for p in sorted(ids)}
        )


def transform(data: Inputs, kind: str, state: dict) -> tuple[csr_matrix, dict]:
    if kind == "lexical":
        return Vocabulary(**state).transform(data.texts)
    if kind != "semantic" or data.texts.keys() != data.vectors.keys():
        raise ValueError("Unrecognized design or unmatched rows")
    x = np.array([data.vectors[p] for p in sorted(data.texts)], dtype=float)
    if not np.allclose(np.linalg.norm(x, axis=1), 1, atol=1e-6, rtol=0):
        raise ValueError("Expected unit embeddings")
    z = (x - state["mean"]) @ np.array(state["axes"]).T
    norm = np.linalg.norm(z, axis=1)
    if not np.isfinite(norm).all() or np.any(norm <= 1e-12):
        raise ValueError("Degenerate projection")
    return csr_matrix(z / norm[:, None]), dict(
        min_norm=float(norm.min()), mean_norm=float(norm.mean())
    )


def prepare(data: Inputs, kind: str, cfg: dict) -> dict:
    if kind == "lexical":
        vocabulary = Vocabulary.fit(data.texts, cfg)
        if not vocabulary.names:
            raise ValueError("Empty training vocabulary")
        return asdict(vocabulary)
    if kind != "semantic":
        raise ValueError("Unsupported features")
    x = np.array([data.vectors[p] for p in sorted(data.texts)], dtype=float)
    center = x.mean(axis=0)
    _, s, axes = np.linalg.svd(x - center, full_matrices=False)
    n = cfg["components"]
    if n >= len(s) or s[n - 1] <= 1e-12:
        raise ValueError("Insufficient training rank")
    axes = axes[:n].copy()
    for axis in axes:
        if axis[np.argmax(abs(axis))] < 0:
            axis *= -1
    return dict(
        mean=center.tolist(), axes=axes.tolist(), explained=float((s[:n] @ s[:n]) / (s @ s))
    )


def fit_design(
    rows: list[Vote],
    registry: list[str],
    cfg: dict,
    x: csr_matrix,
    strength: int,
    *,
    balanced: bool = False,
) -> dict:
    """Rows of x follow sorted unique prompts. One canonical observation per edge."""
    require(rows, "train")
    graphs = edges(rows, registry)
    if len(graphs) != x.shape[0] or registry != sorted(registry) or strength <= 0:
        raise ValueError("Invalid design")
    pairs = sorted(next(iter(graphs.values())))
    ordered = [graphs[p][pair][0] for p in sorted(graphs) for pair in pairs]
    if len(ordered) != len(rows) or any(r.total != 10 for r in rows):
        raise ValueError("Expected ten choices per unique edge")
    incidence = np.zeros((len(pairs), len(registry)))
    for j, (a, b) in enumerate(pairs):
        incidence[j, registry.index(a)] = 1
        incidence[j, registry.index(b)] = -1
    matrix = kron(hstack([np.ones((len(graphs), 1)), x]), csr_matrix(incidence), format="csr")
    counts = np.array([[r.wins, r.losses] for r in ordered], dtype=float)
    if balanced:
        mass = weights([r.prompt for r in ordered], [r.group for r in ordered], "group")
        counts *= (mass / mass.mean())[:, None]
    penalty = np.repeat([cfg["bt_l2"]] + [strength] * x.shape[1], len(registry))
    optimum, diagnostics = optimize(matrix, counts, penalty, cfg)
    coef = optimum.reshape(-1, len(registry)).T
    coef -= coef.mean(axis=0)
    return dict(registry=registry, coef=coef.tolist(), diagnostics=diagnostics)


def forecast(fit: dict, x: csr_matrix, ids: list[str], *, zero: bool = False) -> dict:
    coef = np.array(fit["coef"])
    registry = fit["registry"]
    scores = np.broadcast_to(coef[:, 0], (len(ids), len(registry))).copy()
    if not zero:
        scores += x @ coef[:, 1:].T
    result = {}
    for p, s in zip(ids, scores, strict=True):
        strengths = dict(zip(registry, s.tolist(), strict=True))
        model = Model("bradley_terry", "prompt", registry, strengths, {}, {})
        result[p] = predict(model)
        for i, a in enumerate(registry):
            for b in registry[i + 1 :]:
                if abs(model.predict(a, b)[0][0] + model.predict(b, a)[0][0] - 1) > 1e-12:
                    raise ArithmeticError("Swap error")
    return result


def infer(record: dict, held: Inputs) -> dict:
    kind = record["kind"]
    x, _ = transform(held, kind, record["transform"])
    ids = sorted(held.texts)
    result = {}
    for key, fit in record["models"].items():
        identity = "identity" in key
        result[key] = forecast(fit, x, ids, zero=identity)
        if key == kind:
            result[key + "_zero"] = forecast(fit, x, ids, zero=True)
    return {p: {key: v[p] for key, v in result.items()} for p in ids}


def candidate(
    rows: list[Vote],
    train: Inputs,
    held: Inputs,
    reg: list[str],
    cfg: dict,
    kind: str,
    grid: list[int],
    reference: dict,
    *,
    final: bool = False,
) -> tuple[dict, dict, dict]:
    if train.texts.keys() != {r.prompt for r in rows} or train.texts.keys() & held.texts.keys():
        raise ValueError("Leaking or misaligned fit")
    require(rows, "train")
    state = prepare(train, kind, cfg)
    x, training = transform(train, kind, state)
    h, coverage = transform(held, kind, state)
    ids = sorted(held.texts)
    models = {}
    errors = {}
    # Independent zero-column solve for each representation, weighting and fold.
    for balanced in [False, True] if final else [False]:
        suffix = "_group" if balanced else ""
        name = kind + "_identity" + suffix
        models[name] = fit_design(
            rows, reg, cfg, csr_matrix((len(train.texts), 0)), 1, balanced=balanced
        )
        identity = forecast(models[name], h, ids, zero=True)[ids[0]]
        bt = reference["bt_group" if balanced else "bradley_terry"]
        errors[name] = float(np.max(np.abs(np.subtract(identity["q"], bt["q"]))))
        if errors[name] > cfg["probability_tolerance"] or identity["selected"] != bt["selected"]:
            raise ArithmeticError("Independent fit failed BT parity")
        for penalty in grid:
            label = kind + suffix if final else str(penalty)
            models[label] = fit_design(rows, reg, cfg, x, penalty, balanced=balanced)
    record = dict(kind=kind, transform=state, models=models)
    diagnostics = dict(
        parity=errors,
        training=training,
        held=coverage,
        explained=state.get("explained"),
        optimizer={k: v["diagnostics"] for k, v in models.items()},
    )
    return record, infer(record, held), diagnostics


def controls(reference: dict) -> dict:
    return {n: reference[n] for n in ("uniform", "fixed", "bradley_terry", "head_to_head")}


def tune(rows: list[Vote], data: Inputs, reg: list[str], cfg: dict, cv: dict) -> dict:
    assignment = folds(rows, cfg)
    if assignment != cv["group_to_fold"] or cv["selected"] != cfg["bt_l2"]:
        raise ValueError("Phase 6E fold or penalty drift")
    trials = cv["trials"][str(cfg["bt_l2"])]["folds"]
    grid = cfg["interaction_l2"]
    results = {}
    for kind in KINDS:
        oof = {}
        diagnostics = []
        for i in range(cfg["folds"]):
            sample = [r for r in rows if assignment[r.group] != i]
            inside = {r.prompt for r in sample}
            outside = {r.prompt for r in rows if assignment[r.group] == i}
            reference = controls(trials[i]["predictions"])
            _, pred, diag = candidate(
                sample, data.take(inside), data.take(outside), reg, cfg, kind, grid, reference
            )
            diagnostics.append(diag)
            oof.update({p: reference | entry for p, entry in pred.items()})
        scores = {}
        identity = kind + "_identity"
        for penalty in grid:
            panel = {
                p: controls(items) | {identity: items[identity], kind: items[str(penalty)]}
                for p, items in oof.items()
            }
            scores[str(penalty)] = assess(rows, reg, cfg, panel, "train", kind, identity)

        def criterion(s: int, scores: dict = scores, kind: str = kind) -> tuple[float, int]:
            return round(scores[str(s)]["selection"][kind]["utility"]["mean"], 12), s

        selected = max(grid, key=criterion)
        results[kind] = dict(
            scores=scores, selected=selected, criterion=criterion(selected)[0], folds=diagnostics
        )
    nominee = max(KINDS, key=lambda k: (results[k]["criterion"], k == "semantic"))
    return dict(nominee=nominee, results=results, group_to_fold=assignment)
