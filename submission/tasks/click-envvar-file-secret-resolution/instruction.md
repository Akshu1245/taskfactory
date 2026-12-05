# Secret-file environment variable resolution (VAR_FILE)

Adds envvar_file on Parameter and envvar_file_suffix on Context to read parameter values from files pointed to by <VAR>_FILE environment variables. Matches the common container/12-factor secret pattern while integrating cleanly with Click's ParameterSource and error reporting.

## Public API
- `Parameter(..., envvar_file: bool | str | cabc.Sequence[str] = False)`
- `Option(..., envvar_file: bool | str | cabc.Sequence[str] = False)`
- `Argument(..., envvar_file: bool | str | cabc.Sequence[str] = False)`
- `Context(..., envvar_file_suffix: str | None = None)`

## Required behaviour
1. Context.envvar_file_suffix defaults to None and is inherited from parent.envvar_file_suffix when None in child contexts.
2. In Parameter.resolve_envvar_value and Option.resolve_envvar_value, direct envvar(s) (explicit envvar and auto_envvar_prefix) are checked first and take precedence if non-empty.
3. If no direct envvar is non-empty, file envvar names are resolved: if envvar_file is a str or sequence of str, those variable names are checked; if envvar_file is True or ctx.envvar_file_suffix is not None, each candidate direct envvar name gets suffix = (ctx.envvar_file_suffix or '_FILE') appended.
4. For the first file envvar whose os.environ value is non-empty, opens and reads the file as UTF-8, stripping trailing '\r\n' via rstrip('\r\n'); if opening/reading/decoding fails (OSError or UnicodeDecodeError), raises BadParameter(message, ctx=ctx, param=self) naming the envvar and filepath.
5. If the stripped file content is empty '', it is treated as unset (continuing to subsequent candidates or returning None). Resolved values set ParameterSource.ENVIRONMENT.

## Notes
Keep all existing behaviour unchanged. Follow the project's existing style and add docstrings.
