import pytest

import click
from click.shell_completion import ShellComplete


def _make_cmd(
    name: str,
    label: str,
    *,
    help: str | None = None,
    hidden: bool = False,
    params: list[click.Parameter] | None = None,
) -> click.Command:
    @click.command(name=name, help=help, hidden=hidden, params=params)
    def cmd(**kwargs: object) -> None:
        if kwargs:
            click.echo(f"{label} {kwargs}")
        else:
            click.echo(label)

    return cmd


def _get_completion_items(
    cli: click.Command, args: list[str], incomplete: str
) -> list[click.shell_completion.CompletionItem]:
    comp = ShellComplete(cli, {}, cli.name, "_CLICK_COMPLETE")
    return comp.get_completions(args, incomplete)


def test_on_conflict_default_and_validation() -> None:
    default_cli = click.CommandCollection(name="cli")
    assert default_cli.on_conflict == "first"

    for policy in ("first", "last", "error"):
        cli = click.CommandCollection(name="cli", on_conflict=policy)
        assert cli.on_conflict == policy

    for invalid in ("ignore", "raise", "", "FIRST", None, 123):
        with pytest.raises(ValueError):
            click.CommandCollection(name="cli", on_conflict=invalid)  # type: ignore[arg-type]


def test_add_source_prefix_exports_and_invocation(runner) -> None:
    cli = click.CommandCollection(
        name="cli",
        commands=[_make_cmd("local", "local ran", help="Local command.")],
    )

    db = click.Group("db")
    db.add_command(
        _make_cmd(
            "migrate",
            "db migrate",
            help="Run migrations.",
            params=[click.Option(["--dry-run"], is_flag=True)],
        )
    )
    db.add_command(_make_cmd("seed", "db seed", help="Seed database."))
    db.add_command(_make_cmd("debug", "db debug", help="Hidden debug.", hidden=True))

    auth = click.Group("auth")
    auth.add_command(_make_cmd("login", "auth login", help="Log in."))

    misc = click.Group("misc")
    misc.add_command(_make_cmd("status", "misc status", help="Check status."))

    assert cli.add_source(db, prefix="db:") is None
    assert cli.add_source(auth, prefix="") is None
    assert cli.add_source(misc) is None

    with click.Context(cli, info_name="cli") as ctx:
        assert cli.list_commands(ctx) == [
            "db:debug",
            "db:migrate",
            "db:seed",
            "local",
            "login",
            "status",
        ]

        assert cli.get_command(ctx, "db:migrate") is db.commands["migrate"]
        assert cli.get_command(ctx, "db:seed") is db.commands["seed"]
        assert cli.get_command(ctx, "db:debug") is db.commands["debug"]
        assert cli.get_command(ctx, "login") is auth.commands["login"]
        assert cli.get_command(ctx, "status") is misc.commands["status"]
        assert cli.get_command(ctx, "migrate") is None
        assert cli.get_command(ctx, "db:") is None
        assert cli.get_command(ctx, "db:missing") is None

        formatter = ctx.make_formatter()
        cli.format_commands(ctx, formatter)
        assert formatter.getvalue().splitlines() == [
            "Commands:",
            "  db:migrate  Run migrations.",
            "  db:seed     Seed database.",
            "  local       Local command.",
            "  login       Log in.",
            "  status      Check status.",
        ]

        direct_items = cli.shell_complete(ctx, "db:")
        assert [(item.value, item.help) for item in direct_items] == [
            ("db:migrate", "Run migrations."),
            ("db:seed", "Seed database."),
        ]

        info = cli.to_info_dict(ctx)
        assert list(info["commands"]) == [
            "db:debug",
            "db:migrate",
            "db:seed",
            "local",
            "login",
            "status",
        ]
        assert info["commands"]["db:migrate"]["help"] == "Run migrations."
        assert info["commands"]["db:seed"]["help"] == "Seed database."
        assert "migrate" not in info["commands"]

    assert [item.value for item in _get_completion_items(cli, [], "")] == [
        "db:migrate",
        "db:seed",
        "local",
        "login",
        "status",
    ]
    assert [item.value for item in _get_completion_items(cli, [], "db:m")] == [
        "db:migrate"
    ]
    assert [item.value for item in _get_completion_items(cli, [], "m")] == []
    assert [item.value for item in _get_completion_items(cli, ["db:migrate"], "-")] == [
        "--dry-run",
        "--help",
    ]

    result = runner.invoke(cli, ["db:migrate", "--dry-run"])
    assert result.exit_code == 0
    assert result.output == "db migrate {'dry_run': True}\n"

    result = runner.invoke(cli, ["login"])
    assert result.exit_code == 0
    assert result.output == "auth login\n"

    result = runner.invoke(cli, ["status"])
    assert result.exit_code == 0
    assert result.output == "misc status\n"

    result = runner.invoke(cli, ["migrate"])
    assert result.exit_code == 2
    assert "No such command 'migrate'." in result.output

    help_result = runner.invoke(cli, ["--help"])
    assert help_result.exit_code == 0
    assert help_result.output.splitlines() == [
        "Usage: cli [OPTIONS] COMMAND [ARGS]...",
        "",
        "Options:",
        "  --help  Show this message and exit.",
        "",
        "Commands:",
        "  db:migrate  Run migrations.",
        "  db:seed     Seed database.",
        "  local       Local command.",
        "  login       Log in.",
        "  status      Check status.",
    ]




