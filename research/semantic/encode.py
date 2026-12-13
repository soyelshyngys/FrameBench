"""Isolated CPU worker. Accept only prompt strings, never identifiers or outcomes."""

import json
import os
import sys
from pathlib import Path

import torch
import torch.nn.functional as F
from transformers import BertModel, BertTokenizerFast


def encode(path: Path, texts: list[str]) -> dict:
    if not texts or any(not isinstance(t, str) or not t.strip() for t in texts):
        raise ValueError("Expected nonempty text")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.manual_seed(62026)
    tokenizer = BertTokenizerFast.from_pretrained(
        path, local_files_only=True, truncation_side="right"
    )
    model, info = BertModel.from_pretrained(
        path,
        local_files_only=True,
        use_safetensors=True,
        output_loading_info=True,
        attn_implementation="eager",
    )
    if any(info.get(k) for k in ("missing_keys", "mismatched_keys", "error_msgs")):
        raise ValueError("Incomplete checkpoint")
    model = model.float().cpu().eval()

    @torch.inference_mode()
    def vector(text: str) -> tuple[int, torch.Tensor]:
        n = len(tokenizer(text, truncation=False, verbose=False)["input_ids"])
        batch = tokenizer(text, truncation=True, max_length=256, return_tensors="pt")
        mask = batch["attention_mask"].unsqueeze(-1)
        if int(mask.sum()) != min(256, n):
            raise ValueError("Sequence length mismatch")
        hidden = model(**batch).last_hidden_state
        pooled = (hidden * mask).sum(1) / mask.sum(1)
        emb = F.normalize(pooled, p=2, dim=1)[0]
        if (
            emb.shape != (384,)
            or abs(emb.norm().item() - 1) > 1e-6
            or not torch.isfinite(emb).all()
        ):
            raise ValueError("Invalid embedding")
        return n, emb

    probe = "a moving camera " * 120
    length, first = vector(probe)
    if length <= 256 or not torch.equal(first, vector(probe)[1]):
        raise ArithmeticError("Truncation or deterministic inference failed")
    observations = [vector(text) for text in texts]
    return dict(
        lengths=[n for n, _ in observations],
        vectors=[e.tolist() for _, e in observations],
        synthetic_length=length,
        unexpected_keys=info.get("unexpected_keys", []),
    )


if __name__ == "__main__":
    if os.environ.get("HF_HUB_OFFLINE") != "1":
        raise RuntimeError("Offline execution only")
    print(json.dumps(encode(Path(sys.argv[1]), json.load(sys.stdin)), allow_nan=False))
