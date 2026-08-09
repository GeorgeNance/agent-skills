import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "render_report.py"


def load_renderer():
    spec = importlib.util.spec_from_file_location("render_report", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class RenderReportTest(unittest.TestCase):
    def test_compiles_markdown_metadata_and_sources_into_template(self):
        renderer = load_renderer()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            markdown_path = tmp_path / "report.md"
            metadata_path = tmp_path / "metadata.json"
            output_path = tmp_path / "report.html"

            markdown_path.write_text(
                """# The Future of Useful Research

This first paragraph becomes the fallback description.

## Executive Summary

The report should keep [citations](https://example.com/report) close to claims.

## Evidence Table

| Option | Strength | Tradeoff |
| --- | --- | --- |
| Compiled HTML | Predictable structure | Needs a renderer |

<script>alert("buried alive")</script>
""",
                encoding="utf-8",
            )
            metadata_path.write_text(
                json.dumps(
                    {
                        "subtitle": "Compiled from Markdown, not hand-filled HTML.",
                        "summary": "Agents write research; the renderer handles the page.",
                        "stats": {
                            "Duration": "12.4s",
                            "Rounds": 3,
                            "Model": "GPT-5",
                        },
                        "hero_image": "https://example.com/explicit-hero.jpg",
                        "sources": [
                            {
                                "title": "Example Report",
                                "url": "https://example.com/report",
                                "image": "https://example.com/hero.jpg",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )

            exit_code = renderer.main(
                [
                    str(markdown_path),
                    "--metadata",
                    str(metadata_path),
                    "--out",
                    str(output_path),
                ]
            )

            self.assertEqual(exit_code, 0)
            html = output_path.read_text(encoding="utf-8")

        self.assertIn("<title>The Future of Useful Research</title>", html)
        self.assertIn("<h1>The Future of Useful Research</h1>", html)
        self.assertIn("Compiled from Markdown, not hand-filled HTML.", html)
        self.assertIn('<a href="#executive-summary">Executive Summary</a>', html)
        self.assertIn('<h2 id="executive-summary">Executive Summary</h2>', html)
        self.assertIn("<table>", html)
        self.assertIn('<th scope="col">Option</th>', html)
        self.assertIn('<details class="sources" id="sources" open>', html)
        self.assertIn("example.com", html)
        self.assertIn("activeTocId", html)
        self.assertIn("https://example.com/explicit-hero.jpg", html)
        self.assertNotIn("https://example.com/hero.jpg", html)
        self.assertIn('Content-Security-Policy', html)
        self.assertIn('href="#report-content">Skip to report</a>', html)
        self.assertIn('id="report-content" class="report"', html)
        self.assertIn('rel="noopener noreferrer nofollow"', html)
        self.assertIn('.toc-scroll-indicator.is-visible', html)
        self.assertIn('scrollbar-width: none', html)
        self.assertIn('toc-scroll-indicator', html)
        self.assertIn('position: fixed', html)
        self.assertIn('document.body.append(indicator)', html)
        self.assertIn('indicator.style.left = `${tocRect.right - 8}px`', html)
        self.assertIn('transition: opacity 140ms ease-out', html)
        self.assertIn('scheduleTocIndicatorUpdate', html)
        self.assertIn('indicator.classList.add("is-visible")', html)
        self.assertNotIn('padding-left: 1rem', html)
        self.assertIn('updateTocIndicator', html)
        self.assertIn('tocScrollTimer', html)
        self.assertNotIn("<script>alert", html)
        self.assertIn("&lt;script&gt;alert", html)

    def test_rendered_report_includes_accessible_dependency_free_lightbox(self):
        renderer = load_renderer()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            markdown_path = tmp_path / "report.md"
            output_path = tmp_path / "report.html"
            markdown_path.write_text(
                """# Illustrated Research

![Factory workers](https://example.com/workers.jpg)

*Workers outside the factory, 1912.*

![Town center](https://example.com/town.jpg)
""",
                encoding="utf-8",
            )

            exit_code = renderer.main(
                [str(markdown_path), "--out", str(output_path)]
            )

            self.assertEqual(exit_code, 0)
            html = output_path.read_text(encoding="utf-8")

        self.assertIn('id="image-lightbox"', html)
        self.assertIn('lightbox-close', html)
        self.assertIn('lightbox-prev', html)
        self.assertIn('lightbox-next', html)
        self.assertIn('class="lightbox-caption"', html)
        self.assertIn('class="lightbox-count"', html)
        self.assertIn('aria-modal="true"', html)
        self.assertIn('aria-label="Previous image"', html)
        self.assertIn('aria-label="Next image"', html)
        self.assertEqual(html.count('class="lightbox-icon"'), 3)
        self.assertIn('.lightbox-button .lightbox-icon', html)
        self.assertIn('display: block;', html)
        self.assertIn('lightbox.showModal()', html)
        self.assertIn('event.key === "ArrowLeft"', html)
        self.assertIn('event.key === "ArrowRight"', html)
        self.assertIn('event.key === "Enter" || event.key === " "', html)
        self.assertIn('lightboxImages.forEach', html)
        self.assertIn('image.tabIndex = 0', html)
        self.assertIn('image.setAttribute("role", "button")', html)
        self.assertIn('if (event.target === lightbox)', html)
        self.assertIn('event.target.classList.contains("lightbox-stage")', html)
        self.assertIn('event.target.classList.contains("lightbox-shell")', html)
        self.assertIn('.lightbox-meta { grid-template-columns: 1fr; padding: 0; }', html)
        self.assertIn('.lightbox-count { grid-row: 1; text-align: center; }', html)
        self.assertNotIn('cdn.jsdelivr.net', html)
        self.assertNotIn('unpkg.com', html)


if __name__ == "__main__":
    raise SystemExit(unittest.main())
