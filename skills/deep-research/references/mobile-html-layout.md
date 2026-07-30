# Mobile HTML Layout for Deep Research Reports

Session-derived guidance from fixing a deep-research report whose results table was technically contained but unreadable on iPhone: columns compressed into narrow vertical scraps. The durable lesson: **no page-level overflow is necessary but not sufficient**. Phone-width tables must remain legible.

## Renderer pattern

For Markdown tables rendered to HTML:

1. Wrap desktop tables in a constrained scroll region (`.table-scroll`) so wide tables do not blow out the report column.
2. Add `data-label="Header name"` to each `<td>` from the corresponding `<th>`.
3. On mobile (`max-width: 720px`), transform each table row into a stacked card:
   - hide `<thead>` visually but keep it semantically present;
   - display `table`, `tbody`, `tr`, and `td` as blocks;
   - show `td::before { content: attr(data-label); }` as the field label;
   - keep each card full-width with readable padding and borders.
4. Use `overflow-wrap: anywhere` for long URLs/model names, but do **not** rely on word-breaking alone for multi-column mobile tables; it creates unreadable chopped columns.
5. Code blocks should use `white-space: pre-wrap`, `overflow-wrap: anywhere`, and `max-width: 100%` so transcripts/commands do not cause horizontal page overflow.

## Report-authoring guidance

- Keep visual tables compact. Put raw transcripts, long aliases, and URLs in separate full-response/raw-artifact sections.
- Prefer summaries in comparison tables; preserve exact evidence below the table.
- If a table has 4+ columns or any long prose cells, assume it needs mobile card rendering.

## Verification recipe

After rendering an HTML report, verify two things:

1. **No page-level horizontal overflow** at desktop and phone widths:
   - `document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1`
   - `document.body.scrollWidth <= document.body.clientWidth + 1`
2. **Mobile table legibility**, not just containment:
   - create or inspect a ~390px-wide viewport/iframe;
   - verify table rows render as stacked cards with labels above values;
   - local desktop table scrolling is acceptable, but phone-width squeezed columns are not.

## Example failure mode

A table can pass the “no body overflow” check while still being garbage on mobile: headers like `FINAL ANSWER` become vertical fragments (`FI / NA / L`) and cells like `Democrat` wrap as `De / mo / cra / t`. Treat that as a failed report, because the suffering has merely changed costume.
