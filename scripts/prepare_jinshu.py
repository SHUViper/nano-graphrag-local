#!/usr/bin/env python
"""Prepare a cleaned UTF-8 text corpus from the raw Jinshu text file."""

from __future__ import annotations

import argparse
import re
from pathlib import Path


DEFAULT_INPUT = Path("data/private/jinshu.txt")
DEFAULT_OUTPUT = Path("data/private/jinshu_clean.txt")


def read_text_auto(path: Path) -> str:
    errors: list[str] = []
    for encoding in ("utf-8-sig", "utf-8", "utf-16", "gb18030"):
        try:
            return path.read_text(encoding=encoding)
        except UnicodeError as exc:
            errors.append(f"{encoding}: {exc}")
    raise UnicodeError(f"Cannot decode {path}. Tried: {' | '.join(errors)}")


def find_body_start(text: str) -> int:
    markers = [
        "\n晋  书\n帝纪第一",
        "\n晋 书\n帝纪第一",
        "\n晋书\n帝纪第一",
    ]
    for marker in markers:
        index = text.find(marker)
        if index >= 0:
            return index + 1

    fallback = text.find("宣皇帝讳懿")
    if fallback >= 0:
        return fallback
    return 0


def clean_jinshu_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text[find_body_start(text) :]
    cleaned_lines: list[str] = []
    for line in text.split("\n"):
        line = line.replace("\u3000", " ")
        line = re.sub(r"[ \t]+", " ", line).rstrip()
        stripped = line.strip()
        if not stripped:
            continue
        if line.startswith(" ") and len(stripped) <= 20:
            cleaned_lines.append(f" {stripped}")
        else:
            cleaned_lines.append(stripped)

    cleaned = "\n".join(cleaned_lines)
    cleaned = re.sub(r"^晋\s+书$", "晋 书", cleaned, flags=re.MULTILINE)
    return cleaned + "\n"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Clean raw Jinshu text for GraphRAG.")
    parser.add_argument("--input", default=str(DEFAULT_INPUT), help="Raw Jinshu txt path.")
    parser.add_argument(
        "--output",
        default=str(DEFAULT_OUTPUT),
        help="Cleaned UTF-8 txt output path.",
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    input_path = Path(args.input)
    output_path = Path(args.output)

    cleaned = clean_jinshu_text(read_text_auto(input_path))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(cleaned, encoding="utf-8")

    print(f"input:  {input_path}")
    print(f"output: {output_path}")
    print(f"chars:  {len(cleaned)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