@pytest.mark.parametrize("kwargs", [{}, {"on_conflict": "first"}])
def test_on_conflict_first_precedence(runner, kwargs: dict[str, object]) -> None:
    src1 = click.Group("src1")
    src1.add_command(_make_cmd("deploy", "src1 deploy", help="Src1 deploy."))
    src1.add_command(_make_cmd("shared", "src1 shared", help="Src1 shared."))

    src2 = click.Group("src2")
    src2.add_command(_make_cmd("deploy", "src2 deploy", help="Src2 deploy."))
    src2.add_command(_make_cmd("shared", "src2 shared", help="Src2 shared."))

    src3 = click.Group("src3")
    src3.add_command(_make_cmd("info", "src3 info", help="Src3 info."))
    src3.add_command(_make_cmd("run", "src3 run", help="Src3 run."))

    src4 = click.Group("src4")
    src4.add_command(_make_cmd("run", "src4 run", help="Src4 run."))

    cli = click.CommandCollection(
        name="cli",
        commands=[
            _make_cmd("deploy", "local deploy", help="Local deploy."),
            _make_cmd("p:info", "local p:info", help="Local p:info."),
        ],
        sources=[src1, src2],
        **kwargs,
    )
    cli.add_source(src3, prefix="p:")
    cli.add_source(src4, prefix="p:")

    assert cli.on_conflict == "first"

    with click.Context(cli, info_name="cli") as ctx:
        assert cli.list_commands(ctx) == ["deploy", "p:info", "p:run", "shared"]
        assert cli.get_command(ctx, "deploy") is cli.commands["deploy"]
        assert cli.get_command(ctx, "shared") is src1.commands["shared"]
        assert cli.get_command(ctx, "p:info") is cli.commands["p:info"]
        assert cli.get_command(ctx, "p:run") is src3.commands["run"]

        formatter = ctx.make_formatter()
        cli.format_commands(ctx, formatter)
        assert formatter.getvalue().splitlines() == [
            "Commands:",
            "  deploy  Local deploy.",
            "  p:info  Local p:info.",
            "  p:run   Src3 run.",
            "  shared  Src1 shared.",
        ]

        info = cli.to_info_dict(ctx)
        assert list(info["commands"]) == ["deploy", "p:info", "p:run", "shared"]
        assert info["commands"]["deploy"]["help"] == "Local deploy."
        assert info["commands"]["p:info"]["help"] == "Local p:info."
        assert info["commands"]["p:run"]["help"] == "Src3 run."
        assert info["commands"]["shared"]["help"] == "Src1 shared."

    assert [(item.value, item.help) for item in _get_completion_items(cli, [], "")] == [
        ("deploy", "Local deploy."),
        ("p:info", "Local p:info."),
        ("p:run", "Src3 run."),
        ("shared", "Src1 shared."),
    ]

    for cmd_name, expected in [
        ("deploy", "local deploy\n"),
        ("shared", "src1 shared\n"),
        ("p:info", "local p:info\n"),
        ("p:run", "src3 run\n"),
    ]:
        result = runner.invoke(cli, [cmd_name])
        assert result.exit_code == 0
        assert result.output == expected


