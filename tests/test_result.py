import pytest

import parse


def test_full_span_includes_literals_and_padding():
    text = "xx ID [  7] ++"
    result = parse.search("ID [{number:>3d}]", text)
    assert result.full_span == (3, 11)
    assert text[slice(*result.full_span)] == "ID [  7]"
    assert result.spans == {"number": (9, 10)}
    assert result["number"] == 7


def test_full_span_without_fields():
    result = parse.parse("done", "done")
    assert result.full_span == (0, 4)
    assert result.spans == {}


def test_full_span_after_deferred_evaluation():
    matches = parse.findall("item {};", "item 3;item 42;", evaluate_result=False)
    assert [m.evaluate_result().full_span for m in matches] == [(0, 7), (7, 15)]


def test_fixed_access():
    r = parse.Result((1, 2), {}, None)
    assert r.full_span is None
    assert r[0] == 1
    assert r[1] == 2
    with pytest.raises(IndexError):
        r[2]
    with pytest.raises(KeyError):
        r["spam"]


def test_slice_access():
    r = parse.Result((1, 2, 3, 4), {}, None)
    assert r[1:3] == (2, 3)
    assert r[-5:5] == (1, 2, 3, 4)
    assert r[:4:2] == (1, 3)
    assert r[::-2] == (4, 2)
    assert r[5:10] == ()


def test_named_access():
    r = parse.Result((), {"spam": "ham"}, None)
    assert r["spam"] == "ham"
    with pytest.raises(KeyError):
        r["ham"]
    with pytest.raises(IndexError):
        r[0]


def test_contains():
    r = parse.Result(("cat",), {"spam": "ham"}, None)
    assert "spam" in r
    assert "cat" not in r
    assert "ham" not in r
