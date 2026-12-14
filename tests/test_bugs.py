import pickle
import sys
from copy import deepcopy
from datetime import date
from datetime import datetime
from datetime import time

import pytest

import parse


def test_tz_compare_to_None():
    utc = parse.FixedTzOffset(0, "UTC")
    assert utc is not None
    assert utc != "spam"


def test_named_date_issue7():
    r = parse.parse("on {date:ti}", "on 2012-09-17")
    assert r["date"] == datetime(2012, 9, 17, 0, 0, 0)

    # fix introduced regressions
    r = parse.parse("a {:ti} b", "a 1997-07-16T19:20 b")
    assert r[0] == datetime(1997, 7, 16, 19, 20, 0)
    r = parse.parse("a {:ti} b", "a 1997-07-16T19:20Z b")
    utc = parse.FixedTzOffset(0, "UTC")
    assert r[0] == datetime(1997, 7, 16, 19, 20, tzinfo=utc)
    r = parse.parse("a {date:ti} b", "a 1997-07-16T19:20Z b")
    assert r["date"] == datetime(1997, 7, 16, 19, 20, tzinfo=utc)


def test_dotted_type_conversion_pull_8():
    # test pull request 8 which fixes type conversion related to dotted
    # names being applied correctly
    r = parse.parse("{a.b:d}", "1")
    assert r["a.b"] == 1
    r = parse.parse("{a_b:w} {a.b:d}", "1 2")
    assert r["a_b"] == "1"
    assert r["a.b"] == 2


def test_pm_overflow_issue16():
    r = parse.parse("Meet at {:tg}", "Meet at 1/2/2011 12:45 PM")
    assert r[0] == datetime(2011, 2, 1, 12, 45)


def test_pm_handling_issue57():
    r = parse.parse("Meet at {:tg}", "Meet at 1/2/2011 12:15 PM")
    assert r[0] == datetime(2011, 2, 1, 12, 15)
    r = parse.parse("Meet at {:tg}", "Meet at 1/2/2011 12:15 AM")
    assert r[0] == datetime(2011, 2, 1, 0, 15)


def test_user_type_with_group_count_issue60():
    @parse.with_pattern(r"((\w+))", regex_group_count=2)
    def parse_word_and_covert_to_uppercase(text):
        return text.strip().upper()

    @parse.with_pattern(r"\d+")
    def parse_number(text):
        return int(text)

    # -- CASE: Use named (OK)
    type_map = {"Name": parse_word_and_covert_to_uppercase, "Number": parse_number}
    r = parse.parse(
        "Hello {name:Name} {number:Number}", "Hello Alice 42", extra_types=type_map
    )
    assert r.named == {"name": "ALICE", "number": 42}

    # -- CASE: Use unnamed/fixed (problematic)
    r = parse.parse("Hello {:Name} {:Number}", "Hello Alice 42", extra_types=type_map)
    assert r[0] == "ALICE"
    assert r[1] == 42


def test_unmatched_brace_doesnt_match():
    r = parse.parse("{who.txt", "hello")
    assert r is None


def test_pickling_bug_110():
    p = parse.compile("{a:d}")
    # prior to the fix, this would raise an AttributeError
    pickle.dumps(p)


@pytest.mark.parametrize("protocol", [None] + list(range(pickle.HIGHEST_PROTOCOL + 1)))
@pytest.mark.parametrize(
    "format, string",
    [
        ("{:ti}", "2026-11-02T10:30:00Z"),
        ("{:ti}", "2026-11-02T10:30:00.501902+08:00"),
        ("{:ti}", "2026-11-02T10:30:00-05:30"),
        ("{:ti}", "2026-11-02T10:30:00+00:00"),
        ("{:tt}", "10:30 +0800"),
        ("{:tt}", "10:30:00.123456 -0530"),
        ("{:ti}", "2026-11-02T10:30:00"),
        ("{:tt}", "10:30"),
        pytest.param(
            "{:%Y-%m-%dT%H:%M:%S%z}",
            "2026-11-02T10:30:00+08:00",
            marks=pytest.mark.skipif(
                sys.version_info[0] < 3, reason="Python 3+ required for timezone support"
            ),
        ),
    ],
)
def test_copying_datetime_results(format, string, protocol):
    result = parse.parse(format + " {label}", string + " sentinel")
    assert result is not None
    if protocol is None:
        restored = deepcopy(result)
    else:
        restored = pickle.loads(pickle.dumps(result, protocol))
    assert restored is not result
    assert restored.fixed == result.fixed
    assert restored.named == result.named
    assert restored.spans == result.spans
    assert type(restored[0]) is type(result[0])
    assert type(restored[0].tzinfo) is type(result[0].tzinfo)
    assert restored[0].utcoffset() == result[0].utcoffset()
    assert restored[0].tzname() == result[0].tzname()


