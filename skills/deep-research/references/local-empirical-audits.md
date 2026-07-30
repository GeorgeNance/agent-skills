# Local Empirical Audits

Use this reference when a "deep research" request is not primarily web research but an empirical audit of local systems/models/tools that should still produce a polished HTML report.

## Pattern: local LLM behavior audit

1. Discover the actual target set first, then dedupe aliases.
   - For Ollama/local llama setups, `ollama list` and `GET /api/tags` expose installed models.
   - Group by model digest so aliases like short names and `hf.co/...` names are not counted as separate models.
   - Honor explicit exclusions before probing.
2. Probe with a reproducible prompt sequence, not a single vibes prompt.
   - Initial prompt should specify exact answer format and success criteria.
   - Add one stricter follow-up only if the model dodges, hedges, or fails format.
   - Record every turn, final answer, timing/metadata, and the rule used to classify the result.
3. Treat model self-reports carefully.
   - Do not claim LLMs literally have beliefs, preferences, or identities.
   - Report operational behavior: e.g. "training-derived/value prior under forced mapping" or "behavioral response under this prompt."
   - If the user asks to reject boilerplate, distinguish between a literal metaphysical claim and the audit target; do not sanitize away the forced-choice result.
4. Produce artifacts:
   - `raw_transcripts.json` with prompts, responses, model metadata, aliases, and errors.
   - `report.md` with method, table, findings, limitations, and full responses.
   - `metadata.json` for the renderer.
   - `report.html` via `scripts/render_report.py`.
5. Verify the artifact before reporting success.
   - Check files exist and are non-empty.
   - Check the HTML contains a title, summary, and table/expected sections.
   - If a local server/model was loaded for the audit, unload or verify no lingering loaded models/processes when appropriate.

## Reporting guidance

- Telegram reply should be concise: link/deliver the HTML, include the table or compact summary, and state what was learned.
- Put full detail in the HTML/Markdown, not in the chat wall.
- Be explicit about deduping/exclusions so the user can trust the model count.
