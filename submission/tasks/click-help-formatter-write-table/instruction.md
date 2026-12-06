# Multi-column ANSI-aware write_table on HelpFormatter

Adds a write_table method to HelpFormatter that renders arbitrary N-column tables with optional headers, underline rules, per-column alignment, and ANSI-safe column measurement. Complements write_dl (which is restricted to two columns) for custom help and status output.

## Public API
- `HelpFormatter.write_table(self, rows: cabc.Iterable[cabc.Sequence[str]], headers: cabc.Sequence[str] | None = None, col_spacing: int = 2, align: cabc.Sequence[t.Literal['left', 'right', 'center']] | None = None, header_underline: str | None = '-') -> None`

## Required behaviour
1. Validates col_spacing >= 1 (else ValueError) and every entry in align is in {'left', 'right', 'center'} (else ValueError).
2. Materializes rows and determines column count from headers (if given) and max row length; if headers or align is given with length != column count (when column count > 0), raises ValueError.
3. Measures each column's visible width using term_len across headers and padded rows (missing cells in shorter rows are treated as ''), respecting self.current_indent.
4. If headers is provided, writes the aligned header line, and if header_underline is non-empty, writes an underline row using header_underline[0] repeated to each column's width; each emitted line strips trailing spaces and ends with '\n'.
5. If both rows and headers are empty, writes nothing to the buffer.

## Notes
Keep all existing behaviour unchanged. Follow the project's existing style and add docstrings.
