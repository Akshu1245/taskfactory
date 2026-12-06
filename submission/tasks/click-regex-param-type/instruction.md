# Regex validation and capture ParamType

Adds a Regex ParamType that validates parameter values against a regular expression, optionally using search vs fullmatch and extracting a specific capture group. Replaces boilerplate regex callbacks with declarative validation, custom error messages, and introspection metadata.

## Public API
- `click.Regex`
- `click.types.Regex(pattern: str | re.Pattern[str], flags: int = 0, fullmatch: bool = True, group: int | str | None = None, error_message: str | None = None) -> ParamType[str]`
- `Regex.convert(self, value: str, param: Parameter | None, ctx: Context | None) -> str`
- `Regex.to_info_dict(self) -> dict[str, t.Any]`

## Required behaviour
1. Regex.__init__ raises ValueError if pattern is already a re.Pattern and flags != 0; compiles str patterns with re.compile(pattern, flags) (propagating re.error on invalid regex).
2. If group is not None, validates at init that int groups satisfy 0 <= group <= self.pattern.groups and str groups exist in self.pattern.groupindex, raising ValueError otherwise. Regex.name is 'regex'.
3. to_info_dict returns {'param_type': 'Regex', 'name': 'regex', 'pattern': self.pattern.pattern, 'flags': self.pattern.flags, 'fullmatch': self.fullmatch, 'group': self.group}.
4. convert rejects non-str values with BadParameter, runs self.pattern.fullmatch(value) if fullmatch else self.pattern.search(value), and on no match fails with BadParameter using error_message.format(value=value, pattern=self.pattern.pattern) if provided or f"{value!r} does not match pattern {self.pattern.pattern!r}.".
5. When group is None returns match.group(0); when group is set returns match.group(group), failing with BadParameter if the capture group matched None.

## Notes
Keep all existing behaviour unchanged. Follow the project's existing style and add docstrings.
