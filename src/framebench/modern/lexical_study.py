"""Grouped training search, independent refit and validation replay."""

import hashlib

import numpy as np

from framebench.baselines import Model
from framebench.dataset import json_bytes
from framebench.modern import pilot
from framebench.modern.interactions import fit_interactions, predict, predict_text
from framebench.modern.lexical_eval import assess, recommendation
from framebench.modern.preferences import Vote, require


def panel(
    train: list[Vote],
    texts: dict[str, str],
    held: dict[str, str],
    registry: list[str],
    cfg: dict,
    strengths: list[int],
    baseline: dict,
    *,
    equal: bool = False,
) -> tuple[dict, dict]:
    if texts.keys() & held.keys():
        raise ValueError("Overlapping prompt inputs")
    common = {"fixed": {"selected": baseline["selected"]["fixed"]}}
    for name in ("uniform", "head_to_head", "bradley_terry"):
        key = name + "_equal_clips" if equal and name != "uniform" else name
        common[name] = predict(Model(**baseline["parameters"][key]))
        if common[name]["selected"] != baseline["selected"][key]:
            raise ValueError("Baseline choice mismatch")
    outputs = {p: dict(common) for p in held}
    fits = {}
    for strength in [None, *strengths]:
        name = "identity" if strength is None else str(strength)
        router, diagnostics = fit_interactions(
            train, texts, registry, cfg, strength, equal_clips=equal
        )
        predictions = predict_text(router, held)
        fits[name] = dict(model=router.serialize(), diagnostics=diagnostics)
        if router.vocabulary is not None:
            fits[name]["coverage"] = router.vocabulary.transform(held)[1]
        for p, record in predictions.items():
            if strength is None:
                bt = common["bradley_terry"]
                if record["selected"] != bt["selected"] or not np.allclose(
                    record["q"], bt["q"], atol=cfg["probability_tolerance"], rtol=0
                ):
                    raise ValueError("Independent ablation disagrees with BT")
            outputs[p][name] = record
    return outputs, fits


def candidate(predictions: dict, strength: int) -> dict:
    policies = ("fixed", "uniform", "head_to_head", "bradley_terry", "identity")
    return {
        p: {k: v[k] for k in policies} | {"lexical": v[str(strength)]}
        for p, v in predictions.items()
    }


def tune(train: list[Vote], texts: dict[str, str], registry: list[str], cfg: dict) -> dict:
    require(train, "train")
    if set(texts) != {r.prompt for r in train}:
        raise ValueError("Unexpected training texts")
    folds = pilot.folds(train, cfg)
    outputs = {}
    fits = []
    for f in range(cfg["folds"]):
        sample = [r for r in train if folds[r.group] != f]
        inside = {r.prompt: texts[r.prompt] for r in sample}
        held = {p: texts[p] for p in sorted(texts.keys() - inside.keys())}
        predictions, models = panel(
            sample,
            inside,
            held,
            registry,
            cfg,
            cfg["interaction_l2"],
            pilot.train_policies(sample, registry, cfg),
        )
        outputs.update(predictions)
        fits.append(models)
    scores = {
        str(s): assess(train, registry, cfg, candidate(outputs, s), "train")
        for s in cfg["interaction_l2"]
    }
    best = max(
        cfg["interaction_l2"],
        key=lambda s: (round(scores[str(s)]["selection"]["lexical"]["utility"]["mean"], 12), s),
    )
    return dict(folds=folds, selected_l2=best, scores=scores, models=fits, predictions=outputs)


def freeze(
    train: list[Vote], texts: dict[str, str], held: dict[str, str], registry: list[str], cfg: dict
) -> dict:
    cv = tune(train, texts, registry, cfg)
    strength = cv["selected_l2"]
    baseline = pilot.train_policies(train, registry, cfg)
    fits = {}
    predictions = {}
    for name in ("votes", "equal_clips"):
        pred, models = panel(
            train, texts, held, registry, cfg, [strength], baseline, equal=name == "equal_clips"
        )
        fits[name] = models
        predictions[name] = candidate(pred, strength)
    return dict(
        cv=cv,
        fit=dict(registry=registry, selected_l2=strength, models=fits),
        predictions=predictions,
    )


def check_baselines(view: dict, reference: dict, *, equal: bool = False) -> None:
    for name in ("fixed", "uniform", "head_to_head", "bradley_terry"):
        key = (
            name + "_equal_clips" if equal and name in ("head_to_head", "bradley_terry") else name
        )

        def check(actual: float, expected: float) -> None:
            if abs(actual - expected) > 1e-12:
                raise ValueError("Phase 6B scoring mismatch")

        for metric in ("prompt_macro", "group_utility"):
            observed = view["selection"][name][metric]
            expected = reference["selection"][key][metric]
            if not np.allclose(observed, expected, atol=1e-12, rtol=0):
                raise ValueError("Phase 6B selection mismatch")
        if name != "fixed":
            current = view["probability"][name]
            previous = reference["probability"][key]
            for metric in ("log_loss", "brier"):
                check(current[metric]["mean"], previous[metric]["mean"])
            check(current["calibration"]["ece"], previous["calibration"]["ece"])


def replay(
    train: list[Vote],
    validation: list[Vote],
    registry: list[str],
    cfg: dict,
    cv: dict,
    predictions: dict,
) -> dict:
    reference = pilot.run(train, validation, registry, cfg)
    digest = hashlib.sha256(json_bytes(reference)).hexdigest()
    if digest != cfg["baseline_sha256"] or reference["folds"] != cv["folds"]:
        raise ValueError("Phase 6B reproduction failed")
    for view in cv["scores"].values():
        check_baselines(view, reference["cv"])
    results = {}
    for key in ("votes", "equal_clips"):
        view = assess(validation, registry, cfg, predictions[key], "validation")
        check_baselines(view, reference["validation"], equal=key == "equal_clips")
        results[key] = view
    chosen = cv["scores"][str(cv["selected_l2"])]
    return dict(
        reproduced_sha256=digest,
        selected_l2=cv["selected_l2"],
        decision=recommendation(chosen, results["votes"], results["equal_clips"]),
        **results,
    )
