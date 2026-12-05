import pytest

import click




def test_write_table_empty_and_headers_only():
    for rows, headers in [
        ([], None),
        (iter([]), None),
        ([], []),
        ([], ()),
    ]:
        formatter = click.HelpFormatter()
        formatter.write_table(rows, headers=headers)
        assert formatter.getvalue() == ""

    formatter_existing = click.HelpFormatter()
    formatter_existing.write("before\n")
    formatter_existing.write_table([], headers=())
    assert formatter_existing.getvalue() == "before\n"

    formatter_headers_only = click.HelpFormatter()
    formatter_headers_only.write_table([], headers=["Col A", "Col B"])
    assert formatter_headers_only.getvalue() == (
        "Col A  Col B\n"
        "-----  -----\n"
    )


def test_write_table_generator_and_shorter_rows_padded():
    formatter = click.HelpFormatter()
    rows = (row for row in [["a", "b", "c"], ["1"], ["x", "yy"]])
    formatter.write_table(rows)
    assert formatter.getvalue() == (
        "a  b   c\n"
        "1\n"
        "x  yy\n"
    )

    formatter_with_headers = click.HelpFormatter()
    formatter_with_headers.write_table(
        (row for row in [("a",), ("", "b")]),
        headers=("Col1", "Col2", "Col3"),
    )
    assert formatter_with_headers.getvalue() == (
        "Col1  Col2  Col3\n"
        "----  ----  ----\n"
        "a\n"
        "      b\n"
    )

    formatter_zero_col = click.HelpFormatter()
    formatter_zero_col.write_table([["1", ""]], headers=["A", ""])
    assert formatter_zero_col.getvalue() == (
        "A\n"
        "-\n"
        "1\n"
    )


@pytest.mark.parametrize(
    ("rows", "kwargs"),
    [
        ([["a", "b"]], {"col_spacing": 0}),
        ([["a", "b"]], {"col_spacing": -1}),
        ([], {"col_spacing": 0}),
        ([["a", "b"]], {"align": ["left", "justify"]}),
        ([["a"]], {"align": ["top"]}),
        ([["a"]], {"align": ["LEFT"]}),
        ([["a"]], {"align": [""]}),
        ([], {"align": ["invalid"]}),
        ([["1", "2", "3"]], {"headers": ["A", "B"]}),
        ([["1", "2"]], {"headers": []}),
        ([["1", "2", "3"]], {"align": ["left", "right"]}),
        ([["1", "2"]], {"align": ["left", "right", "center"]}),
        ([["1"]], {"align": []}),
        ([], {"headers": ["A", "B"], "align": ["left"]}),
        ([["1", "2"]], {"headers": ["A", "B", "C"], "align": ["left", "right"]}),
    ],
)
def test_write_table_validation_errors(rows, kwargs):
    formatter = click.HelpFormatter()
    with pytest.raises(ValueError):
        formatter.write_table(rows, **kwargs)


def test_write_table_alignment_and_col_spacing():
    formatter_spacing = click.HelpFormatter()
    formatter_spacing.write_table([["aa", "b"], ["c", "dd"]], col_spacing=1)
    assert formatter_spacing.getvalue() == (
        "aa b\n"
        "c  dd\n"
    )

    formatter_aligned = click.HelpFormatter()
    formatter_aligned.write_table(
        [["alpha", "7", "ok"], ["b", "1234", "done"]],
        headers=["Key", "Count", "Status"],
        align=("left", "right", "center"),
    )
    assert formatter_aligned.getvalue() == (
        "Key    Count  Status\n"
        "-----  -----  ------\n"
        "alpha      7    ok\n"
        "b       1234   done\n"
    )

    formatter_center_mid = click.HelpFormatter()
    formatter_center_mid.write_table(
        [["hi", "1"], ["longer", "2"]],
        headers=["Mode", "Val"],
        align=["center", "left"],
    )
    assert formatter_center_mid.getvalue() == (
        " Mode   Val\n"
        "------  ---\n"
        "  hi    1\n"
        "longer  2\n"
    )


def test_write_table_ansi_visible_width():
    hdr_status = click.style("Status", bold=True)
    ok = click.style("ok", fg="green")
    fail = click.style("fail", fg="red", bold=True)
    code_200 = click.style("200", fg="cyan")

    formatter = click.HelpFormatter()
    formatter.write_table(
        [["api", ok, code_200], ["worker", fail, "5000"]],
        headers=["Service", hdr_status, "Code"],
        align=["left", "center", "right"],
    )
    rendered = formatter.getvalue()
    assert rendered == (
        f"Service  {hdr_status}  Code\n"
        "-------  ------  ----\n"
        f"api        {ok}     {code_200}\n"
        f"worker    {fail}   5000\n"
    )
    assert click.unstyle(rendered) == (
        "Service  Status  Code\n"
        "-------  ------  ----\n"
        "api        ok     200\n"
        "worker    fail   5000\n"
    )

    formatter_trailing_ansi = click.HelpFormatter()
    formatter_trailing_ansi.write_table([[ok], ["longer"]])
    assert formatter_trailing_ansi.getvalue() == f"{ok}\nlonger\n"


@pytest.mark.parametrize(
    ("header_underline", "expected_lines"),
    [
        ("=", ["A  BB", "=  ==", "1  2"]),
        ("*+-", ["A  BB", "*  **", "1  2"]),
        ("", ["A  BB", "1  2"]),
        (None, ["A  BB", "1  2"]),
    ],
)
def test_write_table_header_underline_options(header_underline, expected_lines):
    formatter = click.HelpFormatter()
    formatter.write_table(
        [["1", "2"]],
        headers=["A", "BB"],
        header_underline=header_underline,
    )
    assert formatter.getvalue().splitlines() == expected_lines

    formatter_no_headers = click.HelpFormatter()
    formatter_no_headers.write_table(
        [["1", "2"]],
        headers=None,
        header_underline="=",
    )
    assert formatter_no_headers.getvalue() == "1  2\n"


def test_write_table_respects_current_indent_and_section():
    formatter = click.HelpFormatter(indent_increment=2)
    with formatter.indentation():
        with formatter.indentation():
            formatter.write_table([["a", "1"], ["bb", "22"]], headers=["K", "V"])

    assert formatter.getvalue() == (
        "    K   V\n"
        "    --  --\n"
        "    a   1\n"
        "    bb  22\n"
    )

    section_formatter = click.HelpFormatter()
    with section_formatter.section("Summary"):
        section_formatter.write_table(
            [["ok", "3"], ["warn", "12"]],
            headers=["State", "Count"],
            align=["left", "right"],
        )

    assert section_formatter.getvalue() == (
        "Summary:\n"
        "  State  Count\n"
        "  -----  -----\n"
        "  ok         3\n"
        "  warn      12\n"
    )


