from __future__ import annotations

import re

import pytest

import click
import click.types


def test_regex_public_api_and_name():
    assert click.Regex is click.types.Regex
    assert issubclass(click.Regex, click.ParamType)
    assert click.Regex.name == "regex"

    param_type = click.Regex(r"\d+")
    assert param_type.name == "regex"
    assert param_type(None) is None


def test_regex_init_pattern_and_flags():
    case_sensitive = click.Regex(r"abc")
    assert case_sensitive.convert("abc", None, None) == "abc"
    with pytest.raises(click.BadParameter):
        case_sensitive.convert("ABC", None, None)

    case_insensitive = click.Regex(r"abc", flags=re.IGNORECASE)
    assert case_insensitive.convert("ABC", None, None) == "ABC"

    compiled = re.compile(r"[a-z]+", re.IGNORECASE)
    from_compiled = click.Regex(compiled)
    assert from_compiled.convert("AbC", None, None) == "AbC"


@pytest.mark.parametrize(
    ("pattern", "flags"),
    [
        (re.compile(r"a"), re.IGNORECASE),
        (re.compile(r"a", re.IGNORECASE), re.IGNORECASE),
        (re.compile(r"a"), 1),
    ],
)
def test_regex_init_compiled_pattern_with_nonzero_flags_raises(pattern, flags):
    with pytest.raises(ValueError):
        click.Regex(pattern, flags=flags)


@pytest.mark.parametrize("bad_pattern", ["[unclosed", "(?P<bad", "*invalid"])
def test_regex_init_invalid_pattern_propagates_re_error(bad_pattern):
    with pytest.raises(re.error):
        click.Regex(bad_pattern)


@pytest.mark.parametrize(
    ("pattern", "group"),
    [
        (r"\d+", None),
        (r"\d+", 0),
        (r"(a)(b)", 0),
        (r"(a)(b)", 1),
        (r"(a)(b)", 2),
        (r"(?P<first>a)(?P<second>b)", "second"),
        (re.compile(r"(?P<id>\d+)"), "id"),
        (re.compile(r"(\d+)"), 1),
    ],
)
def test_regex_init_valid_group(pattern, group):
    param_type = click.Regex(pattern, group=group)
    assert param_type.name == "regex"


@pytest.mark.parametrize(
    ("pattern", "group"),
    [
        (r"(a)", -1),
        (r"abc", 1),
        (r"(a)", 2),
        (r"abc", "missing"),
        (r"(?P<present>a)", "missing"),
        (re.compile(r"(?P<present>a)"), "missing"),
        (re.compile(r"(a)"), 2),
    ],
)
def test_regex_init_invalid_group_raises(pattern, group):
    with pytest.raises(ValueError):
        click.Regex(pattern, group=group)


def test_regex_to_info_dict():
    default_type = click.Regex(r"\d+")
    assert default_type.to_info_dict() == {
        "param_type": "Regex",
        "name": "regex",
        "pattern": r"\d+",
        "flags": re.compile(r"\d+").flags,
        "fullmatch": True,
        "group": None,
    }

    flags = re.IGNORECASE | re.MULTILINE
    custom_type = click.Regex(
        r"(\w+)",
        flags=flags,
        fullmatch=False,
        group=1,
        error_message="invalid {value}",
    )
    assert custom_type.to_info_dict() == {
        "param_type": "Regex",
        "name": "regex",
        "pattern": r"(\w+)",
        "flags": re.compile(r"(\w+)", flags).flags,
        "fullmatch": False,
        "group": 1,
    }

    compiled = re.compile(r"(?P<word>\w+)", re.IGNORECASE)
    compiled_type = click.Regex(compiled, fullmatch=False, group="word")
    assert compiled_type.to_info_dict() == {
        "param_type": "Regex",
        "name": "regex",
        "pattern": compiled.pattern,
        "flags": compiled.flags,
        "fullmatch": False,
        "group": "word",
    }

    cmd = click.Command("cli", params=[click.Option(["--word"], type=compiled_type)])
    with click.Context(cmd) as ctx:
        info = cmd.to_info_dict(ctx)
    assert info["params"][0]["type"] == compiled_type.to_info_dict()


@pytest.mark.parametrize("bad_value", [123, 1.5, b"123", ["123"], True, None])
def test_regex_convert_rejects_non_str(bad_value):
    param_type = click.Regex(r".*")
    with pytest.raises(click.BadParameter):
        param_type.convert(bad_value, None, None)


