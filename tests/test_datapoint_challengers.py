"""Synthetic Phase 6F tests. No model download or source data required."""

import json
from pathlib import Path

import numpy as np
import pytest

from framebench.baselines import Model
from framebench.dataset import json_bytes
from framebench.modern.challengers import Inputs, candidate, infer, prepare, transform
from framebench.modern.datapoint_baselines import panel
from framebench.modern.datapoint_export import allowed
from framebench.modern.minilm import LIMIT, acquire_encoder
from framebench.modern.preferences import Vote

CFG = dict(
    bt_l2=1,
    bt_gradient_tolerance=1e-8,
    bt_max_iterations=100,
    gradient_tolerance=1e-7,
    max_iterations=100,
    probability_tolerance=1e-8,
    token_pattern=r"\b\w\w+\b",
    min_df=2,
    max_features=12,
    components=1,
    seed=62026,
    calibration_bins=10,
    bootstrap_replicates=100,
)
REG = ["a", "b"]


def sample(part: str = "train") -> tuple[list[Vote], Inputs]:
    texts = {}
    vectors = {}
    rows = []
    for i in range(6):
        p = part + str(i)
        texts[p] = "run fast" if i % 2 else "stand still"
        vectors[p] = [1.0, 0.0] if i % 2 else [0.0, 1.0]
        k = 9 if i % 2 else 1
        rows.append(Vote(part, p, p, "a", "b", p + "a", p + "b", k, 10 - k))
    return rows, Inputs(texts, vectors)


@pytest.mark.parametrize("kind", ["lexical", "semantic"])
def test_fold_transform_identity_and_frozen_predictions(kind: str) -> None:
    train, data = sample()
    _, held = sample("validation")
    ref = panel(train, REG, CFG, sensitivity=True)["predictions"]
    model, pred, stats = candidate(train, data, held, REG, CFG, kind, [1], ref, final=True)
    assert pred == infer(json.loads(json_bytes(model)), held)
    assert max(stats["parity"].values()) < 1e-8
    assert pred["validation0"][kind]["q"][0] < 0.3
    assert pred["validation1"][kind]["q"][0] > 0.7
    assert pred["validation0"][kind + "_identity"]["q"][0] == pytest.approx(0.5)
    assert pred["validation0"][kind + "_zero"]["q"][0] == pytest.approx(0.5)
    x, _ = transform(held, kind, model["transform"])
    coef = np.asarray(model["models"][kind]["coef"])
    scores = coef[:, 0] + (x @ coef[:, 1:].T)[0]
    reverse = Model("bradley_terry", "prompt", REG, dict(zip(REG, scores, strict=True)), {}, {})
    assert reverse.predict("b", "a")[0][0] == pytest.approx(1 - pred["validation0"][kind]["q"][0])
    held.texts["validation0"] = "foreign unseen"
    held.vectors["validation0"] = [-1.0, 0.0]
    assert candidate(train, data, held, REG, CFG, kind, [1], ref, final=True)[0] == model
    with pytest.raises(ValueError, match="Leaking"):
        candidate(train, data, data, REG, CFG, kind, [1], ref)


def test_empty_and_oov() -> None:
    _, data = sample()
    v = prepare(data, "lexical", CFG)
    x, stats = transform(Inputs({"a": "", "b": "novel"}, {}), "lexical", v)
    assert x.nnz == 0 and stats["empty_vectors"] == 2
    with pytest.raises(ValueError, match="unit"):
        transform(
            Inputs({"p": "x"}, {"p": [0.0, 0.0]}), "semantic", prepare(data, "semantic", CFG)
        )


def test_pins_and_budget(tmp_path: Path) -> None:
    pin = dict(
        repo="synthetic",
        license="example",
        revision="abc",
        inventory_bytes=10,
        files={"config.json": {"bytes": 2, "sha256": "0" * 64}},
    )
    base = tmp_path / "abc"
    base.mkdir()
    (base / "config.json").write_text("{}")
    with pytest.raises(ValueError, match="SHA-256"):
        acquire_encoder(tmp_path, pin)
    (tmp_path / "reserved-bytes").write_text(str(LIMIT))
    with pytest.raises(ValueError, match="ceiling"):
        acquire_encoder(tmp_path, pin | {"revision": "other"}, online=True)


