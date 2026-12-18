import pytest

import parse


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("1e5", 1e5),
        ("1e-10", 1e-10),
        ("1E5", 1e5),
        ("-2e+3", -2e3),
        ("+1e5", 1e5),
        ("12e0", 12.0),
        ("1.5e5", 1.5e5),
        ("1.1e-10", 1.1e-10),
    ],
)
def test_exponent_without_decimal_point(text, expected):
    result = parse.parse("{:e}", text)
    assert result is not None
    assert result[0] == expected


def test_plain_integer_is_not_an_exponent_number():
    assert parse.parse("{:e}", "15") is None
