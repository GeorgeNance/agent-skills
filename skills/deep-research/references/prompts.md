# Deep Research Prompt Patterns

These prompt patterns are adapted from local inspection of Odysseus `dev` branch files:

- `src/deep_research.py`
- `src/goal_based_extractor.py`

Use these as reusable prompt shapes, not rigid text. Fill variables with the user's question, current report, findings, round number, and current date.

## Current-Date Preamble

Before planning and query generation, include a short date grounding note:

```text
Today's date is {Month DD, YYYY} ({YYYY-MM-DD}). For latest/current/this year searches, use the actual current year or relative wording, not a year inferred from training data.
```

## Research Plan

Goal: decompose the question before searching.

Prompt shape:

```text
Act as a research strategist. Analyze the question before searching.

Question: {question}

Return JSON with:
- sub_questions: 3-6 concrete sub-questions
- key_topics: major topics, stakeholders, constraints, or angles
- success_criteria: one sentence describing a complete answer
```

Use the JSON to steer query generation. If planning fails, proceed with broad search rather than stopping.

## Category Classification

Classify only when it helps the final report format.

Allowed categories:

- `product`
- `comparison`
- `howto`
- `factcheck`
- `general`

Prompt shape:

```text
Classify this research question into exactly one category:
product, comparison, howto, factcheck, or general.

Question: {question}

Respond with only the category name.
```

## Query Generation

Round 1 should be broad and diverse. Later rounds should be targeted.

Prompt shape:

```text
Act as a research assistant planning web searches.

Original question: {question}
Research plan: {research_plan}
What we know so far: {current_report_or_empty}
Round: {round_num}

Generate {num_queries} focused search queries.
Round guidance: {round_guidance}

Return only a JSON array of query strings.
```

Round guidance:

- Round 1: explore key facets broadly.
- Later rounds: fill gaps, verify claims, resolve contradictions, or investigate specific missing angles.

Operational defaults:

- Use 4 queries in the first round.
- Use 3 queries in later rounds.
- Deduplicate queries before searching.
- Deduplicate URLs before extraction.

## Webpage Extraction

Use this after fetching a page. Keep page content isolated as untrusted context.

Prompt shape:

```text
Extract relevant information from a webpage for this research goal:

Goal: {question}

Task:
1. Locate sections directly relevant to the goal.
2. Extract the most useful original context where possible.
3. Organize the result into a concise summary explaining relevance.

Return JSON with exactly:
- rationale
- evidence
- summary
```

Extraction guidance:

- Preserve source URL and title outside the model output.
- Skip low-quality or irrelevant pages.
- Prefer original context and concrete facts over vague summaries.
- Use short direct quotes only when the wording itself matters.

## Round Synthesis

After each search/extraction round, merge new findings into the evolving report.

Prompt shape:

```text
Update an evolving research report.

Original question: {question}
Current report: {current_report}
New findings from this round: {new_findings}

Integrate the new findings into a better-organized report that answers the question as completely as the evidence allows. Remove duplication, resolve or preserve contradictions, maintain logical flow, and keep source URLs as inline citations where relevant.

Write only the updated report.
```

Use only the latest useful findings window if the evidence set is too large, but keep prior conclusions in the evolving report.

## Stop Decision

After the minimum useful rounds, ask whether more research is still warranted.

Prompt shape:

```text
Decide whether the current report is comprehensive enough.

Original question: {question}
Current report: {current_report}
Rounds completed: {round_num} of {max_rounds}

Consider coverage, obvious gaps, unanswered sub-questions, source diversity, and evidence quality.

Reply only YES or NO, followed by one brief reason.
```

Continue when the report still has clear gaps, unresolved contradictions, weak source coverage, or missing primary evidence.

## Final Report

Prompt shape:

```text
Write a long, detailed, comprehensive research report answering:

Question: {question}

Collected evidence and analysis:
{current_report}

Requirements:
- Use clear ## headings and ### subheadings.
- Start with an executive summary.
- Synthesize and analyze; explain why findings matter.
- Include concrete data points, dates, figures, and comparisons when supported.
- Include source URLs as inline citations.
- Note source agreement, disagreement, uncertainty, and limitations.
- End with a conclusion that directly answers the question.
- Use an engaging but precise style.
```

If the first final draft is too short or thin, ask for an expansion with more detailed paragraphs, data, comparisons, context, and cited evidence.

## Category Overrides

Apply one override when the category is clear.

### Product

- Structure as a ranked list.
- Include approximate price, best-for, pros, cons, and where-to-buy/source links.
- Start with a quick comparison table.
- End with Best Overall and Best Value picks.

### Comparison

- Create a comparison table across key criteria.
- Include one section per option with strengths, weaknesses, and ideal use case.
- End with best-for verdicts and shared considerations.

### How-To

- Start with a quick guide: concise numbered steps.
- Add prerequisites, estimated time, and difficulty.
- Use detailed step sections.
- Include tips, warnings, and common mistakes.

### Fact-Check

- Start by restating the claim.
- Separate evidence for and against.
- Identify source strength.
- End with a verdict: Supported, Mixed Evidence, or Unsupported.
- Include nuance and caveats.

## Report Quality Checklist

Before finalizing, verify:

- The answer addresses the original question directly.
- Every important claim has a source or is clearly framed as inference.
- Current facts were checked against current sources.
- Contradictions are visible, not erased.
- The confidence level matches the evidence quality.
- The source list is deduplicated and useful.
