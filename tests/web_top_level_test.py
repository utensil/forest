#!/usr/bin/env -S uv run
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Verify web XSLT top-level structural units (part, chapter, section) and CSS/JS perf contracts.

Run: uv run tests/web_top_level_test.py
Requires xsltproc (libxslt).
"""

from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


def tree_xml(
    address,
    title,
    taxon="",
    numbered="",
    expanded="",
    toc="",
    agent_authored=False,
    top_level="",
    body="",
    root=False,
):
    attrs = ['base-url="/forest/"'] if root else []
    if numbered:
        attrs.append(f'numbered="{numbered}"')
    if expanded:
        attrs.append(f'expanded="{expanded}"')
    if toc:
        attrs.append(f'toc="{toc}"')
    attr_str = (" " + " ".join(attrs)) if attrs else ""
    ns = (
        ' xmlns:fr="http://www.forester-notes.org"'
        ' xmlns:html="http://www.w3.org/1999/xhtml"'
        if root
        else ""
    )
    taxon_xml = f"<fr:taxon>{taxon}</fr:taxon>" if taxon else ""
    meta_parts = []
    if agent_authored:
        meta_parts.append('<fr:meta name="agent-authored">true</fr:meta>')
    if top_level:
        meta_parts.append(f'<fr:meta name="top-level">{top_level}</fr:meta>')
    meta_xml = "".join(meta_parts)
    return (
        f"<fr:tree{ns}{attr_str}>"
        f"<fr:frontmatter>"
        f"<fr:uri>{address}</fr:uri>"
        f"<fr:display-uri>{address}</fr:display-uri>"
        f"<fr:route>/forest/{address}/</fr:route>"
        f'<fr:title text="{title}">{title}</fr:title>'
        f"{taxon_xml}{meta_xml}"
        f"</fr:frontmatter>"
        f"<fr:mainmatter>{body}</fr:mainmatter>"
        f"</fr:tree>"
    )


def render_web(xml_content: str, xsl_dir: Path) -> subprocess.CompletedProcess[str]:
    with tempfile.NamedTemporaryFile("w", suffix=".xml", delete=False) as handle:
        handle.write(xml_content)
        xml_path = Path(handle.name)
    try:
        return subprocess.run(
            [
                "xsltproc",
                "--stringparam",
                "ui_asset_revision",
                "testrev",
                "--path",
                str(xsl_dir),
                str(xsl_dir / "uts-forest.xsl"),
                str(xml_path),
            ],
            capture_output=True,
            text=True,
        )
    finally:
        xml_path.unlink(missing_ok=True)


HAS_XSLT_ENV = shutil.which("xsltproc") is not None and (ROOT / "theme/core.xsl").exists()


class WebTopLevelXsltTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not HAS_XSLT_ENV:
            raise unittest.SkipTest("xsltproc or theme/ submodule not available")
        cls.tmp_dir = Path(tempfile.mkdtemp(prefix="web-top-level-"))
        for xsl in (ROOT / "assets").glob("*.xsl"):
            shutil.copy2(xsl, cls.tmp_dir / xsl.name)
        for xsl in (ROOT / "theme").glob("*.xsl"):
            if not (cls.tmp_dir / xsl.name).exists():
                shutil.copy2(xsl, cls.tmp_dir / xsl.name)

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "tmp_dir"):
            shutil.rmtree(cls.tmp_dir, ignore_errors=True)

    def test_default_section_mode_and_static_perf_classes(self):
        xml = tree_xml(
            "root-0001",
            "Default Suite",
            root=True,
            agent_authored=True,
            body=(
                tree_xml(
                    "sec-0001",
                    "Foundations",
                    agent_authored=True,
                    expanded="false",
                    body=(
                        tree_xml("thm-0001", "First Claim", taxon="Theorem", agent_authored=True, body="<html:p>Body.</html:p>")
                        + tree_xml("thm-0002", "Second Claim", taxon="Proposition", body="<html:p>Body.</html:p>")
                    ),
                )
                + tree_xml("sec-0002", "Second Section", body="<html:p>See <fr:ref uri=\"sec-0001\" href=\"/forest/sec-0001/\"/>.</html:p>")
            ),
        )
        res = render_web(xml, self.tmp_dir)
        self.assertEqual(res.returncode, 0, res.stderr)
        html = res.stdout
        self.assertIn('data-top-level="section"', html)
        self.assertIn('data-structural-unit="section"', html)
        self.assertIn("agent-authored", html)
        self.assertIn("leaf-block", html)
        self.assertIn("structural-block", html)
        self.assertIn('data-expanded="false"', html)
        self.assertIn('data-expanded="true"', html)
        self.assertIn("has-link-buttons", html)
        self.assertIn("1.\xa0</span>Foundations", html)
        self.assertIn("Theorem\xa01.1.\xa0</span>First Claim", html)
        self.assertIn("§\xa01</a>", html)

    def test_chapter_mode(self):
        xml = tree_xml(
            "book-0001",
            "Chapter Book",
            root=True,
            top_level="chapter",
            body=(
                tree_xml(
                    "intro-0001",
                    "Introduction",
                    numbered="false",
                    body=tree_xml("rem-unnum", "Aside", taxon="Remark", body="<html:p>Aside.</html:p>"),
                )
                + tree_xml(
                    "ch-0001",
                    "First Chapter",
                    body=(
                        tree_xml("toc-off", "Hidden Note", toc="false", body="<html:p>Hidden.</html:p>")
                        + tree_xml(
                            "sec-0001",
                            "Opening",
                            body=(
                                '<html:p>Refs: <fr:ref uri="intro-0001" href="/forest/intro-0001/"/>, '
                                '<fr:ref uri="toc-off" href="/forest/toc-off/"/>, '
                                '<fr:ref uri="rem-unnum" href="/forest/rem-unnum/"/>, '
                                '<fr:ref uri="ch-0001" href="/forest/ch-0001/"/>.</html:p>'
                            ),
                        )
                        + tree_xml("thm-0001", "Main Result", taxon="Theorem", body="<html:p>Proof.</html:p>")
                    ),
                )
            ),
        )
        res = render_web(xml, self.tmp_dir)
        self.assertEqual(res.returncode, 0, res.stderr)
        html = res.stdout
        self.assertIn('data-top-level="chapter"', html)
        self.assertIn('data-structural-unit="chapter"', html)
        self.assertIn("Chapter\xa01.\xa0</span>First Chapter", html)
        self.assertIn("1.1.\xa0</span>Opening", html)
        self.assertIn("Theorem\xa01.2.\xa0</span>Main Result", html)
        self.assertIn(">Introduction</a>", html)
        self.assertIn(">Hidden Note</a>", html)
        self.assertIn(">Remark (Aside)</a>", html)
        self.assertIn(">Chapter\xa01</a>", html)

    def test_part_mode_continuous_chapters_and_single_chapter_part(self):
        xml = tree_xml(
            "partbook-0001",
            "Part Book",
            root=True,
            top_level="part",
            body=(
                tree_xml(
                    "intro-0000",
                    "Introduction",
                    numbered="false",
                    body=(
                        tree_xml("lim-0000", "Limitations", body="<html:p>Limits.</html:p>")
                        + tree_xml("conj-0000", "Open Axis", taxon="Conjecture", body="<html:p>Axis.</html:p>")
                    ),
                )
                + tree_xml(
                    "part-0001",
                    "Foundations",
                    expanded="false",
                    body=(
                        tree_xml(
                            "ch-0001",
                            "Alpha",
                            body=(
                                tree_xml(
                                    "sec-0001",
                                    "Core",
                                    body=(
                                        tree_xml("sub-0001", "Deep", body=tree_xml("thm-0001", "Deep Claim", taxon="Theorem", body="<html:p>Ok.</html:p>"))
                                        + tree_xml("thm-0002", "Sibling", taxon="Lemma", body="<html:p>Ok.</html:p>")
                                    ),
                                )
                                + tree_xml("thm-0003", "Direct", taxon="Proposition", body="<html:p>Ok.</html:p>")
                            ),
                        )
                        + tree_xml("ch-0002", "Beta", body="<html:p>Beta.</html:p>")
                    ),
                )
                + tree_xml(
                    "part-0002",
                    "Solo Part",
                    body=tree_xml(
                        "ch-0003",
                        "Single Chapter",
                        body=(
                            "<html:p>Refs: "
                            '<fr:ref uri="lim-0000" href="/forest/lim-0000/"/>; '
                            '<fr:ref uri="part-0001" href="/forest/part-0001/"/>; '
                            '<fr:ref uri="part-0002" href="/forest/part-0002/"/>; '
                            '<fr:ref uri="ch-0001" href="/forest/ch-0001/"/>; '
                            '<fr:ref uri="ch-0003" href="/forest/ch-0003/"/>; '
                            '<fr:ref uri="sec-0001" href="/forest/sec-0001/"/>; '
                            '<fr:ref uri="thm-0001" href="/forest/thm-0001/"/>; '
                            '<fr:link href="/forest/lim-0000/" type="local" display-uri="lim-0000">§ <fr:contextual-number uri="lim-0000" display-uri="lim-0000"/></fr:link>; '
                            '<fr:link href="/forest/part-0001/" type="local" display-uri="part-0001">§ <fr:contextual-number uri="part-0001" display-uri="part-0001"/></fr:link>; '
                            '<fr:link href="/forest/ch-0003/" type="local" display-uri="ch-0003">§ <fr:contextual-number uri="ch-0003" display-uri="ch-0003"/></fr:link>; '
                            '<fr:link href="/forest/conj-0000/" type="local" display-uri="conj-0000">Conjecture <fr:contextual-number uri="conj-0000" display-uri="conj-0000"/></fr:link>.'
                            "</html:p>"
                        ),
                    ),
                )
            ),
        )
        res = render_web(xml, self.tmp_dir)
        self.assertEqual(res.returncode, 0, res.stderr)
        html = res.stdout
        self.assertIn('data-top-level="part"', html)
        self.assertIn('data-structural-unit="part"', html)
        self.assertIn('data-structural-unit="chapter"', html)
        self.assertIn("Part\xa0I.\xa0</span>Foundations", html)
        self.assertIn("Chapter\xa01.\xa0</span>Alpha", html)
        self.assertIn("1.1.\xa0</span>Core", html)
        self.assertIn("1.1.1.\xa0</span>Deep", html)
        self.assertIn("Theorem\xa01.1.1.1.\xa0</span>Deep Claim", html)
        self.assertIn("Proposition\xa01.2.\xa0</span>Direct", html)
        self.assertIn("Chapter\xa02.\xa0</span>Beta", html)
        self.assertIn("Part\xa0II.\xa0</span>Solo Part", html)
        # Single-chapter Part must still number its chapter continuously as Chapter 3.
        self.assertIn("Chapter\xa03.\xa0</span>Single Chapter", html)
        # Cross-references (both legacy fr:ref and Forester 5 fr:link/contextual-number) must match PDF labels 1-to-1.
        self.assertIn(">Limitations</a>", html)
        self.assertIn(">Part\xa0I</a>", html)
        self.assertIn(">Part\xa0II</a>", html)
        self.assertIn(">Chapter\xa01</a>", html)
        self.assertIn(">Chapter\xa03</a>", html)
        self.assertIn(">§\xa01.1</a>", html)
        self.assertIn(">Theorem\xa01.1.1.1</a>", html)
        self.assertIn('href="/forest/lim-0000/" title=" [lim-0000]">Limitations</a>', html)
        self.assertIn('href="/forest/part-0001/" title=" [part-0001]">Part\xa0I</a>', html)
        self.assertIn('href="/forest/ch-0003/" title=" [ch-0003]">Chapter\xa03</a>', html)
        self.assertIn('href="/forest/conj-0000/" title=" [conj-0000]">Conjecture (Open Axis)</a>', html)
        self.assertNotIn("§\xa0I</a>", html)
        self.assertNotIn("§\xa03</a>", html)
        self.assertNotIn("Conjecture\xa0[conj-0000]</a>", html)

    def test_invalid_top_level_fails_fast(self):
        xml = tree_xml("bad-0001", "Bad", root=True, top_level="volume", body="<html:p>x</html:p>")
        res = render_web(xml, self.tmp_dir)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("Unsupported top-level structural unit: volume", res.stderr)


class WebStylePerfContractTest(unittest.TestCase):
    def test_no_css_has_selectors_in_uts_style(self):
        css = (ROOT / "bun/uts-style.css").read_text(encoding="utf-8")
        # Strip comments before checking for :has(
        css_no_comments = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
        self.assertNotIn(":has(", css_no_comments)


if __name__ == "__main__":
    unittest.main()