def test_on_conflict_last_overrides(runner) -> None:
    src1 = click.Group("src1")
    src1.add_command(_make_cmd("deploy", "src1 deploy", help="Src1 deploy."))
    src1.add_command(_make_cmd("shared", "src1 shared", help="Src1 shared."))
    src1.add_command(_make_cmd("only1", "only 1", help="Only 1."))

    src2 = click.Group("src2")
    src2.add_command(_make_cmd("deploy", "src2 deploy", help="Src2 deploy."))
    src2.add_command(_make_cmd("shared", "src2 shared", help="Src2 shared."))
    src2.add_command(_make_cmd("only2", "only 2", help="Only 2."))

    src3 = click.Group("src3")
    src3.add_command(_make_cmd("info", "src3 info", help="Src3 info."))
    src3.add_command(_make_cmd("run", "src3 run", help="Src3 run."))

    src4 = click.Group("src4")
    src4.add_command(_make_cmd("run", "src4 run", help="Src4 run."))

    src5 = click.Group("src5")
    src5.add_command(_make_cmd("bc", "src5 a:bc", help="Src5 a:bc."))

    src6 = click.Group("src6")
    src6.add_command(_make_cmd("c", "src6 a:bc", help="Src6 a:bc."))

    cli = click.CommandCollection(
        name="cli",
        commands=[
            _make_cmd("deploy", "local deploy", help="Local deploy."),
            _make_cmd("p:info", "local p:info", help="Local p:info."),
            _make_cmd("only_local", "only local", help="Only local."),
        ],
        sources=[src1, src2],
        on_conflict="last",
    )
    cli.add_source(src3, prefix="p:")
    cli.add_source(src4, prefix="p:")
    cli.add_source(src5, prefix="a:")
    cli.add_source(src6, prefix="a:b")

    assert cli.on_conflict == "last"

    expected_names = [
        "a:bc",
        "deploy",
        "only1",
        "only2",
        "only_local",
        "p:info",
        "p:run",
        "shared",
    ]

    with click.Context(cli, info_name="cli") as ctx:
        assert cli.list_commands(ctx) == expected_names
        assert cli.get_command(ctx, "deploy") is src2.commands["deploy"]
        assert cli.get_command(ctx, "shared") is src2.commands["shared"]
        assert cli.get_command(ctx, "p:info") is src3.commands["info"]
        assert cli.get_command(ctx, "p:run") is src4.commands["run"]
        assert cli.get_command(ctx, "a:bc") is src6.commands["c"]

        formatter = ctx.make_formatter()
        cli.format_commands(ctx, formatter)
        assert formatter.getvalue().splitlines() == [
            "Commands:",
            "  a:bc        Src6 a:bc.",
            "  deploy      Src2 deploy.",
            "  only1       Only 1.",
            "  only2       Only 2.",
            "  only_local  Only local.",
            "  p:info      Src3 info.",
            "  p:run       Src4 run.",
            "  shared      Src2 shared.",
        ]

        info = cli.to_info_dict(ctx)
        assert list(info["commands"]) == expected_names
        assert info["commands"]["a:bc"]["help"] == "Src6 a:bc."
        assert info["commands"]["deploy"]["help"] == "Src2 deploy."
        assert info["commands"]["p:info"]["help"] == "Src3 info."
        assert info["commands"]["p:run"]["help"] == "Src4 run."
        assert info["commands"]["shared"]["help"] == "Src2 shared."

    assert [(item.value, item.help) for item in _get_completion_items(cli, [], "")] == [
        ("a:bc", "Src6 a:bc."),
        ("deploy", "Src2 deploy."),
        ("only1", "Only 1."),
        ("only2", "Only 2."),
        ("only_local", "Only local."),
        ("p:info", "Src3 info."),
        ("p:run", "Src4 run."),
        ("shared", "Src2 shared."),
    ]

    for cmd_name, expected in [
        ("a:bc", "src6 a:bc\n"),
        ("deploy", "src2 deploy\n"),
        ("only1", "only 1\n"),
        ("only2", "only 2\n"),
        ("only_local", "only local\n"),
        ("p:info", "src3 info\n"),
        ("p:run", "src4 run\n"),
        ("shared", "src2 shared\n"),
    ]:
        result = runner.invoke(cli, [cmd_name])
        assert result.exit_code == 0
        assert result.output == expected


