#!/usr/bin/env python3
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / ".codex-plugin" / "plugin.json"
SKILL = ROOT / "skills" / "standalone-bundler" / "SKILL.md"
BUNDLER = ROOT / "scripts" / "bundle_files.py"
PROJECT_CLI_NAME = "pa" + "ckx"


def require(condition: bool, message: str) -> None:
    if not condition:
        print(f"FAIL: {message}", file=sys.stderr)
        raise SystemExit(1)


def main() -> int:
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    require(data["name"] == "standalone-bundler", "manifest name mismatch")
    require(data["skills"] == "./skills/", "manifest must expose skills")
    require(PROJECT_CLI_NAME not in json.dumps(data).lower(), "manifest must not mention project-specific CLI names")

    skill = SKILL.read_text(encoding="utf-8")
    require("Do not assume any project-local bundling CLI is installed" in skill, "skill must reject project CLI dependency")
    require("../../scripts/bundle_files.py" in skill, "skill must reference bundled helper")
    require("relevance" in skill and "coverage" in skill and "token_efficiency" in skill, "rubric missing")

    helper = BUNDLER.read_text(encoding="utf-8")
    require("import argparse" in helper and "from pathlib import Path" in helper, "helper should use stdlib")
    require(PROJECT_CLI_NAME not in helper, "helper must not mention project-specific CLI names")

    result = subprocess.run([sys.executable, str(BUNDLER), "--help"], text=True, capture_output=True)
    require(result.returncode == 0, result.stderr)
    require("--preview" in result.stdout and "--include" in result.stdout, "helper help missing expected flags")

    print(f"OK: {ROOT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
