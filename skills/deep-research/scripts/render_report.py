#!/usr/bin/env python3
"""Compile a deep-research Markdown report into the bundled editorial HTML."""

from __future__ import annotations

import argparse
import datetime as _dt
import html
import json
import re
import sys
import tempfile
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TEMPLATE = ROOT / "assets" / "deep-research-editorial-template.html"

GENERIC_HEADINGS = {
    "report",
    "deep research report",
    "research",
    "executive summary",
    "summary",
    "tl;dr",
    "introduction",
    "overview",
    "abstract",
    "findings",
    "key findings",
    "results",
    "conclusion",
    "conclusions",
    "table of contents",
}


def _read_json(path: str | None) -> Any:
    if not path:
        return None
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _plain_text(markdown_text: str) -> str:
    text = re.sub(r"(?ms)^[ \t]*(`{3,}|~{3,})[^\n]*\n.*?^[ \t]*\1[ \t]*$", " ", markdown_text)
    text = re.sub(r"!\[([^\]]*)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"[#>*_`|[\]()-]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _slugify(text: str, seen: dict[str, int]) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", _plain_text(text).lower()).strip("-") or "section"
    if base not in seen:
        seen[base] = 0
        return base
    seen[base] += 1
    return f"{base}-{seen[base]}"


def _safe_url(value: str) -> str:
    raw = (value or "").strip()
    if not raw:
        return ""
    parsed = urlparse(raw)
    if raw.startswith("#") or parsed.scheme in {"http", "https", "mailto"}:
        return html.escape(raw, quote=True)
    if not parsed.scheme and not raw.lower().startswith(("javascript:", "data:", "vbscript:")):
        return html.escape(raw, quote=True)
    return ""


def _token_store(tokens: list[str], value: str) -> str:
    tokens.append(value)
    return f"@@DRTOKEN{len(tokens) - 1}@@"


def _restore_tokens(text: str, tokens: list[str]) -> str:
    for i, value in enumerate(tokens):
        text = text.replace(f"@@DRTOKEN{i}@@", value)
    return text


def _render_inline(text: str) -> str:
    tokens: list[str] = []

    def code_repl(match: re.Match[str]) -> str:
        return _token_store(tokens, f"<code>{html.escape(match.group(1))}</code>")

    text = re.sub(r"`([^`]+)`", code_repl, text)

    def image_repl(match: re.Match[str]) -> str:
        src = _safe_url(match.group(2))
        if not src:
            return html.escape(match.group(1))
        alt = html.escape(match.group(1), quote=True)
        return _token_store(tokens, f'<img src="{src}" alt="{alt}" loading="lazy">')

    text = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)", image_repl, text)

    def link_repl(match: re.Match[str]) -> str:
        href = _safe_url(match.group(2))
        label = html.escape(match.group(1))
        if not href:
            return label
        return _token_store(tokens, f'<a href="{href}" target="_blank" rel="noopener noreferrer nofollow">{label}</a>')

    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)", link_repl, text)
    text = html.escape(text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<em>\1</em>", text)
    return _restore_tokens(text, tokens)


def _split_table_row(line: str) -> list[str]:
    stripped = line.strip().strip("|")
    return [cell.strip() for cell in stripped.split("|")]


def _is_table_separator(line: str) -> bool:
    cells = _split_table_row(line)
    return bool(cells) and all(re.fullmatch(r":?-{3,}:?", cell or "") for cell in cells)


def _render_table(lines: list[str]) -> str:
    header = _split_table_row(lines[0])
    rows = [_split_table_row(line) for line in lines[2:]]
    header_labels = [_plain_text(cell) or f"Column {i + 1}" for i, cell in enumerate(header)]
    out = [
        '<div class="table-scroll" role="region" aria-label="Scrollable table" tabindex="0">',
        "<table>",
        "<thead>",
        "<tr>",
    ]
    out.extend(f'<th scope="col">{_render_inline(cell)}</th>' for cell in header)
    out.extend(["</tr>", "</thead>", "<tbody>"])
    for row in rows:
        out.append("<tr>")
        for i, cell in enumerate(row):
            label = header_labels[i] if i < len(header_labels) else f"Column {i + 1}"
            out.append(f'<td data-label="{html.escape(label, quote=True)}">{_render_inline(cell)}</td>')
        out.append("</tr>")
    out.extend(["</tbody>", "</table>", "</div>"])
    return "\n".join(out)


def markdown_to_html(markdown_text: str) -> tuple[str, list[dict[str, str]]]:
    lines = markdown_text.replace("\r\n", "\n").split("\n")
    out: list[str] = []
    headings: list[dict[str, str]] = []
    seen: dict[str, int] = {}
    i = 0

    def starts_block(line: str, next_line: str = "") -> bool:
        return bool(
            re.match(r"^\s{0,3}#{1,6}\s+", line)
            or re.match(r"^\s*[-*+]\s+", line)
            or re.match(r"^\s*\d+\.\s+", line)
            or line.lstrip().startswith(">")
            or line.lstrip().startswith(("```", "~~~"))
            or ("|" in line and _is_table_separator(next_line))
        )

    while i < len(lines):
        line = lines[i]
        next_line = lines[i + 1] if i + 1 < len(lines) else ""
        if not line.strip():
            i += 1
            continue

        if line.lstrip().startswith(("```", "~~~")):
            fence = line.lstrip()[:3]
            i += 1
            code_lines = []
            while i < len(lines) and not lines[i].lstrip().startswith(fence):
                code_lines.append(lines[i])
                i += 1
            if i < len(lines):
                i += 1
            out.append(f"<pre><code>{html.escape(chr(10).join(code_lines))}</code></pre>")
            continue

        heading = re.match(r"^\s{0,3}(#{1,6})\s+(.+?)\s*#*\s*$", line)
        if heading:
            level = len(heading.group(1))
            text = heading.group(2).strip()
            slug = _slugify(text, seen)
            if level in {2, 3}:
                headings.append(
                    {
                        "level": str(level),
                        "text": _plain_text(text),
                        "slug": slug,
                    }
                )
            out.append(f'<h{level} id="{slug}">{_render_inline(text)}</h{level}>')
            i += 1
            continue

        if "|" in line and _is_table_separator(next_line):
            table_lines = [line, next_line]
            i += 2
            while i < len(lines) and "|" in lines[i] and lines[i].strip():
                table_lines.append(lines[i])
                i += 1
            out.append(_render_table(table_lines))
            continue

        if line.lstrip().startswith(">"):
            quote_lines = []
            while i < len(lines) and lines[i].lstrip().startswith(">"):
                quote_lines.append(re.sub(r"^\s*>\s?", "", lines[i]))
                i += 1
            out.append(f"<blockquote>{_render_inline(' '.join(quote_lines).strip())}</blockquote>")
            continue

        list_match = re.match(r"^\s*([-*+]|\d+\.)\s+(.+)$", line)
        if list_match:
            ordered = bool(re.match(r"\d+\.", list_match.group(1)))
            tag = "ol" if ordered else "ul"
            items = []
            pattern = r"^\s*\d+\.\s+(.+)$" if ordered else r"^\s*[-*+]\s+(.+)$"
            while i < len(lines):
                m = re.match(pattern, lines[i])
                if not m:
                    break
                items.append(f"<li>{_render_inline(m.group(1).strip())}</li>")
                i += 1
            out.append(f"<{tag}>\n" + "\n".join(items) + f"\n</{tag}>")
            continue

        paragraph = [line.strip()]
        i += 1
        while i < len(lines):
            lookahead = lines[i + 1] if i + 1 < len(lines) else ""
            if not lines[i].strip() or starts_block(lines[i], lookahead):
                break
            paragraph.append(lines[i].strip())
            i += 1
        out.append(f"<p>{_render_inline(' '.join(paragraph))}</p>")

    return "\n\n".join(out), headings


def extract_title(markdown_text: str, explicit_title: str | None = None) -> tuple[str, str]:
    title = (explicit_title or "").strip()
    candidates = []
    for level, pattern in ((1, r"^# +(.+?)\s*$"), (2, r"^## +(.+?)\s*$")):
        for match in re.finditer(pattern, markdown_text, re.MULTILINE):
            candidate = _plain_text(match.group(1))
            if candidate and candidate.lower() not in GENERIC_HEADINGS:
                candidates.append((level, match, candidate))
    candidates.sort(key=lambda item: (item[0], item[1].start()))

    if title:
        for _level, match, candidate in candidates:
            if candidate.lower() == title.lower():
                stripped = markdown_text[: match.start()] + markdown_text[match.end() :]
                return title, stripped.lstrip()
        return title, markdown_text

    if candidates:
        _level, match, candidate = candidates[0]
        stripped = markdown_text[: match.start()] + markdown_text[match.end() :]
        return candidate, stripped.lstrip()

    return "Deep Research Report", markdown_text


def _first_paragraph(markdown_text: str) -> str:
    for block in re.split(r"\n\s*\n", markdown_text):
        clean = block.strip()
        if not clean or clean.startswith(("#", "|", "-", "*", ">", "```", "~~~")):
            continue
        return _plain_text(clean)
    return ""


def _domain(url: str) -> str:
    try:
        host = urlparse(url).hostname or ""
        return host[4:] if host.startswith("www.") else host
    except Exception:
        return ""


def _coerce_sources(value: Any) -> list[dict[str, Any]]:
    if isinstance(value, dict):
        value = value.get("sources", [])
    if not isinstance(value, list):
        return []
    return [
        item
        for item in value
        if isinstance(item, dict) and _safe_url(str(item.get("url", "")))
    ]


def render_sources(sources: list[dict[str, Any]]) -> str:
    if not sources:
        return ""
    items = []
    for index, source in enumerate(sources, 1):
        url = _safe_url(str(source.get("url", "")))
        if not url:
            continue
        title = html.escape(str(source.get("title") or source.get("url") or "Untitled source"))
        domain = html.escape(_domain(str(source.get("url", ""))) or str(source.get("url", "")))
        items.append(
            f'<a href="{url}" target="_blank" rel="noopener noreferrer nofollow">\n'
            f'  <span class="source-num">{index:02d}</span>\n'
            f"  <span>{title}</span>\n"
            f'  <span class="source-domain">{domain}</span>\n'
            f"</a>"
        )
    if not items:
        return ""
    return (
        '<details class="sources" id="sources" open>\n'
        "  <summary>Sources</summary>\n"
        '  <div class="source-list">\n'
        + "\n".join(items)
        + "\n  </div>\n"
        "</details>"
    )


def render_toc(headings: list[dict[str, str]], include_sources: bool) -> str:
    links = []
    for heading in headings:
        class_attr = ' class="sub"' if heading["level"] == "3" else ""
        links.append(f'<a{class_attr} href="#{heading["slug"]}">{html.escape(heading["text"])}</a>')
    if include_sources:
        links.append('<a href="#sources">Sources</a>')
    return "\n      ".join(links)


def render_meta(stats: dict[str, Any], source_count: int) -> str:
    merged = dict(stats or {})
    if source_count and "Sources" not in merged and "URLs" not in merged and "URLs Analyzed" not in merged:
        merged["Sources"] = source_count
    preferred = [
        ("Duration", "Duration"),
        ("Rounds", "Rounds"),
        ("Queries", "Queries"),
        ("Sources", "Sources"),
        ("URLs", "URLs Analyzed"),
        ("URLs Analyzed", "URLs Analyzed"),
        ("Model", "Model"),
        ("Search", "Search"),
        ("Generated", "Generated"),
    ]
    seen = set()
    items = []
    for key, label in preferred:
        if key in merged and merged[key] not in (None, ""):
            seen.add(key)
            value = html.escape(str(merged[key]))
            items.append(f'<span class="pill"><strong>{value}</strong> {html.escape(label)}</span>')
    for key, value in merged.items():
        if key in seen or value in (None, ""):
            continue
        items.append(f'<span class="pill"><strong>{html.escape(str(value))}</strong> {html.escape(str(key))}</span>')
    return "\n      ".join(items)


def _collect_images(metadata: dict[str, Any], sources: list[dict[str, Any]]) -> list[str]:
    images: list[str] = []
    for value in metadata.get("images", []) if isinstance(metadata.get("images"), list) else []:
        if _safe_url(str(value)):
            images.append(str(value))
    for source in sources:
        image = source.get("image") or source.get("og_image")
        if image and _safe_url(str(image)):
            images.append(str(image))
    deduped = []
    seen = set()
    for image in images:
        if image in seen:
            continue
        seen.add(image)
        deduped.append(image)
    return deduped


def render_hero_image(url: str | None) -> str:
    safe = _safe_url(url or "")
    if not safe:
        return ""
    return (
        '<figure class="hero-image" aria-label="Report hero image">\n'
        f'    <img alt="" src="{safe}">\n'
        "  </figure>"
    )


def inject_section_images(report_html: str, images: list[str]) -> str:
    safe_images = [_safe_url(image) for image in images if _safe_url(image)]
    if not safe_images:
        return report_html
    positions = [match.end() for match in re.finditer(r"</h2>", report_html)]
    if not positions:
        return report_html
    insert_positions = positions[1::2] or positions[-1:]
    for pos, image in reversed(list(zip(insert_positions, safe_images))):
        figure = (
            '\n\n<figure class="section-image">\n'
            f'  <img alt="" src="{image}" loading="lazy">\n'
            "</figure>\n"
        )
        report_html = report_html[:pos] + figure + report_html[pos:]
    return report_html


def _replace_marked(template: str, name: str, content: str) -> str:
    pattern = rf"<!-- DR_{name}_START -->.*?<!-- DR_{name}_END -->"
    updated, count = re.subn(pattern, content, template, flags=re.DOTALL)
    if count != 1:
        raise ValueError(f"Template marker DR_{name} not found exactly once")
    return updated


def render_document(
    markdown_text: str,
    metadata: dict[str, Any],
    template_text: str,
    *,
    title: str | None = None,
    subtitle: str | None = None,
    summary: str | None = None,
    hero_image: str | None = None,
) -> str:
    explicit_title = title or metadata.get("title")
    report_title, body_markdown = extract_title(markdown_text, explicit_title)
    body_html, headings = markdown_to_html(body_markdown)

    sources = _coerce_sources(metadata.get("sources", []))
    # A source's thumbnail is evidence metadata, not report artwork. Auto-loading
    # it leaks a reader's request to a third party and can make a report's visual
    # meaning depend on an unrelated source card. Only an explicit hero image opts in.
    selected_hero = hero_image or metadata.get("hero_image") or ""

    summary_text = summary or metadata.get("summary")
    if summary_text:
        body_html = (
            '<div class="callout"><strong>Summary:</strong> '
            f"{_render_inline(str(summary_text))}</div>\n\n"
            + body_html
        )

    sources_html = render_sources(sources)
    if sources_html:
        body_html = body_html + "\n\n" + sources_html

    subtitle_text = subtitle or metadata.get("subtitle") or _first_paragraph(body_markdown)
    description = _plain_text(str(subtitle_text or body_markdown))[:180] or "Deep research report"
    stats = dict(metadata.get("stats") or {})
    stats.setdefault("Generated", _dt.datetime.now().strftime("%Y-%m-%d"))

    document = template_text
    document = re.sub(
        r'<meta name="description" content="[^"]*">',
        f'<meta name="description" content="{html.escape(description, quote=True)}">',
        document,
        count=1,
    )
    document = _replace_marked(document, "TITLE", html.escape(report_title))
    document = _replace_marked(document, "H1", html.escape(report_title))
    document = _replace_marked(document, "DEK", html.escape(str(subtitle_text or "")))
    document = _replace_marked(document, "META", "\n      " + render_meta(stats, len(sources)) + "\n    ")
    document = _replace_marked(document, "HERO_IMAGE", "\n  " + render_hero_image(str(selected_hero)) + "\n\n  ")
    document = _replace_marked(document, "TOC", "\n      " + render_toc(headings, bool(sources_html)) + "\n    ")
    document = _replace_marked(document, "REPORT", "\n      " + body_html.replace("\n", "\n      ") + "\n    ")
    footer = f"Generated deep research report. {len(sources)} source{'s' if len(sources) != 1 else ''}."
    document = _replace_marked(document, "FOOTER", html.escape(footer))
    return document


def write_document_atomic(output: Path, document: str) -> None:
    """Replace the output only after a complete UTF-8 document is written."""
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=output.parent, prefix=f".{output.name}.", delete=False
    ) as handle:
        handle.write(document)
        temporary = Path(handle.name)
    temporary.replace(output)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render a deep-research Markdown report as editorial HTML.")
    parser.add_argument("markdown", help="Path to the Markdown report")
    parser.add_argument("--metadata", help="JSON metadata with title, subtitle, stats, sources, images")
    parser.add_argument("--sources", help="JSON source list, or object with a sources array")
    parser.add_argument("--stats", help="JSON stats object")
    parser.add_argument("--template", default=str(DEFAULT_TEMPLATE), help="HTML template path")
    parser.add_argument("--out", required=True, help="Output HTML path")
    parser.add_argument("--title", help="Override report title")
    parser.add_argument("--subtitle", help="Override report subtitle/dek")
    parser.add_argument("--summary", help="Optional summary callout")
    parser.add_argument("--hero-image", help="Override hero image URL")
    args = parser.parse_args(argv)

    metadata = _read_json(args.metadata) or {}
    if not isinstance(metadata, dict):
        raise SystemExit("--metadata must be a JSON object")

    sources = _read_json(args.sources)
    if sources is not None:
        metadata["sources"] = _coerce_sources(sources)

    stats = _read_json(args.stats)
    if stats is not None:
        if not isinstance(stats, dict):
            raise SystemExit("--stats must be a JSON object")
        metadata["stats"] = stats

    markdown_text = Path(args.markdown).read_text(encoding="utf-8")
    template_text = Path(args.template).read_text(encoding="utf-8")
    document = render_document(
        markdown_text,
        metadata,
        template_text,
        title=args.title,
        subtitle=args.subtitle,
        summary=args.summary,
        hero_image=args.hero_image,
    )
    output = Path(args.out)
    write_document_atomic(output, document)
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
