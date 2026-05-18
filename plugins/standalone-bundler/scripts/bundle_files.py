#!/usr/bin/env python3
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

DEFAULT_EXCLUDES = [
    ".git/**",
    "node_modules/**",
    "dist/**",
    "build/**",
    ".next/**",
    "coverage/**",
    "**/.DS_Store",
    "**/*.lock",
    "**/*.png",
    "**/*.jpg",
    "**/*.jpeg",
    "**/*.gif",
    "**/*.webp",
    "**/*.pdf",
    "**/*.zip",
    "**/*.tar",
    "**/*.gz",
]

SECRET_PATTERNS = [
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"gh[pousr]_[A-Za-z0-9_]{20,}"),
    re.compile(r"sk-[A-Za-z0-9_-]{20,}"),
    re.compile(r"-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----"),
]


@dataclass(frozen=True)
class SelectedFile:
    path: Path
    rel: str
    size: int
    secret_hits: int


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Standalone AI context bundler with no project CLI dependency.")
    parser.add_argument("--root", default=".", help="Root directory to scan.")
    parser.add_argument("--include", action="append", default=[], help="Glob to include. Repeatable.")
    parser.add_argument("--exclude", action="append", default=[], help="Glob to exclude. Repeatable.")
    parser.add_argument("--search", action="append", default=[], help="Case-insensitive text filter. Repeatable OR.")
    parser.add_argument("--preview", action="store_true", help="Print selected files and receipt without content.")
    parser.add_argument("--format", choices=["markdown", "xml", "jsonl"], default="markdown")
    parser.add_argument("--output", help="Write bundle to this path. Defaults to stdout.")
    parser.add_argument("--max-bytes", type=int, default=0, help="Fail if selected content exceeds this byte budget.")
    return parser.parse_args()


def norm_rel(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def matches_any(rel: str, patterns: Iterable[str]) -> bool:
    return any(fnmatch.fnmatch(rel, pattern) or fnmatch.fnmatch("/" + rel, pattern) for pattern in patterns)


def is_binary(path: Path) -> bool:
    try:
        sample = path.read_bytes()[:4096]
    except OSError:
        return True
    return b"\0" in sample


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def secret_hit_count(text: str) -> int:
    return sum(len(pattern.findall(text)) for pattern in SECRET_PATTERNS)


def discover(root: Path, includes: list[str], excludes: list[str], searches: list[str]) -> list[SelectedFile]:
    include_patterns = includes or ["**/*"]
    exclude_patterns = DEFAULT_EXCLUDES + excludes
    selected: list[SelectedFile] = []
    lowered_searches = [term.lower() for term in searches]

    for current_root, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if not matches_any(norm_rel(Path(current_root, d), root) + "/", exclude_patterns)]
        for file_name in files:
            path = Path(current_root, file_name)
            rel = norm_rel(path, root)
            if not matches_any(rel, include_patterns) or matches_any(rel, exclude_patterns):
                continue
            if not path.is_file() or is_binary(path):
                continue
            text = read_text(path)
            if lowered_searches and not any(term in text.lower() for term in lowered_searches):
                continue
            selected.append(SelectedFile(path=path, rel=rel, size=len(text.encode("utf-8")), secret_hits=secret_hit_count(text)))

    return sorted(selected, key=lambda item: item.rel)


def render_markdown(files: list[SelectedFile]) -> str:
    parts = ["# Context Bundle", ""]
    for item in files:
        parts.extend([f"## {item.rel}", "", "```", read_text(item.path), "```", ""])
    return "\n".join(parts)


def render_xml(files: list[SelectedFile]) -> str:
    parts = ["<bundle>"]
    for item in files:
        parts.append(f'<file path="{item.rel}"><![CDATA[{read_text(item.path)}]]></file>')
    parts.append("</bundle>")
    return "\n".join(parts)


def render_jsonl(files: list[SelectedFile]) -> str:
    return "\n".join(json.dumps({"path": item.rel, "content": read_text(item.path)}) for item in files)


def print_receipt(files: list[SelectedFile], total_bytes: int, *, stream) -> None:
    print(f"files={len(files)}", file=stream)
    print(f"bytes={total_bytes}", file=stream)
    print(f"secret_like_matches={sum(item.secret_hits for item in files)}", file=stream)
    for item in files[:50]:
        print(f"{item.size}\t{item.rel}", file=stream)


def main() -> int:
    args = parse_args()
    root = Path(args.root).expanduser().resolve()
    if not root.is_dir():
        print(f"root is not a directory: {root}", file=sys.stderr)
        return 2

    files = discover(root, args.include, args.exclude, args.search)
    total_bytes = sum(item.size for item in files)
    if args.max_bytes and total_bytes > args.max_bytes:
        print_receipt(files, total_bytes, stream=sys.stderr)
        print(f"over max bytes: {total_bytes} > {args.max_bytes}", file=sys.stderr)
        return 4
    if not files:
        print("no files selected", file=sys.stderr)
        return 3
    if args.preview:
        print_receipt(files, total_bytes, stream=sys.stdout)
        return 0

    renderers = {
        "markdown": render_markdown,
        "xml": render_xml,
        "jsonl": render_jsonl,
    }
    output = renderers[args.format](files)
    if args.output:
        Path(args.output).expanduser().write_text(output, encoding="utf-8")
        print_receipt(files, total_bytes, stream=sys.stderr)
    else:
        print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
