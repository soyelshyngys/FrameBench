"""Print one Codex -c argument for this checkout. No config or trust settings are written."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def config_argument(root: Path) -> str:
    # JSON string quoting is compatible with TOML basic strings for filesystem paths.
    # Keep non-ASCII code points intact, including ones outside the BMP.
    def quoted(path: Path) -> str:
        return json.dumps(str(path), ensure_ascii=False).replace("\x7f", "\\u007f")

    command = quoted(root / "integrations/mcp/.venv/bin/python")
    script = quoted(root / "scripts/mcp_server.py")
    return f"mcp_servers.framebench={{command={command},args=[{script}],cwd={quoted(root)}}}"


if __name__ == "__main__":
    print(config_argument(ROOT))
