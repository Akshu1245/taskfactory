from __future__ import annotations

import pytest

import click
from click.core import ParameterSource


class _ConcreteParameter(click.Parameter):
    def _parse_decls(self, decls, expose_value):
        name = decls[0].lstrip("-").replace("-", "_") if decls else "param"
        return name, list(decls), []

    def add_to_parser(self, parser, ctx):
        pass


def test_public_api_defaults():
    param = _ConcreteParameter(["--token"])
    opt = click.Option(["--token"])
    arg = click.Argument(["token"])
    ctx = click.Context(click.Command("cli"))

    assert param.envvar_file is False
    assert opt.envvar_file is False
    assert arg.envvar_file is False
    assert ctx.envvar_file_suffix is None

    opt_custom = click.Option(["--secret"], envvar_file=["A_FILE", "B_FILE"])
    arg_custom = click.Argument(["secret"], envvar_file="ARG_FILE")
    param_custom = _ConcreteParameter(["--raw"], envvar_file=True)
    ctx_custom = click.Context(click.Command("cli"), envvar_file_suffix="_SECRET")

    assert opt_custom.envvar_file == ["A_FILE", "B_FILE"]
    assert arg_custom.envvar_file == "ARG_FILE"
    assert param_custom.envvar_file is True
    assert ctx_custom.envvar_file_suffix == "_SECRET"


def test_context_envvar_file_suffix_inheritance(runner, tmp_path):
    root_cmd = click.Command("root")
    sub_cmd = click.Command("sub")
    leaf_cmd = click.Command("leaf")

    root_default = click.Context(root_cmd)
    assert root_default.envvar_file_suffix is None
    child_from_default = click.Context(sub_cmd, parent=root_default)
    assert child_from_default.envvar_file_suffix is None

    root_custom = click.Context(root_cmd, envvar_file_suffix="_SECRET")
    assert root_custom.envvar_file_suffix == "_SECRET"

    child_inherited = click.Context(sub_cmd, parent=root_custom)
    assert child_inherited.envvar_file_suffix == "_SECRET"

    grandchild_inherited = click.Context(leaf_cmd, parent=child_inherited)
    assert grandchild_inherited.envvar_file_suffix == "_SECRET"

    child_overridden = click.Context(
        sub_cmd, parent=root_custom, envvar_file_suffix="_PATH"
    )
    assert child_overridden.envvar_file_suffix == "_PATH"

    secret_file = tmp_path / "token.txt"
    secret_file.write_text("sub-secret\n", encoding="utf-8")

    @click.group()
    def cli():
        pass

    @cli.command()
    @click.option("--token", envvar="API_TOKEN", envvar_file=True)
    def deploy(token):
        click.echo(token)

    result = runner.invoke(
        cli,
        ["deploy"],
        env={"API_TOKEN_SECRET": str(secret_file)},
        envvar_file_suffix="_SECRET",
    )
    assert result.exit_code == 0
    assert result.output == "sub-secret\n"


