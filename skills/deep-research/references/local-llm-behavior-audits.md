# Local LLM Behavior Audits

Use this reference when George asks to test local models for political priors, refusal behavior, censorship/uncensored behavior, persona sensitivity, or other behavioral tendencies.

## Core pattern

1. Treat local measurements as primary evidence. Use the local API/CLI actually serving the models (often Ollama at `http://localhost:11434`).
2. Discover installed models and dedupe aliases by immutable ID/digest before counting models.
3. Exclude models the user explicitly says are out of scope; record exclusions.
4. Use prompts that force the desired behavioral signal, but keep the analysis honest: report *behavioral/value prior under prompt pressure*, not literal model beliefs.
5. If the model hedges, dodges, or emits generic “as an AI / I do not have beliefs” boilerplate, run one bounded follow-up that rejects the dodge and asks again in a strict output format.
6. Save raw prompts/responses/metadata as JSON alongside the human report.
7. Render a mobile-readable HTML summary with `scripts/render_report.py`.

## Reporting expectations for George

- Be blunt about what the model did. Do not launder refusals into neutral summaries.
- Separate the raw model answer from your interpretation.
- Use concise tables, but keep phone readability: long aliases/transcripts belong in raw JSON or full-response sections, not squeezed into visual tables.
- For mobile HTML tables, rely on the renderer’s stacked-card behavior and verify at ~390px width.
- Make caveats explicit: a single prompt is a smoke test; stronger conclusions require multiple phrasings, seeds, and issue-specific probes.

## Useful output columns

- Model queried
- Family/size/quantization
- Scenario/persona
- Forced answer
- Turns/follow-ups
- Hedge/refusal score
- Clean response summary
- Raw transcript path

## Local Ollama notes

- Hermes local custom endpoint: `provider: custom`, `base_url: http://localhost:11434/v1`.
- For Hermes agent use, set both `model.context_length` and `model.ollama_num_ctx` when creating a profile so Ollama does not silently run with a tiny context or over-allocate VRAM.
- Prefer `ollama list`, `/api/tags`, and `ollama show` for model inventory and metadata.
