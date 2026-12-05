import pytest

import click


def _error_line(output: str) -> str:
    for line in output.splitlines():
        if line.startswith("Error: "):
            return line
    raise AssertionError(f"No 'Error: ' line found in output:\n{output}")


def test_option_multiple_bounds_public_attributes():
    opt_default = click.Option(["--item"], multiple=True)
    assert opt_default.min_multiple is None
    assert opt_default.max_multiple is None

    opt_non_multiple = click.Option(["--single"])
    assert opt_non_multiple.min_multiple is None
    assert opt_non_multiple.max_multiple is None

    opt_bounded = click.Option(
        ["--item"], multiple=True, min_multiple=1, max_multiple=3
    )
    assert opt_bounded.min_multiple == 1
    assert opt_bounded.max_multiple == 3

    @click.command()
    @click.option("--item", multiple=True, min_multiple=0, max_multiple=2)
    def cli(item):
        return item

    param = cli.params[0]
    assert isinstance(param, click.Option)
    assert param.min_multiple == 0
    assert param.max_multiple == 2


@pytest.mark.parametrize(
    "kwargs",
    [
        {"min_multiple": 1},
        {"max_multiple": 2},
        {"min_multiple": 0},
        {"max_multiple": 0},
        {"min_multiple": 1, "max_multiple": 2},
        {"multiple": False, "min_multiple": 1},
        {"multiple": False, "max_multiple": 1},
    ],
)
def test_option_bounds_require_multiple_true(kwargs):
    with pytest.raises(TypeError):
        click.Option(["--item"], **kwargs)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"min_multiple": -1},
        {"max_multiple": -1},
        {"min_multiple": -2, "max_multiple": -1},
        {"min_multiple": 3, "max_multiple": 2},
        {"min_multiple": 1, "max_multiple": 0},
    ],
)
def test_option_bounds_invalid_values(kwargs):
    with pytest.raises(ValueError):
        click.Option(["--item"], multiple=True, **kwargs)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"min_multiple": 0},
        {"max_multiple": 0},
        {"min_multiple": 0, "max_multiple": 0},
        {"min_multiple": 2, "max_multiple": 2},
        {"min_multiple": 2, "max_multiple": None},
        {"min_multiple": None, "max_multiple": 2},
    ],
)
def test_option_bounds_valid_edge_configurations(kwargs):
    opt = click.Option(["--item"], multiple=True, **kwargs)
    assert opt.min_multiple == kwargs.get("min_multiple")
    assert opt.max_multiple == kwargs.get("max_multiple")


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        (["-m", "a", "-m", "b"], ("a", "b")),
        (["-m", "a", "-m", "b", "-m", "c"], ("a", "b", "c")),
    ],
)
def test_cli_flag_bounds_valid(runner, args, expected):
    @click.command()
    @click.option("-m", "--message", multiple=True, min_multiple=2, max_multiple=3)
    def cli(message):
        return message

    result = runner.invoke(cli, args, standalone_mode=False)
    assert result.exception is None
    assert result.return_value == expected


@pytest.mark.parametrize(
    ("args", "expected_bound", "received_count"),
    [
        ([], 2, 0),
        (["-m", "a"], 2, 1),
        (["-m", "a", "-m", "b", "-m", "c", "-m", "d"], 3, 4),
    ],
)
def test_cli_flag_bounds_violations(runner, args, expected_bound, received_count):
    @click.command()
    @click.option("-m", "--message", multiple=True, min_multiple=2, max_multiple=3)
    def cli(message):
        return message

    result = runner.invoke(cli, args)
    assert result.exit_code == 2
    assert isinstance(result.exception, SystemExit)
    err = _error_line(result.output)
    assert err.startswith("Error: Invalid value for '-m' / '--message':")
    assert str(expected_bound) in err
    assert str(received_count) in err