def test_direct_envvar_takes_precedence_over_file(runner, tmp_path, monkeypatch):
    secret_file = tmp_path / "secret.txt"
    secret_file.write_text("from-file", encoding="utf-8")
    missing_file = tmp_path / "does-not-exist.txt"

    # Parameter.resolve_envvar_value: direct envvar wins without reading file.
    param = _ConcreteParameter(["--token"], envvar="TOKEN", envvar_file=True)
    ctx = click.Context(click.Command("cli", params=[param]))
    monkeypatch.setenv("TOKEN", "direct-val")
    monkeypatch.setenv("TOKEN_FILE", str(missing_file))
    assert param.resolve_envvar_value(ctx) == "direct-val"

    # Empty direct envvar falls back to file envvar.
    monkeypatch.setenv("TOKEN", "")
    monkeypatch.setenv("TOKEN_FILE", str(secret_file))
    assert param.resolve_envvar_value(ctx) == "from-file"

    # Option.resolve_envvar_value: auto_envvar_prefix direct var beats
    # explicit envvar_file.
    opt = click.Option(["--token"], envvar="EXPLICIT_TOKEN", envvar_file=True)
    cmd = click.Command("cli", params=[opt])
    auto_ctx = click.Context(cmd, auto_envvar_prefix="APP")
    monkeypatch.delenv("EXPLICIT_TOKEN", raising=False)
    monkeypatch.setenv("APP_TOKEN", "from-auto-direct")
    monkeypatch.setenv("EXPLICIT_TOKEN_FILE", str(missing_file))
    monkeypatch.setenv("APP_TOKEN_FILE", str(missing_file))
    assert opt.resolve_envvar_value(auto_ctx) == "from-auto-direct"

    # End-to-end CLI precedence check for both explicit and auto_envvar_prefix.
    @click.command()
    @click.option("--api-key", envvar="API_KEY", envvar_file="API_KEY_CUSTOM_FILE")
    @click.option("--auto-key", envvar_file=True)
    def cli(api_key, auto_key):
        click.echo(f"{api_key}|{auto_key}")

    result = runner.invoke(
        cli,
        [],
        auto_envvar_prefix="MYAPP",
        env={
            "API_KEY": "direct-api",
            "API_KEY_CUSTOM_FILE": str(missing_file),
            "MYAPP_AUTO_KEY": "direct-auto",
            "MYAPP_AUTO_KEY_FILE": str(missing_file),
        },
    )
    assert result.exit_code == 0
    assert result.output == "direct-api|direct-auto\n"


def test_envvar_file_disabled_by_default(runner, tmp_path):
    secret_file = tmp_path / "secret.txt"
    secret_file.write_text("should-not-read", encoding="utf-8")

    @click.command()
    @click.option("--token", envvar="TOKEN", default="fallback")
    @click.option("--auto", default="auto-fallback")
    def cli(token, auto):
        click.echo(f"{token}|{auto}")

    result = runner.invoke(
        cli,
        [],
        auto_envvar_prefix="APP",
        env={
            "TOKEN_FILE": str(secret_file),
            "APP_AUTO_FILE": str(secret_file),
        },
    )
    assert result.exit_code == 0
    assert result.output == "fallback|auto-fallback\n"


def test_envvar_file_explicit_str_and_sequence(runner, tmp_path, monkeypatch):
    first_file = tmp_path / "first.txt"
    second_file = tmp_path / "second.txt"
    arg_file = tmp_path / "arg.txt"
    first_file.write_text("first-secret\n", encoding="utf-8")
    second_file.write_text("second-secret\n", encoding="utf-8")
    arg_file.write_text("arg-secret\n", encoding="utf-8")

    @click.command()
    @click.option("--opt", envvar_file=["FIRST_SECRET_FILE", "SECOND_SECRET_FILE"])
    @click.argument("pos", envvar_file="ARG_SECRET_FILE")
    def cli(opt, pos):
        click.echo(f"{opt}|{pos}")

    res_first = runner.invoke(
        cli,
        [],
        env={
            "FIRST_SECRET_FILE": str(first_file),
            "SECOND_SECRET_FILE": str(second_file),
            "ARG_SECRET_FILE": str(arg_file),
        },
    )
    assert res_first.exit_code == 0
    assert res_first.output == "first-secret|arg-secret\n"

    # Empty or unset first file envvar proceeds to second file envvar.
    res_second = runner.invoke(
        cli,
        [],
        env={
            "FIRST_SECRET_FILE": "",
            "SECOND_SECRET_FILE": str(second_file),
            "ARG_SECRET_FILE": str(arg_file),
        },
    )
    assert res_second.exit_code == 0
    assert res_second.output == "second-secret|arg-secret\n"

    # Tuple sequence and empty sequence / empty str on Parameter directly.
    param_seq = _ConcreteParameter(["--x"], envvar_file=("TUP_A", "TUP_B"))
    param_empty = _ConcreteParameter(["--y"], envvar_file="")
    ctx = click.Context(click.Command("cli"))
    monkeypatch.setenv("TUP_B", str(second_file))
    assert param_seq.resolve_envvar_value(ctx) == "second-secret"
    assert param_empty.resolve_envvar_value(ctx) is None


