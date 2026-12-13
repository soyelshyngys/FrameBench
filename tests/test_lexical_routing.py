"""Synthetic offline controls for the signed lexical study."""

import hashlib
import json
from dataclasses import replace
from math import log
from pathlib import Path

import numpy as np
import pytest
from scipy.special import expit

from framebench.dataset import identifier, json_bytes, save
from framebench.development import Edge, complete_slates
from framebench.lexical import Router, Vocabulary, edge_probabilities, fit_router
from framebench.routing_evaluation import align_saved, pair_metrics, slate_metrics
from framebench.routing_study import grouped_folds, scoped_text, subset

CFG = {
    "token_pattern": r"(?u)\b\w\w+\b",
    "min_df": 2,
    "max_features": 1000,
    "fit_weighting": "prompt",
    "max_iterations": 1000,
    "gradient_tolerance": 1e-8,
    "function_tolerance": 1e-14,
    "bootstrap_replicates": 100,
    "bootstrap_seed": 1729,
}


def synthetic() -> tuple[list[Edge], dict[str, str]]:
    texts = {"p1": "fast river", "p2": "fast water", "p3": "slow clouds", "p4": "slow sky"}
    edges = [
        Edge(
            "train",
            p,
            "g" + p,
            p + "r",
            "left",
            "right",
            "A" if text.startswith("fast") else "B",
            (),
        )
        for p, text in texts.items()
    ]
    return edges, texts


def test_fold_local_document_frequency_and_pruning() -> None:
    train, docs = synthetic()
    # Repeating an edge must not increase the document frequency or number of documents.
    train.append(replace(train[0], comparison="extra"))
    selected = subset(docs, train[:3] + [train[-1]])
    vocab = Vocabulary.fit(selected, CFG)
    assert vocab.names == ["fast"]
    assert vocab.idf == pytest.approx([1 + log(4 / 3)])
    x, info = vocab.transform({"held": "slow sky", "mixed": "fast clouds"})
    np.testing.assert_array_equal(x.toarray(), [[0.0], [1.0]])
    assert info["empty_vectors"] == 1
    assert info["by_prompt"]["mixed"]["oov"] == 2
    same = Vocabulary.fit({"a": "not fast", "b": "not fast"}, CFG)
    assert "not fast" in same.names
    np.testing.assert_allclose(np.linalg.norm(same.transform({"p": "not fast"})[0].toarray()), 1)


def test_signed_interaction_identity_and_round_trip() -> None:
    edges, docs = synthetic()
    vocab = Vocabulary.fit(docs, CFG)
    model, diag = fit_router(edges, docs, vocab, 0.5, CFG)
    identity, _ = fit_router(edges, docs, None, 0.5, CFG)
    assert diag["gradient_inf"] < 1e-7
    assert identity.probability("fast", "left", "right") == pytest.approx(0.5)
    assert identity.probability("slow", "left", "right") == pytest.approx(0.5)
    for text in docs.values():
        p = model.probability(text, "left", "right")
        assert (p > 0.5) == text.startswith("fast")
        assert model.probability(text, "right", "left") == pytest.approx(1 - p)
    assert model.probability("", "left", "right") == model.probability(
        "foreign vocabulary", "left", "right"
    )
    base = expit(model.coefficients[0, 0] - model.coefficients[1, 0])
    assert model.probability("fast", "left", "right", zero=True) == pytest.approx(base)
    np.testing.assert_allclose(model.coefficients.sum(axis=0), 0, atol=1e-12)
    restored = Router.restore(json.loads(json.dumps(model.serialize())))
    np.testing.assert_array_equal(restored.scores(docs), model.scores(docs))
    # Reverse the original training design and outcome together, without augmentation.
    swapped = [replace(e, a=e.b, b=e.a, label="A" if e.label == "B" else "B") for e in edges]
    flipped, _ = fit_router(swapped, docs, vocab, 0.5, CFG)
    np.testing.assert_allclose(flipped.scores(docs), model.scores(docs), atol=1e-12)
    np.testing.assert_allclose(
        edge_probabilities(swapped, docs, model), 1 - edge_probabilities(edges, docs, model)
    )
    for a, b in [("unknown", "right"), ("left", "left")]:
        with pytest.raises(ValueError, match="distinct known"):
            model.probability("fast", a, b)