def test_reject_reserved_membership() -> None:
    with pytest.raises(ValueError, match="Development"):
        allowed({}, "test")
    split = dict(
        expanded=["r"],
        assignments={
            p: dict(group="g", partition=part, publisher="train", eligible=True)
            for p, part in (("r", "test"), ("v", "validation"))
        },
    )
    with pytest.raises(ValueError, match="Reserved"):
        allowed(split, "validation")


def test_complete_panel_and_judge_weights() -> None:
    from framebench.modern.challenger_eval import diagnostics
    from framebench.modern.lexical_eval import assess

    val, data = sample("validation")
    pred = {
        p: dict(
            fixed={"selected": "a"},
            identity={"selected": "b", "q": [0.45]},
            semantic={"selected": "a" if p.endswith(("1", "3", "5")) else "b", "q": [0.6]},
        )
        for p in data.texts
    }
    shares = np.array([r.wins / 10 for r in val])
    raw = diagnostics(val, REG, pred, shares, np.ones(6), CFG)
    assert raw["semantic"]["utility"]["mean"] == pytest.approx(0.9)
    assert raw["semantic"]["minus_fixed"]["mean"] == pytest.approx(0.4)
    balanced = diagnostics(val, REG, pred, np.full(6, 0.5), np.ones(6), CFG)
    assert balanced["semantic"]["minus_fixed"]["mean"] == pytest.approx(0)
    with pytest.raises(ValueError, match="Missing"):
        assess(val, [*REG, "c"], CFG, pred, "validation", "semantic")


def test_isolated_worker_on_tiny_synthetic_encoder() -> None:
    """Run only when the optional environment exists. No Hub, weights or benchmark."""
    import os
    import subprocess

    env = Path(__file__).resolve().parents[1] / "research/semantic"
    python = env / ".venv/bin/python"
    if not python.exists():
        pytest.skip("optional encoder environment")
    code = """
import torch, tempfile
from pathlib import Path
from transformers import BertModel, BertConfig, BertTokenizerFast
from encode import encode
torch.manual_seed(1)
with tempfile.TemporaryDirectory() as folder:
    path=Path(folder)
    (path/"vocab.txt").write_text("[PAD]\\n[UNK]\\n[CLS]\\n[SEP]\\n[MASK]\\nred\\nblue\\n")
    tok=BertTokenizerFast(vocab_file=str(path/"vocab.txt"))
    tok.save_pretrained(folder)
    BertModel(BertConfig(vocab_size=7,hidden_size=384,num_hidden_layers=1,
              num_attention_heads=12,intermediate_size=32)).save_pretrained(folder)
    try:
        encode(path,["  "])
    except ValueError:
        pass
    else:
        raise AssertionError("blank input")
    v=encode(path,["red","blue","red"])
    assert v["vectors"][0]==v["vectors"][2]!=v["vectors"][1]
    assert v["synthetic_length"]>256
"""
    subprocess.run(
        [python, "-c", code],
        cwd=env,
        env=os.environ | {"HF_HUB_OFFLINE": "1", "TOKENIZERS_PARALLELISM": "false"},
        check=True,
    )


def test_score_rejects_modified_freeze_before_outcomes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import importlib

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    cli = importlib.import_module("datapoint_challengers")
    evidence = tmp_path / "archive"
    evidence.mkdir()
    monkeypatch.setattr(cli, "EVIDENCE", evidence)
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    monkeypatch.setattr(cli.baseline, "git", lambda *_: b"locked")
    monkeypatch.setattr(cli.baseline, "score", lambda *_: pytest.fail("validation accessed"))
    monkeypatch.setattr(cli, "load_votes", lambda *_: pytest.fail("votes accessed"))
    for name in cli.FROZEN:
        (evidence / name).write_bytes(b"locked")
        (tmp_path / name).write_bytes(b"locked")
    (tmp_path / "predictions.json").write_bytes(b"changed")
    with pytest.raises(ValueError, match="committed freeze"):
        cli.score(tmp_path, {}, {}, {}, {})