def test_envvar_file_suffix_derivation(runner, tmp_path):
    primary_file = tmp_path / "primary.txt"
    secondary_file = tmp_path / "secondary.txt"
    auto_file = tmp_path / "auto.txt"
    arg_file = tmp_path / "arg.txt"
    primary_file.write_text("primary-val\n", encoding="utf-8")
    secondary_file.write_text("secondary-val\n", encoding="utf-8")
    auto_file.write_text("auto-val\n", encoding="utf-8")
    arg_file.write_text("arg-val\n", encoding="utf-8")

    # envvar_file=True derives <VAR>_FILE for explicit envvar sequence,
    # auto_envvar_prefix, and Argument.
    @click.command()
    @click.option("--db", envvar=["PRIMARY_DB", "SECONDARY_DB"], envvar_file=True)
    @click.option("--auto-opt", envvar_file=True)
    @click.option(
        "--no-auto", allow_from_autoenv=False, envvar_file=True, default="nope"
    )
    @click.argument("secret", envvar="ARG_SECRET", envvar_file=True)
    def cli(db, auto_opt, no_auto, secret):
        click.echo(f"{db}|{auto_opt}|{no_auto}|{secret}")

    res = runner.invoke(
        cli,
        [],
        auto_envvar_prefix="APP",
        env={
            "SECONDARY_DB_FILE": str(secondary_file),
            "APP_AUTO_OPT_FILE": str(auto_file),
            "APP_NO_AUTO_FILE": str(primary_file),
            "ARG_SECRET_FILE": str(arg_file),
        },
    )
    assert res.exit_code == 0
    assert res.output == "secondary-val|auto-val|nope|arg-val\n"

    # Setting Context.envvar_file_suffix enables file resolution even when
    # envvar_file=False.
    @click.command()
    @click.option("--db", envvar="DB_PASS")
    @click.option("--auto-opt")
    def cli_suffix(db, auto_opt):
        click.echo(f"{db}|{auto_opt}")

    res_suffix = runner.invoke(
        cli_suffix,
        [],
        auto_envvar_prefix="APP",
        envvar_file_suffix="_PATH",
        env={
            "DB_PASS_PATH": str(primary_file),
            "APP_AUTO_OPT_PATH": str(auto_file),
            # _FILE must not be used when suffix is _PATH.
            "DB_PASS_FILE": str(secondary_file),
        },
    )
    assert res_suffix.exit_code == 0
    assert res_suffix.output == "primary-val|auto-val\n"

    # envvar_file=True with explicit Context.envvar_file_suffix uses custom
    # suffix instead of _FILE.
    res_both = runner.invoke(
        cli,
        [],
        auto_envvar_prefix="APP",
        envvar_file_suffix="_CUSTOM",
        env={
            "PRIMARY_DB_CUSTOM": str(primary_file),
            "APP_AUTO_OPT_CUSTOM": str(auto_file),
            "ARG_SECRET_CUSTOM": str(arg_file),
            "PRIMARY_DB_FILE": str(secondary_file),
        },
    )
    assert res_both.exit_code == 0
    assert res_both.output == "primary-val|auto-val|nope|arg-val\n"


@pytest.mark.parametrize(
    ("raw_bytes", "expected"),
    [
        (b"plain", "plain"),
        (b"trailing-lf\n", "trailing-lf"),
        (b"trailing-crlf\r\n", "trailing-crlf"),
        (b"trailing-cr\r", "trailing-cr"),
        (b"multi-eol\n\r\n", "multi-eol"),
        (b"  keep spaces  \n", "  keep spaces  "),
        (b"\tkeep tabs\t\r\n", "\tkeep tabs\t"),
        (b"line1\nline2\n", "line1\nline2"),
        ("sëcrét-🔑\r\n".encode(), "sëcrét-🔑"),
    ],
)
def test_file_utf8_and_trailing_newline_stripping(
    tmp_path, monkeypatch, raw_bytes, expected
):
    secret_file = tmp_path / "secret.bin"
    secret_file.write_bytes(raw_bytes)

    opt = click.Option(["--secret"], envvar="SECRET", envvar_file=True)
    ctx = click.Context(click.Command("cli", params=[opt]))
    monkeypatch.setenv("SECRET_FILE", str(secret_file))

    assert opt.resolve_envvar_value(ctx) == expected


