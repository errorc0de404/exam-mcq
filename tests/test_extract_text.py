import sys

import fitz
import pytest

import extract_text


def make_pdf(path):
    d = fitz.open()
    for t in ("Dexamethasone suppression test", "Spironolactone blocks MR"):
        d.new_page().insert_text((72, 72), t)
    d.save(path)


def test_extract_pages(tmp_path):
    p = tmp_path / "a.pdf"
    make_pdf(str(p))
    out = extract_text.extract(str(p))
    assert "=== p.1 ===" in out and "=== p.2 ===" in out
    assert out.index("Dexamethasone") < out.index("=== p.2 ===") < out.index("Spironolactone")


def test_extract_pypdf_fallback(tmp_path, monkeypatch):
    p = tmp_path / "a.pdf"
    make_pdf(str(p))
    monkeypatch.setitem(sys.modules, "fitz", None)
    out = extract_text.extract(str(p))
    assert "=== p.2 ===" in out and "Spironolactone" in out


def test_extract_no_library(tmp_path, monkeypatch):
    p = tmp_path / "a.pdf"
    make_pdf(str(p))
    monkeypatch.setitem(sys.modules, "fitz", None)
    monkeypatch.setitem(sys.modules, "pypdf", None)
    with pytest.raises(RuntimeError, match="PDF 라이브러리"):
        extract_text.extract(str(p))