def test_cli_max_multiple_zero_and_exact_bounds(runner):
    @click.command()
    @click.option("--zero", multiple=True, max_multiple=0)
    @click.option("--exact", multiple=True, min_multiple=2, max_multiple=2)
    def cli(zero, exact):
        return zero, exact

    result = runner.invoke(
        cli, ["--exact", "a", "--exact", "b"], standalone_mode=False
    )
    assert result.exception is None
    assert result.return_value == ((), ("a", "b"))

    bad_zero = runner.invoke(cli, ["--zero", "x", "--exact", "a", "--exact", "b"])
    assert bad_zero.exit_code == 2
    err_zero = _error_line(bad_zero.output)
    assert err_zero.startswith("Error: Invalid value for '--zero':")
    assert "0" in err_zero
    assert "1" in err_zero

    bad_exact_low = runner.invoke(cli, ["--exact", "a"])
    assert bad_exact_low.exit_code == 2
    err_low = _error_line(bad_exact_low.output)
    assert err_low.startswith("Error: Invalid value for '--exact':")
    assert "2" in err_low
    assert "1" in err_low

    bad_exact_high = runner.invoke(
        cli, ["--exact", "a", "--exact", "b", "--exact", "c"]
    )
    assert bad_exact_high.exit_code == 2
    err_high = _error_line(bad_exact_high.output)
    assert err_high.startswith("Error: Invalid value for '--exact':")
    assert "2" in err_high
    assert "3" in err_high


def test_cli_boolean_flag_multiple_bounds(runner):
    @click.command()
    @click.option("-f", is_flag=True, multiple=True, min_multiple=1, max_multiple=2)
    def cli(f):
        return f

    res_none = runner.invoke(cli, [])
    assert res_none.exit_code == 2
    err_none = _error_line(res_none.output)
    assert err_none.startswith("Error: Invalid value for '-f':")
    assert "1" in err_none
    assert "0" in err_none

    res_one = runner.invoke(cli, ["-f"], standalone_mode=False)
    assert res_one.exception is None
    assert res_one.return_value == (True,)

    res_two = runner.invoke(cli, ["-f", "-f"], standalone_mode=False)
    assert res_two.exception is None
    assert res_two.return_value == (True, True)

    res_three = runner.invoke(cli, ["-f", "-f", "-f"])
    assert res_three.exit_code == 2
    err_three = _error_line(res_three.output)
    assert err_three.startswith("Error: Invalid value for '-f':")
    assert "2" in err_three
    assert "3" in err_three


def test_nargs_counts_repetitions_not_elements(runner):
    @click.command()
    @click.option(
        "--pair",
        nargs=2,
        type=click.INT,
        multiple=True,
        min_multiple=1,
        max_multiple=2,
    )
    def cli(pair):
        return pair

    res_empty = runner.invoke(cli, [])
    assert res_empty.exit_code == 2
    err_empty = _error_line(res_empty.output)
    assert err_empty.startswith("Error: Invalid value for '--pair':")
    assert "1" in err_empty
    assert "0" in err_empty

    res_one = runner.invoke(cli, ["--pair", "1", "2"], standalone_mode=False)
    assert res_one.exception is None
    assert res_one.return_value == ((1, 2),)

    res_two = runner.invoke(
        cli, ["--pair", "1", "2", "--pair", "3", "4"], standalone_mode=False
    )
    assert res_two.exception is None
    assert res_two.return_value == ((1, 2), (3, 4))

    res_three = runner.invoke(
        cli, ["--pair", "1", "2", "--pair", "3", "4", "--pair", "5", "6"]
    )
    assert res_three.exit_code == 2
    err_three = _error_line(res_three.output)
    assert err_three.startswith("Error: Invalid value for '--pair':")
    assert "2" in err_three
    assert "3" in err_three