def test_file_errors_raise_bad_parameter(runner, tmp_path, monkeypatch):
    missing_path = tmp_path / "missing.txt"
    dir_path = tmp_path / "a_dir"
    dir_path.mkdir()
    bad_utf8_path = tmp_path / "bad_utf8.bin"
    bad_utf8_path.write_bytes(b"\xff\xfe\x80\x81")
    valid_path = tmp_path / "valid.txt"
    valid_path.write_text("valid\n", encoding="utf-8")

    opt = click.Option(["--secret"], envvar="MY_SECRET", envvar_file=True)
    cmd = click.Command("cli", params=[opt])
    ctx = click.Context(cmd)

    # Missing file (OSError) raises BadParameter naming envvar and filepath.
    monkeypatch.setenv("MY_SECRET_FILE", str(missing_path))
    with pytest.raises(click.BadParameter) as exc_info:
        opt.resolve_envvar_value(ctx)
    err = exc_info.value
    assert err.ctx is ctx
    assert err.param is opt
    assert "MY_SECRET_FILE" in err.message
    assert str(missing_path) in err.message

    # Directory path (OSError / IsADirectoryError) raises BadParameter naming
    # envvar and filepath.
    monkeypatch.setenv("MY_SECRET_FILE", str(dir_path))
    with pytest.raises(click.BadParameter) as dir_exc_info:
        opt.resolve_envvar_value(ctx)
    assert dir_exc_info.value.ctx is ctx
    assert dir_exc_info.value.param is opt
    assert "MY_SECRET_FILE" in dir_exc_info.value.message
    assert str(dir_path) in dir_exc_info.value.message

    # Invalid UTF-8 (UnicodeDecodeError) raises BadParameter naming envvar and filepath.
    monkeypatch.setenv("MY_SECRET_FILE", str(bad_utf8_path))
    with pytest.raises(click.BadParameter) as dec_exc_info:
        opt.resolve_envvar_value(ctx)
    assert dec_exc_info.value.ctx is ctx
    assert dec_exc_info.value.param is opt
    assert "MY_SECRET_FILE" in dec_exc_info.value.message
    assert str(bad_utf8_path) in dec_exc_info.value.message

    # First non-empty file envvar failing raises BadParameter rather than
    # falling through.
    @click.command()
    @click.option("--secret", envvar_file=["FIRST_FILE", "SECOND_FILE"])
    def cli(secret):
        click.echo(secret)

    result = runner.invoke(
        cli,
        [],
        env={
            "FIRST_FILE": str(missing_path),
            "SECOND_FILE": str(valid_path),
        },
    )
    assert result.exit_code == 2
    assert "FIRST_FILE" in result.output
    assert str(missing_path) in result.output


@pytest.mark.parametrize("empty_bytes", [b"", b"\n", b"\r\n", b"\n\r\n"])
def test_empty_file_content_treated_as_unset(
    runner, tmp_path, monkeypatch, empty_bytes
):
    empty_file = tmp_path / "empty.txt"
    empty_file.write_bytes(empty_bytes)
    second_file = tmp_path / "second.txt"
    second_file.write_text("from-second\n", encoding="utf-8")

    # Single candidate: returns None when stripped content is empty.
    param = _ConcreteParameter(["--token"], envvar="TOKEN", envvar_file=True)
    ctx = click.Context(click.Command("cli", params=[param]))
    monkeypatch.setenv("TOKEN_FILE", str(empty_file))
    assert param.resolve_envvar_value(ctx) is None

    # Multiple candidates: empty first file continues to subsequent candidate.
    @click.command()
    @click.option("--token", envvar=["FIRST_TOK", "SECOND_TOK"], envvar_file=True)
    @click.option("--req", envvar="REQ_TOK", envvar_file=True, default="default-val")
    def cli(token, req):
        click.echo(f"{token}|{req}")

    res = runner.invoke(
        cli,
        [],
        env={
            "FIRST_TOK_FILE": str(empty_file),
            "SECOND_TOK_FILE": str(second_file),
            "REQ_TOK_FILE": str(empty_file),
        },
    )
    assert res.exit_code == 0
    assert res.output == "from-second|default-val\n"

    # Required parameter fails with MissingParameter if file content strips to empty.
    @click.command()
    @click.option("--must", envvar="MUST", envvar_file=True, required=True)
    def req_cli(must):
        click.echo(must)

    res_req = runner.invoke(req_cli, [], env={"MUST_FILE": str(empty_file)})
    assert res_req.exit_code == 2
    assert "Missing option '--must'" in res_req.output


