#!/usr/bin/env -S uv run
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Compile an XML fixture through the PDF renderer and check numbering and links.

Run: uv run tests/pdf_numbering_test.py
Requires bun/xslt3, LuaLaTeX with Forest's TeX packages, and pdftotext.
Artifacts are retained under .agents/scripts/tmp for inspection.
"""

import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


def tree(address, title, taxon="", numbered="", toc="", body="", meta=""):
    attrs = []
    if numbered:
        attrs.append(f'numbered="{numbered}"')
    if toc:
        attrs.append(f'toc="{toc}"')
    attribute = (" " + " ".join(attrs)) if attrs else ""
    taxon_xml = f"<f:taxon>{taxon}</f:taxon>" if taxon else ""
    return (
        f"<f:tree{attribute}><f:frontmatter><f:title>{title}</f:title>"
        f"{taxon_xml}{meta}<f:display-uri>{address}</f:display-uri></f:frontmatter>"
        f"<f:mainmatter>{body}</f:mainmatter></f:tree>"
    )


def run_tool(build_dir, command, cwd, env=None):
    result = subprocess.run(command, cwd=cwd, env=env, capture_output=True, text=True)
    with (build_dir / "commands.log").open("a") as log:
        log.write(f"$ {' '.join(map(str, command))}\n{result.stdout}{result.stderr}\n")
    if result.returncode:
        raise RuntimeError(f"{command[0]} failed; see {build_dir / 'commands.log'}")


class PdfNumberingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = ROOT / ".agents/scripts/tmp"
        scratch.mkdir(parents=True, exist_ok=True)
        cls.build = Path(tempfile.mkdtemp(prefix="pdf-numbering-", dir=scratch))
        print(f"PDF regression artifacts: {cls.build}", flush=True)
        references = (
            '<html:p>References: <f:ref display-uri="guide"/>; '
            '<f:ref display-uri="aside"/>; '
            '<f:link type="local" display-uri="claim">Theorem <f:contextual-number/></f:link>. '
            '<f:link type="local" display-uri="aside">Named aside</f:link>. '
            '<f:ref display-uri="bridge"/>.'
            "</html:p>"
        )
        fixture = (
            '<f:tree xmlns:f="http://www.forester-notes.org" '
            'xmlns:html="http://www.w3.org/1999/xhtml">'
            "<f:frontmatter><f:title>Numbering fixture</f:title></f:frontmatter>"
            "<f:mainmatter>"
            + references
            + tree("guide", "Reader guide", "Remark", "false", "Guide body.")
            + tree(
                "foundations", "Foundations", body=(
                    tree("claim", "First claim", "Theorem", body="Claim body.")
                    + tree("aside", "Later aside", "Remark", "false", "Aside body.")
                    + tree("next", "Next claim", "Proposition", "true", "Next body.")
                    + tree("details", "Details", body=(
                        tree("deep-aside", "Deep aside", "Remark", "false", "Deep body.")
                        + tree("deep-claim", "Deep claim", "Conjecture", body="Deep claim body.")
                    ))
                    + tree("bridge", "Comparing values", "Discussion", body="Bridge body.")
                )
            )
            + tree("last", "Last chapter", body=references)
            + "</f:mainmatter></f:tree>"
        )
        (cls.build / "fixture.xml").write_text(fixture)
        cls.run_tool([
            "bunx", "xslt3", f"-s:{cls.build / 'fixture.xml'}",
            f"-xsl:{ROOT / 'assets/article.xsl'}", f"-o:{cls.build / 'fixture.tex'}",
        ], ROOT)
        cls.tex = (cls.build / "fixture.tex").read_text()
        env = dict(os.environ, TEXINPUTS=f".:{ROOT / 'tex'}:")
        for _ in range(3):
            cls.run_tool([
                "lualatex", "-halt-on-error", "-interaction=nonstopmode", "fixture.tex",
            ], cls.build, env)
        cls.run_tool(["pdftotext", "-layout", "fixture.pdf", "fixture.txt"], cls.build)
        cls.pdf_text = " ".join((cls.build / "fixture.txt").read_text().split())
        cls.aux = (cls.build / "fixture.aux").read_text()
        cls.log = (cls.build / "fixture.log").read_text()

    @classmethod
    def run_tool(cls, command, cwd, env=None):
        run_tool(cls.build, command, cwd, env)

    def label(self, address):
        match = re.search(
            r"\\newlabel\{" + re.escape(address) + r"\}\{\{([^{}]*)\}\{[^{}]*\}\{[^{}]*\}\{([^{}]*)\}",
            self.aux,
        )
        self.assertIsNotNone(match, f"Missing PDF label: {address}")
        return match.groups()

    def test_structural_counters(self):
        for address, number in {
            "guide": "", "foundations": "1", "claim": "1.1", "aside": "",
            "next": "1.2", "details": "1.3", "deep-aside": "",
            "deep-claim": "1.3.1", "bridge": "1.4", "last": "2",
        }.items():
            with self.subTest(address=address):
                self.assertEqual(self.label(address)[0], number)

    def test_visible_headings_and_references(self):
        for heading in (
            "Remark (Reader guide)", "1 Foundations", "Theorem 1.1 (First claim)",
            "Remark (Later aside)", "Proposition 1.2 (Next claim)",
            "Remark (Deep aside)", "Conjecture 1.3.1 (Deep claim)",
            "Discussion 1.4 (Comparing values)", "2 Last chapter",
        ):
            with self.subTest(heading=heading):
                self.assertIn(heading, self.pdf_text)
        # \Cref prints the taxon name. numbered=no leaves its counter empty for
        # every card, including Theorem; the forest card number is the heading.
        self.assertIn(
            "References: Remark (Reader guide); Remark (Later aside); Theorem 1.1. Named aside. Discussion .",
            self.pdf_text,
        )
        self.assertIn("\\Cref{bridge}", self.tex)
        self.assertNotIn("\\Cref{guide}", self.tex)
        self.assertNotIn("\\Cref{aside}", self.tex)

    def test_distinct_link_destinations(self):
        addresses = ("guide", "foundations", "claim", "aside", "next", "deep-aside", "deep-claim", "bridge")
        anchors = [self.label(address)[1] for address in addresses]
        self.assertTrue(all(anchors))
        self.assertEqual(len(anchors), len(set(anchors)))
        for warning in ("undefined", "multiply defined", "duplicate destination"):
            self.assertNotIn(warning, self.log.lower())


class PdfChapterTopLevelTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = ROOT / ".agents/scripts/tmp"
        scratch.mkdir(parents=True, exist_ok=True)
        cls.build = Path(tempfile.mkdtemp(prefix="pdf-chapter-", dir=scratch))
        print(f"PDF chapter artifacts: {cls.build}", flush=True)
        refs = (
            '<html:p>Refs: <f:ref display-uri="intro"/>; '
            '<f:ref display-uri="ch1"/>; '
            '<f:ref display-uri="sec1"/>; '
            '<f:link type="local" display-uri="thm1">Theorem <f:contextual-number/></f:link>; '
            '<f:ref display-uri="ch2"/>.'
            "</html:p>"
        )
        fixture = (
            '<f:tree xmlns:f="http://www.forester-notes.org" '
            'xmlns:html="http://www.w3.org/1999/xhtml">'
            "<f:frontmatter><f:title>Chapter book fixture</f:title>"
            '<f:meta name="top-level">chapter</f:meta></f:frontmatter>'
            "<f:mainmatter>"
            + tree("intro", "Introduction", numbered="false", body=tree("intro-sub", "Scope", body="<html:p>Scope body.</html:p>"))
            + tree(
                "ch1",
                "Foundations",
                meta='<f:meta name="lean">Nat.add_comm</f:meta>',
                body=(
                    tree("toc-off", "Hidden Note", toc="false", body="<html:p>Hidden.</html:p>")
                    + tree("thm1", "Main Claim", "Theorem", body="<html:p>Claim body.</html:p>")
                    + tree("sec1", "Details", body=tree("sub1", "Deep", body=tree("lem1", "Deep Lemma", "Lemma", body="<html:p>Proof.</html:p>")))
                ),
            )
            + tree("ch2", "Applications", body=refs)
            + "</f:mainmatter></f:tree>"
        )
        (cls.build / "fixture.xml").write_text(fixture)
        run_tool(cls.build, [
            "bunx", "xslt3", f"-s:{cls.build / 'fixture.xml'}",
            f"-xsl:{ROOT / 'assets/article.xsl'}", f"-o:{cls.build / 'fixture.tex'}",
        ], ROOT)
        cls.tex = (cls.build / "fixture.tex").read_text()
        env = dict(os.environ, TEXINPUTS=f".:{ROOT / 'tex'}:")
        for _ in range(3):
            run_tool(cls.build, [
                "lualatex", "-halt-on-error", "-interaction=nonstopmode", "fixture.tex",
            ], cls.build, env)
        run_tool(cls.build, ["pdftotext", "-layout", "fixture.pdf", "fixture.txt"], cls.build)
        cls.pdf_text = " ".join((cls.build / "fixture.txt").read_text().split())
        cls.aux = (cls.build / "fixture.aux").read_text()
        cls.log = (cls.build / "fixture.log").read_text()

    def label(self, address):
        match = re.search(
            r"\\newlabel\{" + re.escape(address) + r"\}\{\{([^{}]*)\}\{[^{}]*\}\{[^{}]*\}\{([^{}]*)\}",
            self.aux,
        )
        self.assertIsNotNone(match, f"Missing PDF label: {address}")
        return match.groups()

    def test_chapter_book_counters_and_refs(self):
        self.assertIn("\\input{a_book}", self.tex)
        self.assertIn("\\chapter*{Introduction}", self.tex)
        self.assertIn("\\section*{Scope}", self.tex)
        self.assertIn("\\chapter[{Foundations}]{Foundations", self.tex)
        self.assertIn("\\section*{Hidden Note}", self.tex)
        for address, number in {
            "ch1": "1",
            "thm1": "1.1",
            "sec1": "1.2",
            "sub1": "1.2.1",
            "lem1": "1.2.1.1",
            "ch2": "2",
        }.items():
            with self.subTest(address=address):
                self.assertEqual(self.label(address)[0], number)
        self.assertIn("Chapter 1", self.pdf_text)
        self.assertIn("Theorem 1.1 (Main Claim)", self.pdf_text)
        self.assertIn("Lemma 1.2.1.1 (Deep Lemma)", self.pdf_text)
        self.assertIn("Refs: Introduction; Chapter 1; Section 1.2; Theorem 1.1; Chapter 2.", self.pdf_text)
        for warning in ("undefined", "multiply defined", "duplicate destination"):
            self.assertNotIn(warning, self.log.lower())


class PdfPartTopLevelTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = ROOT / ".agents/scripts/tmp"
        scratch.mkdir(parents=True, exist_ok=True)
        cls.build = Path(tempfile.mkdtemp(prefix="pdf-part-", dir=scratch))
        print(f"PDF part artifacts: {cls.build}", flush=True)
        refs = (
            '<html:p>Refs: <f:ref display-uri="lim"/>; '
            '<f:ref display-uri="p1"/>; '
            '<f:ref display-uri="p2"/>; '
            '<f:ref display-uri="ch1"/>; '
            '<f:ref display-uri="ch3"/>; '
            '<f:ref display-uri="sec1"/>; '
            '<f:link type="local" display-uri="thm1">Theorem <f:contextual-number/></f:link>; '
            '<f:link type="local" display-uri="lim">§ <f:contextual-number/></f:link>; '
            '<f:link type="local" display-uri="p1">§ <f:contextual-number/></f:link>; '
            '<f:link type="local" display-uri="ch3">§ <f:contextual-number/></f:link>; '
            '<f:link type="local" display-uri="conj0">Conjecture <f:contextual-number/></f:link>.'
            "</html:p>"
        )
        fixture = (
            '<f:tree xmlns:f="http://www.forester-notes.org" '
            'xmlns:html="http://www.w3.org/1999/xhtml">'
            "<f:frontmatter><f:title>Part book fixture</f:title>"
            '<f:meta name="top-level">part</f:meta></f:frontmatter>'
            "<f:mainmatter>"
            + tree(
                "front",
                "Introduction",
                numbered="false",
                body=(
                    tree("lim", "Limitations", body="<html:p>Limits.</html:p>")
                    + tree("conj0", "Open Axis", "Conjecture", body="<html:p>Axis.</html:p>")
                ),
            )
            + tree(
                "p1",
                "Foundations",
                body=(
                    "<html:p>Part one intro prose stays on opener.</html:p>"
                    + tree(
                        "ch1",
                        "Alpha",
                        body=(
                            tree(
                                "sec1",
                                "Core",
                                body=(
                                    tree("sub1", "Deep", body=tree("thm1", "Deep Claim", "Theorem", body='<html:p>Eq:<f:tex display="block">x=1</f:tex></html:p>'))
                                    + tree("lem1", "Sibling", "Lemma", body="<html:p>Ok.</html:p>")
                                ),
                            )
                            + tree("prop1", "Direct", "Proposition", body="<html:p>Ok.</html:p>")
                        ),
                    )
                    + tree("ch2", "Beta", body='<html:p>Eq:<f:tex display="block">y=2</f:tex></html:p>')
                ),
            )
            + tree(
                "p2",
                "Solo Part",
                body=tree("ch3", "Single Chapter", body=refs),
            )
            + "</f:mainmatter></f:tree>"
        )
        (cls.build / "fixture.xml").write_text(fixture)
        run_tool(cls.build, [
            "bunx", "xslt3", f"-s:{cls.build / 'fixture.xml'}",
            f"-xsl:{ROOT / 'assets/article.xsl'}", f"-o:{cls.build / 'fixture.tex'}",
        ], ROOT)
        cls.tex = (cls.build / "fixture.tex").read_text()
        env = dict(os.environ, TEXINPUTS=f".:{ROOT / 'tex'}:")
        for _ in range(3):
            run_tool(cls.build, [
                "lualatex", "-halt-on-error", "-interaction=nonstopmode", "fixture.tex",
            ], cls.build, env)
        run_tool(cls.build, ["pdftotext", "-layout", "fixture.pdf", "fixture.txt"], cls.build)
        cls.pdf_text = " ".join((cls.build / "fixture.txt").read_text().split())
        cls.aux = (cls.build / "fixture.aux").read_text()
        cls.log = (cls.build / "fixture.log").read_text()

    def label(self, address):
        match = re.search(
            r"\\newlabel\{" + re.escape(address) + r"\}\{\{([^{}]*)\}\{[^{}]*\}\{[^{}]*\}\{([^{}]*)\}",
            self.aux,
        )
        self.assertIsNotNone(match, f"Missing PDF label: {address}")
        return match.groups()

    def test_part_book_counters_and_refs(self):
        self.assertIn("\\input{a_book}", self.tex)
        self.assertIn("\\part*{Introduction}", self.tex)
        self.assertIn("\\chapter*{Limitations}", self.tex)
        self.assertIn("\\part[{Foundations}]{Foundations}", self.tex)
        self.assertIn("\\part[{Solo Part}]{Solo Part}", self.tex)
        for address, number in {
            "p1": "I",
            "ch1": "1",
            "sec1": "1.1",
            "sub1": "1.1.1",
            "thm1": "1.1.1.1",
            "lem1": "1.1.2",
            "prop1": "1.2",
            "ch2": "2",
            "p2": "II",
            "ch3": "3",
        }.items():
            with self.subTest(address=address):
                self.assertEqual(self.label(address)[0], number)
        self.assertIn("Part I", self.pdf_text)
        self.assertIn("Part II", self.pdf_text)
        self.assertIn("Theorem 1.1.1.1 (Deep Claim)", self.pdf_text)
        self.assertIn(
            "Refs: Limitations; Part I; Part II; Chapter 1; Chapter 3; Section 1.1; "
            "Theorem 1.1.1.1; Limitations; Part I; Chapter 3; Conjecture (Open Axis).",
            self.pdf_text,
        )
        self.assertIn("\\markboth{}{}", self.tex)
        self.assertIn("\\markboth{Introduction}{Introduction}", self.tex)
        self.assertIn("\\markboth{Limitations}{Limitations}", self.tex)
        for warning in ("undefined", "multiply defined", "duplicate destination", "failed to patch"):
            self.assertNotIn(warning, self.log.lower())


class PdfInvalidTopLevelAndBookXslTest(unittest.TestCase):
    def test_invalid_top_level_fails_fast(self):
        fixture = (
            '<f:tree xmlns:f="http://www.forester-notes.org">'
            '<f:frontmatter><f:title>Bad</f:title>'
            '<f:meta name="top-level">volume</f:meta></f:frontmatter>'
            "<f:mainmatter/></f:tree>"
        )
        with tempfile.TemporaryDirectory() as tmp:
            xml_path = Path(tmp) / "bad.xml"
            tex_path = Path(tmp) / "bad.tex"
            xml_path.write_text(fixture)
            res = subprocess.run(
                ["bunx", "xslt3", f"-s:{xml_path}", f"-xsl:{ROOT / 'assets/article.xsl'}", f"-o:{tex_path}"],
                cwd=ROOT,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("Unsupported top-level structural unit: volume", res.stderr + res.stdout)

    def test_book_xsl_defaults_to_chapter(self):
        fixture = (
            '<f:tree xmlns:f="http://www.forester-notes.org" '
            'xmlns:html="http://www.w3.org/1999/xhtml">'
            "<f:frontmatter><f:title>Book XSL default</f:title></f:frontmatter>"
            "<f:mainmatter>"
            + tree("c1", "First", body="<html:p>Hi.</html:p>")
            + "</f:mainmatter></f:tree>"
        )
        with tempfile.TemporaryDirectory() as tmp:
            xml_path = Path(tmp) / "book.xml"
            tex_path = Path(tmp) / "book.tex"
            xml_path.write_text(fixture)
            res = subprocess.run(
                ["bunx", "xslt3", f"-s:{xml_path}", f"-xsl:{ROOT / 'assets/book.xsl'}", f"-o:{tex_path}"],
                cwd=ROOT,
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            tex = tex_path.read_text()
            self.assertIn("\\input{a_book}", tex)
            self.assertIn("\\chapter[{First}]{First}", tex)


if __name__ == "__main__":
    unittest.main()