def test_regex_convert_fullmatch_vs_search():
    pattern = r"\d+"
    fullmatch_type = click.Regex(pattern)
    assert fullmatch_type.convert("123", None, None) == "123"

    for bad_value in ("123abc", "abc123", ""):
        with pytest.raises(click.BadParameter) as exc_info:
            fullmatch_type.convert(bad_value, None, None)
        assert (
            exc_info.value.message
            == f"{bad_value!r} does not match pattern {pattern!r}."
        )

    search_type = click.Regex(pattern, fullmatch=False)
    assert search_type.convert("abc123def", None, None) == "123"

    param = click.Option(["--num"])
    ctx = click.Context(click.Command("cli"))
    with pytest.raises(click.BadParameter) as exc_info:
        search_type.convert("abcdef", param, ctx)
    assert exc_info.value.message == f"{'abcdef'!r} does not match pattern {pattern!r}."
    assert exc_info.value.param is param
    assert exc_info.value.ctx is ctx


def test_regex_convert_custom_error_message():
    param_type = click.Regex(
        r"\d{2}",
        error_message="Value {value!r} does not match /{pattern}/",
    )
    with pytest.raises(click.BadParameter) as exc_info:
        param_type.convert("abc", None, None)
    assert exc_info.value.message == r"Value 'abc' does not match /\d{2}/"

    static_msg_type = click.Regex(r"\d+", error_message="Digits only.")
    with pytest.raises(click.BadParameter) as exc_info:
        static_msg_type.convert("abc", None, None)
    assert exc_info.value.message == "Digits only."


def test_regex_convert_capture_groups():
    full_no_group = click.Regex(r"v(\d+)\.(\d+)")
    assert full_no_group.convert("v1.2", None, None) == "v1.2"

    search_no_group = click.Regex(r"id=(\d+)", fullmatch=False)
    assert search_no_group.convert("user id=42 ok", None, None) == "id=42"

    group_zero = click.Regex(r"id=(\d+)", fullmatch=False, group=0)
    assert group_zero.convert("user id=42 ok", None, None) == "id=42"

    group_one = click.Regex(r"v(\d+)\.(\d+)", group=1)
    assert group_one.convert("v1.2", None, None) == "1"

    group_two = click.Regex(r"v(\d+)\.(\d+)", group=2)
    assert group_two.convert("v1.2", None, None) == "2"

    named_group = click.Regex(r"v(?P<major>\d+)\.(?P<minor>\d+)", group="minor")
    assert named_group.convert("v1.2", None, None) == "2"

    empty_capture = click.Regex(r"key=(.*)", group=1)
    assert empty_capture.convert("key=", None, None) == ""

    optional_int_group = click.Regex(r"foo(?:-(bar))?", group=1)
    assert optional_int_group.convert("foo-bar", None, None) == "bar"
    with pytest.raises(click.BadParameter):
        optional_int_group.convert("foo", None, None)

    optional_named_group = click.Regex(r"foo(?:-(?P<tag>bar))?", group="tag")
    assert optional_named_group.convert("foo-bar", None, None) == "bar"
    with pytest.raises(click.BadParameter):
        optional_named_group.convert("foo", None, None)


def test_regex_cli_integration(runner):
    ver_pattern = r"v(\d+\.\d+)"

    @click.command()
    @click.option("--ver", type=click.Regex(ver_pattern, group=1), default=None)
    @click.option(
        "--code",
        type=click.Regex(
            r"[A-Z]{3}",
            error_message="Bad code {value!r} for {pattern}.",
        ),
        default=None,
    )
    @click.option("--tag", type=click.Regex(r"pkg(?:-(?P<tag>\w+))?", group="tag"))
    @click.argument("user", type=click.Regex(r"user_(?P<id>\d+)", group="id"))
    def cli(ver, code, tag, user):
        click.echo(f"ver={ver}|code={code}|tag={tag}|user={user}")

    result = runner.invoke(cli, ["--ver", "v2.5", "--code", "ABC", "user_42"])
    assert result.exit_code == 0
    assert result.output == "ver=2.5|code=ABC|tag=None|user=42\n"

    result = runner.invoke(cli, ["--ver", "2.5", "user_42"])
    assert result.exit_code == 2
    expected_err = (
        "Error: Invalid value for '--ver': "
        f"{'2.5'!r} does not match pattern {ver_pattern!r}."
    )
    assert expected_err in result.output

    result = runner.invoke(cli, ["--code", "xyz", "user_42"])
    assert result.exit_code == 2
    assert (
        "Error: Invalid value for '--code': Bad code 'xyz' for [A-Z]{3}."
        in result.output
    )

    result = runner.invoke(cli, ["--tag", "pkg", "user_42"])
    assert result.exit_code == 2
    assert "Error: Invalid value for '--tag':" in result.output
