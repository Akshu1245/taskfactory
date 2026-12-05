# Occurrence count bounds for multiple=True options

Adds min_multiple and max_multiple parameters to Option to enforce minimum and maximum repetition counts on options with multiple=True. Works uniformly across command-line flags, environment variables, default_map entries, and defaults.

## Public API
- `Option(..., min_multiple: int | None = None, max_multiple: int | None = None)`
- `Option.min_multiple: int | None`
- `Option.max_multiple: int | None`

## Required behaviour
1. Option._validate raises TypeError if min_multiple is not None or max_multiple is not None while self.multiple is False.
2. Option._validate raises ValueError if min_multiple < 0, max_multiple < 0, or (min_multiple is not None and max_multiple is not None and min_multiple > max_multiple).
3. In Option.process_value (skipped when ctx.resilient_parsing is True), after type_cast_value produces the tuple of values, checks len(value) < self.min_multiple and len(value) > self.max_multiple; violations raise BadParameter(message, ctx=ctx, param=self) stating the expected bound and received count.
4. If required=True and no values are given, MissingParameter continues to take precedence when value_is_missing(value) is True; if required=False and min_multiple >= 1 with no values provided, BadParameter is raised.

## Notes
Keep all existing behaviour unchanged. Follow the project's existing style and add docstrings.
