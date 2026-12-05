# Source prefixes and conflict policies on CommandCollection

Adds a prefix option to CommandCollection.add_source and an on_conflict policy ('first', 'last', 'error') on CommandCollection. Large CLIs composing commands from multiple plugin Groups can namespace subcommands cleanly or catch accidental name collisions instead of silently shadowing commands.

## Public API
- `CommandCollection(..., on_conflict: t.Literal['first', 'last', 'error'] = 'first')`
- `CommandCollection.add_source(self, group: Group, *, prefix: str | None = None) -> None`
- `CommandCollection.on_conflict: t.Literal['first', 'last', 'error']`

## Required behaviour
1. CommandCollection.__init__ validates on_conflict is in {'first', 'last', 'error'}, raising ValueError otherwise.
2. add_source(group, prefix=...) records an optional string prefix for that source; when prefix is non-empty, every command name from group is exported as f'{prefix}{cmd_name}' in list_commands, get_command, format_commands, shell_complete, and to_info_dict.
3. When on_conflict='first' (default), self.commands takes precedence, followed by the earliest source defining the exported name.
4. When on_conflict='last', later sources override earlier sources (and sources override self.commands); when on_conflict='error', colliding exported command names across self.commands and sources raise ValueError in __init__ and add_source (and in list_commands/get_command if sources were mutated directly).

## Notes
Keep all existing behaviour unchanged. Follow the project's existing style and add docstrings.
