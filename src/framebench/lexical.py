"""Fold-local word TF-IDF and signed, regularized generator utility scores."""

import re
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from math import log

import numpy as np
from scipy.linalg import helmert
from scipy.optimize import minimize
from scipy.sparse import csr_matrix
from scipy.special import expit

from framebench.baselines import weights
from framebench.development import Edge, enforce_partition


def terms(text: str, pattern: str) -> list[str]:
    words = re.findall(pattern, text.lower())
    return words + [a + " " + b for a, b in zip(words, words[1:], strict=False)]


@dataclass(frozen=True)
class Vocabulary:
    pattern: str
    names: list[str]
    idf: list[float]

    @classmethod
    def fit(cls, prompts: Mapping[str, str], cfg: dict) -> "Vocabulary":
        if not prompts:
            raise ValueError("no training documents")
        counts: Counter[str] = Counter()
        documents: Counter[str] = Counter()
        for pid in sorted(prompts):
            words = terms(prompts[pid], cfg["token_pattern"])
            counts.update(words)
            documents.update(sorted(set(words)))
        eligible = (t for t in counts if documents[t] >= cfg["min_df"])
        retained = sorted(eligible, key=lambda t: (-counts[t], t))[: cfg["max_features"]]
        names = sorted(retained)
        return cls(
            cfg["token_pattern"],
            names,
            [1 + log((len(prompts) + 1) / (documents[t] + 1)) for t in names],
        )

    def transform(self, texts: Mapping[str, str]) -> tuple[csr_matrix, dict]:
        """Rows follow sorted prompt IDs. OOV counts include pruned n-grams."""
        vocab = {t: i for i, t in enumerate(self.names)}
        indices, values, indptr = [], [], [0]
        coverage = {}
        for p in sorted(texts):
            counts = Counter(terms(texts[p], self.pattern))
            known = sorted((vocab[t], n) for t, n in counts.items() if t in vocab)
            v = np.array([n * self.idf[i] for i, n in known])
            if v.size:
                v /= np.linalg.norm(v)
            indices.extend(i for i, _ in known)
            values.extend(v.tolist())
            indptr.append(len(indices))
            coverage[p] = {
                "features": len(known),
                "occurrences": sum(counts.values()),
                "oov": sum(counts.values()) - sum(n for _, n in known),
            }
        matrix = csr_matrix((values, indices, indptr), shape=(len(texts), len(vocab)))
        total = sum(r["occurrences"] for r in coverage.values())
        return matrix, {
            "vocabulary": len(vocab),
            "density": matrix.nnz / max(1, np.prod(matrix.shape).item()),
            "empty_vectors": sum(r["features"] == 0 for r in coverage.values()),
            "oov_fraction": sum(r["oov"] for r in coverage.values()) / max(1, total),
            "by_prompt": coverage,
        }


@dataclass
class Router:
    generators: list[str]
    coefficients: np.ndarray
    vocabulary: Vocabulary | None

    def scores(self, texts: Mapping[str, str], *, zero: bool = False) -> np.ndarray:
        base = np.broadcast_to(self.coefficients[:, 0], (len(texts), len(self.generators)))
        if self.vocabulary is None or zero:
            return base.copy()
        matrix, _ = self.vocabulary.transform(texts)
        return base + matrix @ self.coefficients[:, 1:].T

    def probability(self, text: str, a: str, b: str, *, zero: bool = False) -> float:
        if a == b or a not in self.generators or b not in self.generators:
            raise ValueError("two distinct known generators required")
        s = self.scores({"query": text}, zero=zero)[0]
        return float(expit(s[self.generators.index(a)] - s[self.generators.index(b)]))

    def serialize(self) -> dict:
        return {
            "generators": self.generators,
            "coefficients": self.coefficients.tolist(),
            "vocabulary": asdict(self.vocabulary) if self.vocabulary is not None else None,
        }

    @classmethod
    def restore(cls, record: dict) -> "Router":
        v = record["vocabulary"]
        return cls(
            record["generators"],
            np.asarray(record["coefficients"]),
            Vocabulary(**v) if v is not None else None,
        )


def fit_router(
    edges: Sequence[Edge],
    texts: Mapping[str, str],
    vocabulary: Vocabulary | None,
    penalty: float,
    cfg: dict,
) -> tuple[Router, dict]:
    enforce_partition(edges, "train")
    if set(texts) != {e.prompt for e in edges} or any(e.label not in ("A", "B") for e in edges):
        raise ValueError("fit requires matching training prompts and decisive edges")
    if penalty <= 0 or any(e.a == e.b for e in edges):
        raise ValueError("positive ridge and distinct candidates required")
    generators = sorted({g for e in edges for g in (e.a, e.b)})
    k = len(generators)
    basis = helmert(k, full=False).T
    n = len(edges)
    pids = sorted(texts)
    pmap = {p: i for i, p in enumerate(pids)}
    p = np.array([pmap[e.prompt] for e in edges])
    a = np.array([generators.index(e.a) for e in edges])
    b = np.array([generators.index(e.b) for e in edges])
    y = np.array([float(e.label == "A") for e in edges])
    w = weights([e.prompt for e in edges], [e.group for e in edges], cfg["fit_weighting"])
    w *= n / w.sum()
    x = vocabulary.transform(texts)[0] if vocabulary is not None else csr_matrix((len(pids), 0))
    width = x.shape[1] + 1

    def objective(flat: np.ndarray) -> tuple[float, np.ndarray]:
        theta = flat.reshape(k - 1, width)
        coefs = basis @ theta
        scores = x @ coefs[:, 1:].T + coefs[:, 0]
        logits = scores[p, a] - scores[p, b]
        residual = w * (expit(logits) - y)
        shape = len(pids) * k
        ds = (
            np.bincount(p * k + a, residual, minlength=shape)
            - np.bincount(p * k + b, residual, minlength=shape)
        ).reshape(len(pids), k)
        gradient = np.column_stack((ds.sum(axis=0), (x.T @ ds).T))
        cost = w @ np.logaddexp(0, (1 - 2 * y) * logits) + 0.5 * penalty * (flat @ flat)
        return float(cost / n), ((basis.T @ gradient + penalty * theta) / n).ravel()

    result = minimize(
        objective,
        np.zeros((k - 1) * width),
        jac=True,
        method="L-BFGS-B",
        options={
            "maxiter": cfg["max_iterations"],
            "gtol": cfg["gradient_tolerance"],
            "ftol": cfg["function_tolerance"],
        },
    )
    if not result.success or not np.isfinite(result.fun) or not np.isfinite(result.jac).all():
        raise ValueError(f"ridge optimization failed: {result.message}")
    return Router(generators, basis @ result.x.reshape(k - 1, width), vocabulary), {
        "iterations": int(result.nit),
        "objective": float(result.fun),
        "gradient_inf": float(np.max(np.abs(result.jac))),
        "termination": str(result.message),
        "penalty": penalty,
    }


def edge_probabilities(
    edges: Sequence[Edge], texts: Mapping[str, str], model: Router, *, zero: bool = False
) -> np.ndarray:
    scores = model.scores(texts, zero=zero)
    rows = {p: i for i, p in enumerate(sorted(texts))}
    ids = {m: i for i, m in enumerate(model.generators)}
    return expit(
        [scores[rows[e.prompt], ids[e.a]] - scores[rows[e.prompt], ids[e.b]] for e in edges]
    )