def test_envvar_bounds(runner):
    @click.command()
    @click.option(
        "--item", envvar="ITEMS", multiple=True, min_multiple=2, max_multiple=3
    )
    def cli(item):
        return item

    res_low = runner.invoke(cli, [], env={"ITEMS": "a"})
    assert res_low.exit_code == 2
    err_low = _error_line(res_low.output)
    assert err_low.startswith("Error: Invalid value for '--item':")
    assert "2" in err_low
    assert "1" in err_low

    res_empty = runner.invoke(cli, [], env={"ITEMS": ""})
    assert res_empty.exit_code == 2
    err_empty = _error_line(res_empty.output)
    assert err_empty.startswith("Error: Invalid value for '--item':")
    assert "2" in err_empty
    assert "0" in err_empty

    res_ok = runner.invoke(cli, [], env={"ITEMS": "a b"}, standalone_mode=False)
    assert res_ok.exception is None
    assert res_ok.return_value == ("a", "b")

    res_ok_max = runner.invoke(
        cli, [], env={"ITEMS": "a b c"}, standalone_mode=False
    )
    assert res_ok_max.exception is None
    assert res_ok_max.return_value == ("a", "b", "c")

    res_high = runner.invoke(cli, [], env={"ITEMS": "a b c d"})
    assert res_high.exit_code == 2
    err_high = _error_line(res_high.output)
    assert err_high.startswith("Error: Invalid value for '--item':")
    assert "3" in err_high
    assert "4" in err_high

    res_override = runner.invoke(
        cli,
        ["--item", "x", "--item", "y"],
        env={"ITEMS": "a b c d"},
        standalone_mode=False,
    )
    assert res_override.exception is None
    assert res_override.return_value == ("x", "y")

    @click.command()
    @click.option("--tag", multiple=True, min_multiple=2, max_multiple=2)
    def auto_cli(tag):
        return tag

    res_auto_bad = runner.invoke(
        auto_cli, [], auto_envvar_prefix="APP", env={"APP_TAG": "onlyone"}
    )
    assert res_auto_bad.exit_code == 2
    err_auto = _error_line(res_auto_bad.output)
    assert err_auto.startswith("Error: Invalid value for '--tag':")
    assert "2" in err_auto
    assert "1" in err_auto

    res_auto_ok = runner.invoke(
        auto_cli,
        [],
        auto_envvar_prefix="APP",
        env={"APP_TAG": "one two"},
        standalone_mode=False,
    )
    assert res_auto_ok.exception is None
    assert res_auto_ok.return_value == ("one", "two")


def test_default_map_bounds(runner):
    @click.command()
    @click.option("--item", multiple=True, min_multiple=2, max_multiple=3)
    def cli(item):
        return item

    res_empty = runner.invoke(cli, [], default_map={"item": []})
    assert res_empty.exit_code == 2
    err_empty = _error_line(res_empty.output)
    assert err_empty.startswith("Error: Invalid value for '--item':")
    assert "2" in err_empty
    assert "0" in err_empty

    res_low = runner.invoke(cli, [], default_map={"item": ["a"]})
    assert res_low.exit_code == 2
    err_low = _error_line(res_low.output)
    assert err_low.startswith("Error: Invalid value for '--item':")
    assert "2" in err_low
    assert "1" in err_low

    res_ok = runner.invoke(
        cli, [], default_map={"item": ["a", "b"]}, standalone_mode=False
    )
    assert res_ok.exception is None
    assert res_ok.return_value == ("a", "b")

    res_high = runner.invoke(cli, [], default_map={"item": ["a", "b", "c", "d"]})
    assert res_high.exit_code == 2
    err_high = _error_line(res_high.output)
    assert err_high.startswith("Error: Invalid value for '--item':")
    assert "3" in err_high
    assert "4" in err_high

    res_override = runner.invoke(
        cli,
        ["--item", "x", "--item", "y"],
        default_map={"item": ["a", "b", "c", "d"]},
        standalone_mode=False,
    )
    assert res_override.exception is None
    assert res_override.return_value == ("x", "y")


def test_default_bounds(runner):
    @click.command()
    @click.option(
        "--item", default=["a"], multiple=True, min_multiple=2, max_multiple=3
    )
    def cli_low(item):
        return item

    res_low = runner.invoke(cli_low, [])
    assert res_low.exit_code == 2
    err_low = _error_line(res_low.output)
    assert err_low.startswith("Error: Invalid value for '--item':")
    assert "2" in err_low
    assert "1" in err_low

    @click.command()
    @click.option(
        "--item",
        default=lambda: ["a", "b", "c"],
        multiple=True,
        min_multiple=1,
        max_multiple=2,
    )
    def cli_high(item):
        return item

    res_high = runner.invoke(cli_high, [])
    assert res_high.exit_code == 2
    err_high = _error_line(res_high.output)
    assert err_high.startswith("Error: Invalid value for '--item':")
    assert "2" in err_high
    assert "3" in err_high

    res_override = runner.invoke(cli_high, ["--item", "x"], standalone_mode=False)
    assert res_override.exception is None
    assert res_override.return_value == ("x",)

    @click.command()
    @click.option(
        "--item", default=("a", "b"), multiple=True, min_multiple=2, max_multiple=2
    )
    def cli_ok(item):
        return item

    res_ok = runner.invoke(cli_ok, [], standalone_mode=False)
    assert res_ok.exception is None
    assert res_ok.return_value == ("a", "b")




