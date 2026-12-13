"""One local MiniLM snapshot. No tokens, Hub client or model code downloads."""

import fcntl
import json
from pathlib import Path

from framebench.dataset import save
from framebench.modern.acquire import fetch, verify

LIMIT = 150 * 1024**2


def configuration(base: Path) -> None:
    def read(name: str) -> dict:
        return json.loads((base / name).read_bytes())

    model = read("config.json")
    pool = read("1_Pooling/config.json")
    tok = read("tokenizer_config.json")
    if not (
        model["model_type"] == "bert"
        and model["hidden_size"] == 384
        and model["num_hidden_layers"] == 6
        and model["num_attention_heads"] == 12
        and model["vocab_size"] == 30522
        and tok["do_lower_case"]
        and tok["tokenizer_class"] == "BertTokenizer"
        and read("sentence_bert_config.json")["max_seq_length"] == 256
        and pool["word_embedding_dimension"] == 384
        and [k for k, v in pool.items() if k.startswith("pooling_mode") and v]
        == ["pooling_mode_mean_tokens"]
        and [m["type"].split(".")[-1] for m in read("modules.json")]
        == ["Transformer", "Pooling", "Normalize"]
        and read("tokenizer.json")["model"]["type"] == "WordPiece"
    ):
        raise ValueError("Unexpected MiniLM configuration")


def acquire_encoder(root: Path, pin: dict, *, online: bool = False) -> dict:
    base = root / pin["revision"]
    journal = root / "reserved-bytes"
    root.mkdir(parents=True, exist_ok=True)
    entries = {}
    with (root / "encoder.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        # Check every small file before touching the checkpoint.
        for name in sorted(pin["files"], key=lambda n: (n == "model.safetensors", n)):
            if name == "model.safetensors":
                configuration(base)
            meta = pin["files"][name]
            path = base / name
            if path.exists():
                data = path.read_bytes()
            else:
                if not online:
                    raise ValueError(f"Missing offline artifact {name}")
                used = int(journal.read_text()) if journal.exists() else 0
                if used < 0 or used + pin["inventory_bytes"] + meta["bytes"] > LIMIT:
                    raise ValueError("Encoder ceiling exceeded")
                url = f"https://huggingface.co/{pin['repo']}/resolve/{pin['revision']}/{name}"
                data = fetch(url, meta["bytes"], "", journal, 0)
                verify(data, meta)
                save(path, data)
            entries[name] = dict(bytes=len(data), sha256=verify(data, meta))
    return dict(
        repo=pin["repo"],
        revision=pin["revision"],
        license=pin["license"],
        files=entries,
        artifact_bytes=sum(i["bytes"] for i in entries.values()),
        reserved_bytes=int(journal.read_text()) if journal.exists() else 0,
        inventory_bytes=pin["inventory_bytes"],
        ceiling=LIMIT,
    )