@pytest.mark.parametrize("part", ["test", "validation"])
def test_training_rejects_nontrain_and_extra_documents(part: str) -> None:
    edges, texts = synthetic()
    with pytest.raises(ValueError, match="exclusively train"):
        fit_router([replace(edges[0], partition=part)], {"p1": "fast"}, None, 1, CFG)
    with pytest.raises(ValueError, match="matching training"):
        fit_router(edges, texts | {"held": "leak"}, None, 1, CFG)


def test_fold_isolation() -> None:
    edges, _ = synthetic()
    rows = edges + [replace(edges[0], prompt="family", comparison="repeated")]
    a = grouped_folds(rows, 1, 3)
    assert a == grouped_folds(rows[::-1], 1, 3)
    assert a[rows[-1].group] == a[edges[0].group]
    with pytest.raises(ValueError, match="crosses fold groups"):
        grouped_folds(rows + [replace(edges[0], group="other")], 1, 3)


def test_guarded_text_projection(tmp_path: Path) -> None:
    s = 'a "quoted" word and a slash \\'
    p = identifier("prompt", s)
    names = {p: s, "held": "reserved"}
    blob = json_bytes(names)
    cfg = {"text_sha256": hashlib.sha256(blob).hexdigest()}
    split = {"prompts": {p: {"partition": "train"}, "held": {"partition": "test"}}}
    save(tmp_path / "data/processed/rewardbench/lineage/prompts.json", blob)
    assert scoped_text(tmp_path, cfg, split, {p}, "train") == {p: s}
    for part, ids in [("train", {"held"}), ("test", {"held"}), ("validation", {p})]:
        with pytest.raises(ValueError, match="outside allowed"):
            scoped_text(tmp_path, cfg, split, ids, part)
    with pytest.raises(ValueError, match="checksum"):
        scoped_text(tmp_path, {"text_sha256": "bad"}, split, {p}, "train")


def test_matching_references_and_paired_draws() -> None:
    train, _ = synthetic()
    edges = [replace(e, partition="validation") for e in train]
    saved = [
        {
            "partition": "validation",
            "a": e.a,
            "b": e.b,
            "overall": e.label,
            "comparison": e.comparison,
            "prompt": e.prompt,
            "group": e.group,
            "predictions": {
                m: {"probabilities": [0.6, 0.4]} for m in ("head_to_head", "bradley_terry")
            },
        }
        for e in edges
    ]
    probs = align_saved(edges, saved[::-1])
    for alteration in [
        [saved[0], *saved],
        saved[1:],
        [saved[0] | {"a": "bad"}, *saved[1:]],
        [saved[0] | {"partition": "test"}, *saved[1:]],
    ]:
        with pytest.raises(ValueError):
            align_saved(edges, alteration)
    result = pair_metrics(
        edges, probs | {"identity": probs["head_to_head"], "lexical": probs["head_to_head"]}, CFG
    )
    assert result["lexical_minus"]["group"]["identity"]["accuracy"] == {
        "estimate": 0,
        "ci95": [0, 0],
    }
    with pytest.raises(ValueError, match="exclusively validation"):
        pair_metrics([replace(edges[0], partition="test")], probs, CFG)


def test_slate_join_uses_frozen_choices_and_ties() -> None:
    edges = [
        Edge("validation", p, p, p + a + b, a, b, label, ())
        for p, labels in [("first", ["same", "B", "B"]), ("second", ["A", "A", "B"])]
        for (a, b), label in zip([("a", "b"), ("a", "c"), ("b", "c")], labels, strict=True)
    ]
    registry = ["a", "b", "c"]
    utility = complete_slates(edges, registry)
    prior = {
        "observations": {p: {"group": p, "utility": u} for p, u in utility.items()},
        "selections": {"training_utility": "a"},
        "views": {
            "prompt": {
                "training_utility": {"estimate": 0.625},
                "retrospective_max": {"estimate": 1.0},
            }
        },
    }
    choices = {
        p: {
            m: {"ranking": ranking}
            for m, ranking in [
                ("identity", registry),
                ("zero_text", registry),
                ("lexical", ["c", "a", "b"] if p == "first" else registry),
            ]
        }
        for p in utility
    }
    s = slate_metrics(edges, registry, choices, prior, CFG)
    assert s["changed_fraction"] == 0.5
    assert (s["gains"], s["losses"], s["neutral"]) == (1, 0, 0)
    assert s["lexical_minus"]["fixed"]["estimate"] == 0.375
    with pytest.raises(ValueError, match="slate observations"):
        slate_metrics(edges[:-1], registry, choices, prior, CFG)
