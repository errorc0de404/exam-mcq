"""PDF → 쪽 표시 텍스트 (=== p.N ===). 용어 대조(check_items --source)와 출처 쪽수에 쓴다.

사용: python scripts/extract_text.py 자료.pdf --out source.txt
"""

from __future__ import annotations

import argparse
import sys


def extract(path: str) -> str:
    try:
        import fitz  # PyMuPDF

        with fitz.open(path) as d:
            pages = [p.get_text() for p in d]
    except ImportError:
        try:
            import pypdf
        except ImportError:
            raise RuntimeError("PDF 라이브러리가 없음: `pip install pymupdf` 또는 `pip install pypdf` 후 다시 실행") from None
        pages = [p.extract_text() or "" for p in pypdf.PdfReader(path).pages]
    return "".join(f"\n=== p.{i} ===\n{t}" for i, t in enumerate(pages, 1))


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="PDF 텍스트 추출")
    ap.add_argument("pdf")
    ap.add_argument("--out", default="source.txt")
    args = ap.parse_args(argv)
    try:
        text = extract(args.pdf)
    except RuntimeError as e:
        print(f"[오류] {e}", file=sys.stderr)
        return 2
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(text)
    n = text.count("=== p.")
    print(f"{args.out}: {n}쪽, {len(text)}자" + (" — 글자가 거의 없음(스캔본?): 쪽 이미지를 직접 읽을 것" if len(text) < n * 50 else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
