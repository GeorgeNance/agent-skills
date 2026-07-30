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


if __name__ == "__main__":
    raise SystemExit(unittest.main())
