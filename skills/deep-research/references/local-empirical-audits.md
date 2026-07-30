# Local Empirical Audits

Use this reference when a "deep research" request is not primarily web research but an empirical audit of local systems/models/tools that should still produce a polished HTML report.

## Pattern: local-system or model audit

1. Discover the actual target set first, then deduplicate duplicate aliases or installations using a stable identifier where available.
2. Probe with a reproducible task sequence, not a single vibes prompt.
   - The initial task should specify exact answer format and success criteria.
   - Add one stricter follow-up only if the system dodges, hedges, or fails the requested format.
   - Record every turn/action, final output, timing/metadata, and the rule used to classify the result.
3. Treat system self-reports carefully.
   - Do not turn a generated answer into an unsupported claim about inner beliefs, preferences, or identity.
   - Report the observable behavior under the stated test conditions.
4. Produce artifacts:
   - `raw_transcripts.json` or equivalent raw traces with prompts/actions, outputs, metadata, aliases, and errors.
   - `report.md` with method, table, findings, limitations, and representative evidence.
   - `metadata.json` for the renderer.
   - `report.html` via `scripts/render_report.py`.
5. Verify the artifact before reporting success.
   - Check files exist and are non-empty.
   - Check the HTML contains a title, summary, and expected sections/table.
   - If a local server, model, or process was loaded for the audit, clean it up or verify that no unnecessary process remains.

## Reporting guidance

- Telegram reply should be concise: link/deliver the HTML, include the table or compact summary, and state what was learned.
- Put full detail in the HTML/Markdown, not in the chat wall.
- Be explicit about deduping/exclusions so the user can trust the model count.