def test_on_conflict_error_init_and_add_source() -> None:
    src_a = click.Group("a", commands=[_make_cmd("ping", "a ping")])
    src_a_dup = click.Group("a_dup", commands=[_make_cmd("ping", "a_dup ping")])
    src_b = click.Group("b", commands=[_make_cmd("pong", "b pong")])

    with pytest.raises(ValueError):
        click.CommandCollection(
            name="cli",
            commands=[_make_cmd("ping", "local ping")],
            sources=[src_a],
            on_conflict="error",
        )

    with pytest.raises(ValueError):
        click.CommandCollection(
            name="cli",
            sources=[src_a, src_a_dup],
            on_conflict="error",
        )

    cli_ok = click.CommandCollection(
        name="cli",
        commands=[_make_cmd("local", "local")],
        sources=[src_a],
        on_conflict="error",
    )
    assert cli_ok.on_conflict == "error"

    cli_unprefixed = click.CommandCollection(
        name="cli",
        commands=[_make_cmd("local", "local")],
        on_conflict="error",
    )
    cli_unprefixed.add_source(src_a)
    with pytest.raises(ValueError):
        cli_unprefixed.add_source(click.Group("g", commands=[_make_cmd("local", "x")]))
    with pytest.raises(ValueError):
        cli_unprefixed.add_source(src_a_dup)

    cli_prefixed = click.CommandCollection(
        name="cli",
        commands=[_make_cmd("db:ping", "local db:ping")],
        on_conflict="error",
    )
    with pytest.raises(ValueError):
        cli_prefixed.add_source(src_a, prefix="db:")

    cli_prefixed.add_source(src_a, prefix="v1:")
    cli_prefixed.add_source(src_a_dup, prefix="v2:")
    cli_prefixed.add_source(src_b, prefix="v1:")

    with pytest.raises(ValueError):
        cli_prefixed.add_source(
            click.Group("same_prefix", commands=[_make_cmd("ping", "dup")]),
            prefix="v1:",
        )

    cli_cross = click.CommandCollection(name="cli", on_conflict="error")
    cli_cross.add_source(
        click.Group("ab", commands=[_make_cmd("ab", "xab")]),
        prefix="x",
    )
    with pytest.raises(ValueError):
        cli_cross.add_source(
            click.Group("b", commands=[_make_cmd("b", "xab")]),
            prefix="xa",
        )

    cli_cross_unprefixed = click.CommandCollection(name="cli", on_conflict="error")
    cli_cross_unprefixed.add_source(
        click.Group("ab", commands=[_make_cmd("a:b", "a:b")]),
    )
    with pytest.raises(ValueError):
        cli_cross_unprefixed.add_source(
            click.Group("b", commands=[_make_cmd("b", "a:b")]),
            prefix="a:",
        )


def test_on_conflict_error_after_direct_source_mutation() -> None:
    src1 = click.Group("src1", commands=[_make_cmd("alpha", "alpha 1")])
    src2 = click.Group("src2", commands=[_make_cmd("beta", "beta 2")])

    cli = click.CommandCollection(
        name="cli",
        commands=[_make_cmd("local", "local")],
        sources=[src1, src2],
        on_conflict="error",
    )

    with click.Context(cli, info_name="cli") as ctx:
        assert cli.list_commands(ctx) == ["alpha", "beta", "local"]

        src2.add_command(_make_cmd("alpha", "alpha 2"))
        with pytest.raises(ValueError):
            cli.list_commands(ctx)
        with pytest.raises(ValueError):
            cli.get_command(ctx, "alpha")

    pref_src1 = click.Group("p1", commands=[_make_cmd("one", "one 1")])
    pref_src2 = click.Group("p2", commands=[_make_cmd("two", "two 2")])
    cli_pref = click.CommandCollection(
        name="cli",
        commands=[_make_cmd("root", "root")],
        on_conflict="error",
    )
    cli_pref.add_source(pref_src1, prefix="p:")
    cli_pref.add_source(pref_src2, prefix="p:")

    with click.Context(cli_pref, info_name="cli") as ctx:
        assert cli_pref.list_commands(ctx) == ["p:one", "p:two", "root"]

        pref_src2.add_command(_make_cmd("one", "one 2"))
        with pytest.raises(ValueError):
            cli_pref.list_commands(ctx)
        with pytest.raises(ValueError):
            cli_pref.get_command(ctx, "p:one")

    local_vs_src = click.Group("s", commands=[_make_cmd("item", "item")])
    cli_local_collision = click.CommandCollection(
        name="cli",
        on_conflict="error",
    )
    cli_local_collision.add_source(local_vs_src, prefix="k:")

    with click.Context(cli_local_collision, info_name="cli") as ctx:
        assert cli_local_collision.list_commands(ctx) == ["k:item"]

        cli_local_collision.add_command(_make_cmd("k:item", "local k:item"))
        with pytest.raises(ValueError):
            cli_local_collision.list_commands(ctx)
        with pytest.raises(ValueError):
            cli_local_collision.get_command(ctx, "k:item")
