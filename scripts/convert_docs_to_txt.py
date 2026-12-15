#!/usr/bin/env python
"""
Batch convert .docx / .pdf files into UTF-8 .txt files.

Usage examples:
  python scripts/convert_docs_to_txt.py --input ./raw_docs --output-dir ./corpus_txt --recursive
  python scripts/convert_docs_to_txt.py --input ./report.pdf --output-dir ./corpus_txt

Install (as needed):
  pip install python-docx pymupdf
  # optional fallback backends:
  pip install pdfplumber pypdf
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Callable


SUPPORTED_SUFFIXES = {".docx", ".pdf"}


def clean_text(text: str) -> str:
    """Basic text normalization for stable downstream chunking."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\x00", "")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def read_docx(path: Path) -> str:
    try:
        from docx import Document  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "Missing dependency for .docx: python-docx. Install with: pip install python-docx"
        ) from exc

    doc = Document(str(path))
    paragraphs = [p.text for p in doc.paragraphs if p.text and p.text.strip()]
    return "\n".join(paragraphs)


def read_pdf_pymupdf(path: Path) -> str:
    try:
        import fitz  # type: ignore
    except ImportError as exc:
        raise RuntimeError("pymupdf is not installed") from exc

    chunks: list[str] = []
    with fitz.open(str(path)) as pdf:
        for page in pdf:
            txt = page.get_text("text") or ""
            if txt.strip():
                chunks.append(txt)
    return "\n\n".join(chunks)


def read_pdf_pdfplumber(path: Path) -> str:
    try:
        import pdfplumber  # type: ignore
    except ImportError as exc:
        raise RuntimeError("pdfplumber is not installed") from exc

    chunks: list[str] = []
    with pdfplumber.open(str(path)) as pdf:
        for page in pdf.pages:
            txt = page.extract_text() or ""
            if txt.strip():
                chunks.append(txt)
    return "\n\n".join(chunks)


def read_pdf_pypdf(path: Path) -> str:
    try:
        from pypdf import PdfReader  # type: ignore
    except ImportError as exc:
        raise RuntimeError("pypdf is not installed") from exc

    reader = PdfReader(str(path))
    chunks: list[str] = []
    for page in reader.pages:
        txt = page.extract_text() or ""
        if txt.strip():
            chunks.append(txt)
    return "\n\n".join(chunks)


def pick_pdf_readers(backend: str) -> list[Callable[[Path], str]]:
    if backend == "pymupdf":
        return [read_pdf_pymupdf]
    if backend == "pdfplumber":
        return [read_pdf_pdfplumber]
    if backend == "pypdf":
        return [read_pdf_pypdf]
    return [read_pdf_pymupdf, read_pdf_pdfplumber, read_pdf_pypdf]


def read_pdf(path: Path, backend: str) -> str:
    errors: list[str] = []
    for reader in pick_pdf_readers(backend):
        try:
            text = reader(path)
            if text.strip():
                return text
            errors.append(f"{reader.__name__}: extracted empty text")
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{reader.__name__}: {exc}")
    raise RuntimeError(
        "Failed to extract text from PDF. Details: " + " | ".join(errors)
    )


def read_file(path: Path, pdf_backend: str) -> str:
    suffix = path.suffix.lower()
    if suffix == ".docx":
        return read_docx(path)
    if suffix == ".pdf":
        return read_pdf(path, backend=pdf_backend)
    raise ValueError(f"Unsupported file type: {path}")


def collect_files(input_path: Path, recursive: bool) -> list[Path]:
    if input_path.is_file():
        if input_path.suffix.lower() in SUPPORTED_SUFFIXES:
            return [input_path]
        raise ValueError(f"Unsupported file type: {input_path}")

    if not input_path.is_dir():
        raise FileNotFoundError(f"Input path not found: {input_path}")

    pattern = "**/*" if recursive else "*"
    files = [
        p
        for p in input_path.glob(pattern)
        if p.is_file() and p.suffix.lower() in SUPPORTED_SUFFIXES
    ]
    return sorted(files)


def output_path_for(src: Path, input_root: Path, output_dir: Path) -> Path:
    if input_root.is_file():
        return output_dir / f"{src.stem}.txt"
    rel = src.relative_to(input_root)
    return (output_dir / rel).with_suffix(".txt")


def convert(
    input_path: Path,
    output_dir: Path,
    recursive: bool,
    pdf_backend: str,
    overwrite: bool,
) -> int:
    files = collect_files(input_path, recursive=recursive)
    if not files:
        print("No .docx/.pdf files found.")
        return 0

    print(f"Found {len(files)} files to convert.")
    ok_count = 0
    skip_count = 0
    fail_count = 0
    failed: list[tuple[Path, str]] = []

    for i, src in enumerate(files, start=1):
        dst = output_path_for(src, input_path, output_dir)
        dst.parent.mkdir(parents=True, exist_ok=True)

        if dst.exists() and not overwrite:
            skip_count += 1
            print(f"[{i}/{len(files)}] SKIP {src} -> {dst} (exists)")
            continue

        try:
            text = clean_text(read_file(src, pdf_backend=pdf_backend))
            if not text:
                raise RuntimeError(
                    "Extracted text is empty. If PDF is scanned, OCR is needed."
                )
            dst.write_text(text, encoding="utf-8")
            ok_count += 1
            print(f"[{i}/{len(files)}] OK   {src} -> {dst}")
        except Exception as exc:  # noqa: BLE001
            fail_count += 1
            failed.append((src, str(exc)))
            print(f"[{i}/{len(files)}] FAIL {src} ({exc})")

    print("\n=== Summary ===")
    print(f"converted: {ok_count}")
    print(f"skipped:   {skip_count}")
    print(f"failed:    {fail_count}")
    print(f"output:    {output_dir}")

    if failed:
        print("\nFailed files:")
        for path, err in failed:
            print(f"- {path}: {err}")
        return 1
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Batch convert .docx/.pdf files to UTF-8 .txt"
    )
    parser.add_argument(
        "--input",
        required=True,
        help="Input file or directory path",
    )
    parser.add_argument(
        "--output-dir",
        default="./corpus_txt",
        help="Output directory for txt files",
    )
    parser.add_argument(
        "--recursive",
        action="store_true",
        help="Recursively scan sub-directories when input is a directory",
    )
    parser.add_argument(
        "--pdf-backend",
        choices=["auto", "pymupdf", "pdfplumber", "pypdf"],
        default="auto",
        help="PDF parser backend; auto tries pymupdf -> pdfplumber -> pypdf",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite existing txt files",
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    input_path = Path(args.input).expanduser().resolve()
    output_dir = Path(args.output_dir).expanduser().resolve()
    return convert(
        input_path=input_path,
        output_dir=output_dir,
        recursive=args.recursive,
        pdf_backend=args.pdf_backend,
        overwrite=args.overwrite,
    )


if __name__ == "__main__":
    raise SystemExit(main())