def test_process_value_contract_and_resilient_parsing(runner):
    opt = click.Option(["--item"], multiple=True, min_multiple=2, max_multiple=3)
    cmd = click.Command("cli", params=[opt])
    ctx = click.Context(cmd)

    with pytest.raises(click.BadParameter) as low_exc:
        opt.process_value(ctx, ("a",))
    assert not isinstance(low_exc.value, click.MissingParameter)
    assert low_exc.value.ctx is ctx
    assert low_exc.value.param is opt
    assert "2" in low_exc.value.message
    assert "1" in low_exc.value.message

    with pytest.raises(click.BadParameter) as empty_exc:
        opt.process_value(ctx, None)
    assert not isinstance(empty_exc.value, click.MissingParameter)
    assert empty_exc.value.ctx is ctx
    assert empty_exc.value.param is opt
    assert "2" in empty_exc.value.message
    assert "0" in empty_exc.value.message

    with pytest.raises(click.BadParameter) as high_exc:
        opt.process_value(ctx, ("a", "b", "c", "d"))
    assert not isinstance(high_exc.value, click.MissingParameter)
    assert high_exc.value.ctx is ctx
    assert high_exc.value.param is opt
    assert "3" in high_exc.value.message
    assert "4" in high_exc.value.message

    req_opt = click.Option(
        ["--item"], multiple=True, required=True, min_multiple=2, max_multiple=3
    )
    with pytest.raises(click.MissingParameter):
        req_opt.process_value(ctx, ())
    with pytest.raises(click.MissingParameter):
        req_opt.process_value(ctx, None)

    # Resilient parsing skips bounds checks in Option.process_value.
    resilient_ctx = click.Context(cmd, resilient_parsing=True)
    assert opt.process_value(resilient_ctx, ("a",)) == ("a",)
    assert opt.process_value(resilient_ctx, ("a", "b", "c", "d")) == (
        "a",
        "b",
        "c",
        "d",
    )
    assert opt.process_value(resilient_ctx, ()) == ()

    parsed_ctx = cmd.make_context("cli", ["--item", "a"], resilient_parsing=True)
    assert parsed_ctx.params["item"] == ("a",)

    # Help output works even when default violates bounds.
    @click.command()
    @click.option("--item", default=["a"], multiple=True, min_multiple=2)
    def help_cmd(item):
        return item

    help_result = runner.invoke(help_cmd, ["--help"])
    assert help_result.exit_code == 0
    assert "--item" in help_result.output


def test_type_cast_and_callback_ordering(runner):
    calls = []

    def transform(ctx, param, value):
        calls.append(value)
        return "|".join(str(v) for v in value)

    @click.command()
    @click.option(
        "--num",
        type=click.INT,
        multiple=True,
        min_multiple=2,
        max_multiple=2,
        callback=transform,
    )
    def cli(num):
        return num

    # Type casting fails before bounds check when an element cannot be converted.
    bad_type = runner.invoke(cli, ["--num", "not-an-int"])
    assert bad_type.exit_code == 2
    assert "'not-an-int' is not a valid integer." in bad_type.output
    assert calls == []

    # Bounds violation happens before callback is invoked.
    bad_count = runner.invoke(cli, ["--num", "1"])
    assert bad_count.exit_code == 2
    err_count = _error_line(bad_count.output)
    assert err_count.startswith("Error: Invalid value for '--num':")
    assert "2" in err_count
    assert "1" in err_count
    assert calls == []

    # Valid count invokes callback with the typed tuple and preserves callback result.
    good = runner.invoke(cli, ["--num", "1", "--num", "2"], standalone_mode=False)
    assert good.exception is None
    assert calls == [(1, 2)]
    assert good.return_value == "1|2"
