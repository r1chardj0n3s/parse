import pytest

import parse


def test_fixed_access():
    r = parse.Result((1, 2), {}, None)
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


def test_named_and_mixed_fields_with_internal_groups():
    @parse.with_pattern(r"([a-z]+)-(\d+)", regex_group_count=2)
    def split_label(value):
        name, number = value.split("-")
        return name, int(number)

    parser = parse.compile("{host:Label} {:Label} {:d}", {"Label": split_label})
    result = parser.parse("gpu-1 task-42 30", evaluate_result=False).evaluate_result()
    assert result.named == {"host": ("gpu", 1)}
    assert result.fixed == (("task", 42), 30)
    assert result.spans == {"host": (0, 5), 0: (6, 13), 1: (14, 16)}

    parser = parse.compile("{host:Label} {task:Label} {duration:d}", {"Label": split_label})
    result = parser.parse("gpu-1 task-42 30")
    assert result.named == {"host": ("gpu", 1), "task": ("task", 42), "duration": 30}
    assert result.fixed == ()
    assert result.spans == {"host": (0, 5), "task": (6, 13), "duration": (14, 16)}