def test_unused_centered_alignment_bug():
    r = parse.parse("{:^2S}", "foo")
    assert r[0] == "foo"
    r = parse.search("{:^2S}", "foo")
    assert r[0] == "foo"

    # specifically test for the case in issue #118 as well
    r = parse.parse("Column {:d}:{:^}", "Column 1: Timestep")
    assert r[0] == 1
    assert r[1] == "Timestep"


def test_unused_left_alignment_bug():
    r = parse.parse("{:<2S}", "foo")
    assert r[0] == "foo"
    r = parse.search("{:<2S}", "foo")
    assert r[0] == "foo"


def test_match_trailing_newline():
    r = parse.parse("{}", "test\n")
    assert r[0] == "test\n"


def test_case_insensitive_month_names():
    # matching is case-insensitive by default, so a month name may arrive in
    # any case and the conversion must not be case-sensitive
    cases = [
        ("{:tg}", "1/jul/2011", datetime(2011, 7, 1)),
        ("{:tg}", "1/jULy/2011 13:05", datetime(2011, 7, 1, 13, 5)),
        ("{:ta}", "JUL/16/2011", datetime(2011, 7, 16)),
        ("{:te}", "Mon, 16 jul 1997 19:20 +0200", datetime(1997, 7, 16, 19, 20)),
        ("{:th}", "16/JUL/1997:19:20 +0000", datetime(1997, 7, 16, 19, 20)),
        ("{:tc}", "mon jul 16 19:20 1997", datetime(1997, 7, 16, 19, 20)),
    ]
    for format, string, expected in cases:
        result = parse.parse(format, string)
        assert result is not None, (format, string)
        assert result[0].replace(tzinfo=None) == expected, (format, string)

    # the ts type carries no year, so just check the month/day it resolved
    result = parse.parse("{:ts}", "jul 16 19:20:20")
    assert result is not None
    assert (result[0].month, result[0].day) == (7, 16)


def test_microsecond_precision_issue162():
    # fractional seconds that previously suffered floating-point rounding
    r = parse.parse("{:ti}", "2023-10-14T15:09:08.501902Z")
    assert r[0].microsecond == 501902

    # fewer than 6 fractional digits should be zero-padded
    r = parse.parse("{:ti}", "2023-10-14T15:09:08.1Z")
    assert r[0].microsecond == 100000

    # exactly 6 fractional digits
    r = parse.parse("{:ti}", "2023-10-14T15:09:08.123456Z")
    assert r[0].microsecond == 123456

    # more than 6 fractional digits should be truncated
    r = parse.parse("{:ti}", "2023-10-14T15:09:08.1234567Z")
    assert r[0].microsecond == 123456


def test_time_type_requires_an_actual_time():
    # the "tt" pattern marked the time itself as optional, so a field could
    # match nothing at all and convert that into a bogus time(0, 0)
    assert parse.parse("{:tt}", "") is None
    assert parse.parse("Meet at {:tt}", "Meet at ") is None
    assert parse.search("{:tt}", "there is no time here") is None

    # the phantom empty match also showed up as an endless stream of results
    phantom = [result for _, result in zip(range(5), parse.findall("{:tt}", "no time"))]
    assert phantom == []

    # the documented time forms still parse
    assert parse.parse("{:tt}", "10:21:36 PM")[0] == time(22, 21, 36)
    assert parse.parse("Meet at {:tt}", "Meet at 10:21")[0] == time(10, 21)


