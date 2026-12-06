import pytest

from common import LETTERS, combo_sort_key, format_combo, key_violations, parse_combo, text_len


def test_parse_format_roundtrip():
    assert parse_combo("ㄱ, ㄷ") == frozenset({"ㄱ", "ㄷ"})
    assert parse_combo("ㄱ,ㄴ,ㄷ,ㄹ") == frozenset(LETTERS)
    assert format_combo(frozenset({"ㄷ", "ㄱ"})) == "ㄱ, ㄷ"
    with pytest.raises(ValueError):
        parse_combo("ㄱ, ㅁ")
    with pytest.raises(ValueError):
        parse_combo("")


def test_combo_sort_key_orders_by_size_then_letters():
    combos = [frozenset(s) for s in (["ㄴ", "ㄷ"], ["ㄹ"], ["ㄱ", "ㄷ"], ["ㄱ"], list(LETTERS))]
    ordered = [format_combo(c) for c in sorted(combos, key=combo_sort_key)]
    assert ordered == ["ㄱ", "ㄹ", "ㄱ, ㄷ", "ㄴ, ㄷ", "ㄱ, ㄴ, ㄷ, ㄹ"]


def test_key_violations_clean():
    assert key_violations([1, 3, 5, 2, 4, 2, 5, 1, 3, 4]) == []


def test_key_violations_run():
    assert any("연속" in v for v in key_violations([2, 2, 2, 1, 3, 4, 5, 1, 4, 5]))


def test_key_violations_sequential():
    assert any("순차" in v for v in key_violations([1, 2, 3, 4, 5, 3, 1, 5, 2, 4]))
    assert any("순차" in v for v in key_violations([5, 4, 3, 2, 1, 3, 5, 1, 2, 4]))


def test_key_violations_periodic():
    assert any("반복" in v for v in key_violations([1, 4, 1, 4, 1, 4, 2, 3, 5, 3]))
    assert any("반복" in v for v in key_violations([1, 2, 3, 1, 2, 3, 4, 5, 5, 4]))


def test_key_violations_imbalance():
    assert any("편중" in v for v in key_violations([1, 1, 3, 1, 4, 1, 5, 1, 2, 3]))


def test_text_len_ignores_spaces():
    assert text_len("β 차단제 는") == 5
    assert text_len(" a\tb\nc ") == 3