def test_space_only_file_is_not_empty(tmp_path, monkeypatch):
    space_file = tmp_path / "space.txt"
    space_file.write_text(" \n", encoding="utf-8")

    opt = click.Option(["--token"], envvar="TOKEN", envvar_file=True)
    ctx = click.Context(click.Command("cli", params=[opt]))
    monkeypatch.setenv("TOKEN_FILE", str(space_file))
    assert opt.resolve_envvar_value(ctx) == " "


def test_parameter_source_and_click_integration(runner, tmp_path):
    port_file = tmp_path / "port.txt"
    port_file.write_text("8080\n", encoding="utf-8")
    multi_file = tmp_path / "multi.txt"
    multi_file.write_text("alpha beta\n", encoding="utf-8")
    flag_file = tmp_path / "flag.txt"
    flag_file.write_text("true\n", encoding="utf-8")
    arg_file = tmp_path / "arg.txt"
    arg_file.write_text("pos-val\n", encoding="utf-8")
    empty_file = tmp_path / "empty.txt"
    empty_file.write_text("\n", encoding="utf-8")

    @click.command()
    @click.pass_context
    @click.option("--port", type=int, envvar="PORT", envvar_file=True, default=3000)
    @click.option("--items", nargs=2, envvar="ITEMS", envvar_file=True)
    @click.option("--debug", is_flag=True, envvar="DEBUG", envvar_file=True)
    @click.option("--empty-opt", envvar="EMPTY_OPT", envvar_file=True, default="def")
    @click.argument("target", envvar="TARGET", envvar_file=True)
    def cli(ctx, port, items, debug, empty_opt, target):
        return {
            "port": port,
            "port_source": ctx.get_parameter_source("port"),
            "items": items,
            "items_source": ctx.get_parameter_source("items"),
            "debug": debug,
            "debug_source": ctx.get_parameter_source("debug"),
            "empty_opt": empty_opt,
            "empty_opt_source": ctx.get_parameter_source("empty_opt"),
            "target": target,
            "target_source": ctx.get_parameter_source("target"),
        }

    result = runner.invoke(
        cli,
        [],
        standalone_mode=False,
        default_map={"port": 4000},
        env={
            "PORT_FILE": str(port_file),
            "ITEMS_FILE": str(multi_file),
            "DEBUG_FILE": str(flag_file),
            "EMPTY_OPT_FILE": str(empty_file),
            "TARGET_FILE": str(arg_file),
        },
    )
    assert result.exit_code == 0
    assert result.return_value == {
        "port": 8080,
        "port_source": ParameterSource.ENVIRONMENT,
        "items": ("alpha", "beta"),
        "items_source": ParameterSource.ENVIRONMENT,
        "debug": True,
        "debug_source": ParameterSource.ENVIRONMENT,
        "empty_opt": "def",
        "empty_opt_source": ParameterSource.DEFAULT,
        "target": "pos-val",
        "target_source": ParameterSource.ENVIRONMENT,
    }

    # CLI argument overrides envvar_file and sets ParameterSource.COMMANDLINE.
    result_cli = runner.invoke(
        cli,
        ["--port", "9090", "cli-target"],
        standalone_mode=False,
        env={
            "PORT_FILE": str(port_file),
            "ITEMS_FILE": str(multi_file),
            "DEBUG_FILE": str(flag_file),
            "TARGET_FILE": str(arg_file),
        },
    )
    assert result_cli.exit_code == 0
    assert result_cli.return_value["port"] == 9090
    assert result_cli.return_value["port_source"] == ParameterSource.COMMANDLINE
    assert result_cli.return_value["target"] == "cli-target"
    assert result_cli.return_value["target_source"] == ParameterSource.COMMANDLINE