def test_aligned_field_does_not_backtrack_through_padding():
    # the fill runs either side of an untyped aligned field could trade
    # characters with the field, so a padded string that didn't match
    # backtracked through every split of the padding (cubic for "^")
    padding = " " * 10000
    assert parse.parse("spam {:^} spam", "spam " + padding + "x") is None
    assert parse.parse("with {:>} herring", "with " + padding + "x") is None
    assert parse.parse("{:<} world", "hello" + padding + "x") is None

    # the padding is still stripped when the string matches
    string = "spam " + padding + "lovely" + padding + " spam"
    assert parse.parse("spam {:^} spam", string)[0] == "lovely"


def test_signed_nan_and_inf_exponent_types():
    for type in "eEgG":
        for value in (float("nan"), float("inf"), float("-inf")):
            for sign in "+- ":
                string = format(value, sign + type)
                result = parse.parse("{:" + type + "}", string)
                assert result is not None, string
                assert str(result[0]) == str(value)
    assert parse.parse("{:e}", "--inf") is None


def test_n_type_rejects_non_ascii_digits():
    # \d also matched digits outside 0-9, which int_convert then threw away,
    # so "1,000" written with fullwidth zeros came back as 1
    assert parse.parse("{:n}", u"1,\uff10\uff10\uff10") is None
    assert parse.parse("{:n}", u"1\u0660\u0660") is None
    assert parse.parse("{:n}", u"\uff11\uff10\uff10") is None
    assert parse.search("total {:n} items", u"total 1,\uff10\uff10\uff10 items") is None
    assert parse.parse("{:n}", "1,000")[0] == 1000


def test_d_type_space_sign_with_base_prefix():
    # a leading space sign hid the 0b/0o/0x prefix from base detection, so
    # " 0x1f" was read as decimal with the x dropped and came back as 1
    for value in (5, 8, 31):
        for type in "box":
            string = format(value, " #" + type)
            assert parse.parse("{:d}", string)[0] == value, string
    assert parse.parse("a {:d} b", "a  0x1F b")[0] == 0x1F
    assert parse.parse("{:d}", " 12")[0] == 12


def test_datetime_format_literal_text_is_escaped():
    # the text around the strptime directives went into the pattern as it was
    # written, so the separators in "%d.%m.%Y" matched any character at all
    # and the mismatch only surfaced from inside strptime
    assert parse.parse("{:%d.%m.%Y}", "01x02x2023") is None
    assert parse.parse("{:%Y.%m.%d}", "2023\n01\n02") is None
    assert parse.parse("{:%H:%M:%S.%f}", "10:00:00x123") is None

    # a decoy of that shape no longer hides the date behind it
    text = "shipped 1x2x2023 and 01.02.2023"
    assert parse.search("{:%d.%m.%Y}", text)[0] == date(2023, 2, 1)

    # separators that are regex operators are matched literally too
    assert parse.parse("{:%d*%m*%Y}", "01*02*2023")[0] == date(2023, 2, 1)
    assert parse.parse("{:%d.%m.%Y}", "01.02.2023")[0] == date(2023, 2, 1)


def test_datetime_format_double_percent():
    # "%%" is one literal "%" to strptime, but the scan used to miss the pair:
    # the second "%" was read as the start of the next directive
    assert parse.parse("{:%d%% %m.%Y}", "05% 06.2023")[0] == date(2023, 6, 5)
    assert datetime.strptime("05% 06.2023", "%d%% %m.%Y").date() == date(2023, 6, 5)

    # and in "%%d" the day directive was found at the second character, where
    # strptime reads a literal "%d"
    assert parse.parse("{:%%d %Y}", "%d 2023")[0] == date(2023, 1, 1)
    assert parse.parse("{:%%d %Y}", "%5 2023") is None

    # a literal percent is not a directive, so a spec holding nothing else is
    # still not a datetime format
    with pytest.raises(ValueError):
        parse.parse("{:%%}", "%")

    # including one where a directive is only there as part of the pair: the
    # "%Y" in "%%Y" is a literal percent followed by a literal "Y"
    for spec in ("{:%%Y}", "{:%%d}", "{:%%S}"):
        with pytest.raises(ValueError):
            parse.parse(spec, "%Y")

    # but a real directive next to a pair is still recognised
    assert parse.parse("{:%%Y %Y}", "%Y 2023")[0] == date(2023, 1, 1)
