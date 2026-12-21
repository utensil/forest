<?xml version="1.0"?>
<!-- SPDX-License-Identifier: CC0-1.0 -->
<xsl:stylesheet version="1.0"
  xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
  xmlns:f="http://www.forester-notes.org"
  xmlns:html="http://www.w3.org/1999/xhtml">

  <xsl:output method="text" encoding="utf-8" indent="yes" doctype-public="" doctype-system="" />

  <!-- AGENT-NOTE: Root \meta{top-level} chooses part, chapter, or section (default). -->
  <xsl:param name="default-top-level" select="'section'" />

  <xsl:variable name="raw-top-level"
    select="normalize-space(translate(/f:tree/f:frontmatter/f:meta[@name='top-level'][1], 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'))" />
  <xsl:variable name="top-level">
    <xsl:choose>
      <xsl:when test="$raw-top-level != ''">
        <xsl:value-of select="$raw-top-level" />
      </xsl:when>
      <xsl:otherwise>
        <xsl:value-of select="$default-top-level" />
      </xsl:otherwise>
    </xsl:choose>
  </xsl:variable>

  <xsl:include href="latex.xsl" />

  <!-- AGENT-NOTE: A resource may recur through expansion; emit its hash once. -->
  <xsl:key name="resource-by-hash" match="f:resource" use="@hash" />

  <xsl:template match="/">
    <xsl:if test="not($top-level = 'section' or $top-level = 'chapter' or $top-level = 'part')">
      <xsl:message terminate="yes">
        <xsl:text>Unsupported top-level structural unit: </xsl:text>
        <xsl:value-of select="$top-level" />
        <xsl:text> (expected part, chapter, or section)</xsl:text>
      </xsl:message>
    </xsl:if>

    <xsl:choose>
      <xsl:when test="$top-level = 'part' or $top-level = 'chapter'">
        <xsl:text>\input{a_book}</xsl:text>
      </xsl:when>
      <xsl:otherwise>
        <xsl:text>\input{an_article}</xsl:text>
      </xsl:otherwise>
    </xsl:choose>

    <xsl:apply-templates select="/f:tree/f:frontmatter" mode="top" />

    <xsl:text>\begin{document}</xsl:text>

    <xsl:for-each select="//f:resource[
      generate-id() = generate-id(key('resource-by-hash', @hash)[1])
    ]">
      <xsl:text>&#xa;</xsl:text>
      <xsl:text>\begin{filecontents*}[overwrite]{</xsl:text>
      <xsl:value-of select="@hash" />
      <xsl:text>.tex}</xsl:text>
      <xsl:text>&#xa;</xsl:text>
      <xsl:text>\documentclass[class=article,crop]{standalone}</xsl:text>
      <xsl:text>&#xa;</xsl:text>
      <xsl:value-of select="f:resource-source[@type='latex' and @part='preamble']" />
      <xsl:text>&#xa;</xsl:text>
      <xsl:text>\begin{document}</xsl:text>
      <xsl:value-of select="f:resource-source[@type='latex' and @part='body']" />
      <xsl:text>\end{document}</xsl:text>
      <xsl:text>&#xa;</xsl:text>
      <xsl:text>\end{filecontents*}</xsl:text>
      <xsl:text>&#xa;</xsl:text>
    </xsl:for-each>

    <xsl:text>&#xa;</xsl:text>
    <xsl:text>\begin{filecontents*}[overwrite]{\jobname.bib}</xsl:text>
    <xsl:text>&#xa;</xsl:text>
    <xsl:apply-templates select="/f:tree/f:backmatter//f:tree[f:frontmatter/f:taxon[text()='Reference']]" />
    <xsl:text>&#xa;</xsl:text>
    <xsl:text>\end{filecontents*}</xsl:text>
    <xsl:text>&#xa;</xsl:text>

    <xsl:choose>
      <xsl:when test="$top-level = 'part'">
        <xsl:text>\pagenumbering{Alph}\maketitle\pagenumbering{roman}\setcounter{tocdepth}{1}\tableofcontents\clearpage\pagenumbering{arabic}\markboth{}{}</xsl:text>
      </xsl:when>
      <xsl:when test="$top-level = 'chapter'">
        <xsl:text>\pagenumbering{Alph}\maketitle\pagenumbering{roman}\setcounter{tocdepth}{2}\tableofcontents\clearpage\pagenumbering{arabic}\markboth{}{}</xsl:text>
      </xsl:when>
      <xsl:otherwise>
        <xsl:text>\maketitle</xsl:text>
      </xsl:otherwise>
    </xsl:choose>

    <xsl:apply-templates select="/f:tree/f:mainmatter" />
    <xsl:if test="count(/f:tree/f:backmatter//f:tree[f:frontmatter/f:taxon[text()='Reference']])>0">
      <!-- https://www.bibtex.com/s/bibliography-style-acmart-acm-reference-format/ -->
      <xsl:text>\bibliographystyle{ACM-Reference-Format}</xsl:text>
      <!-- https://www.bibtex.com/s/bibliography-style-misc-amsalpha/ -->
      <!-- <xsl:text>\bibliographystyle{amsalpha}</xsl:text> -->
      <xsl:text>\bibliography{\jobname.bib}</xsl:text>
    </xsl:if>
    <xsl:text>\printindex</xsl:text>
    <xsl:text>\end{document}</xsl:text>
  </xsl:template>

  <!-- Map depth + root top-level unit to canonical rank:
       0=part, 1=chapter, 2=section, 3=subsection, 4=subsubsection, 5=paragraph, 6+=subparagraph. -->
  <xsl:template match="f:tree[ancestor::f:tree and not(f:frontmatter/f:taxon)]/f:frontmatter/f:title">
    <xsl:variable name="level" select="count(ancestor::f:tree) - 1" />
    <xsl:variable name="offset">
      <xsl:choose>
        <xsl:when test="$top-level = 'part'">-1</xsl:when>
        <xsl:when test="$top-level = 'chapter'">0</xsl:when>
        <xsl:otherwise>1</xsl:otherwise>
      </xsl:choose>
    </xsl:variable>
    <xsl:variable name="rank" select="$level + number($offset)" />
    <xsl:variable name="unnumbered" select="boolean(ancestor::f:tree[@numbered='false' or @toc='false'])" />
    <xsl:variable name="in-toc" select="not(ancestor::f:tree[@toc='false'])" />

    <xsl:choose>
      <xsl:when test="$unnumbered">
        <xsl:choose>
          <xsl:when test="$rank = 0">
            <xsl:text>\part*{</xsl:text>
            <xsl:call-template name="section-title" />
            <xsl:text>}\phantomsection\markboth{</xsl:text>
            <xsl:call-template name="running-header-title" />
            <xsl:text>}{</xsl:text>
            <xsl:call-template name="running-header-title" />
            <xsl:text>}</xsl:text>
            <xsl:if test="$in-toc">
              <xsl:text>\addcontentsline{toc}{part}{</xsl:text>
              <xsl:call-template name="plain-section-title" />
              <xsl:text>}</xsl:text>
            </xsl:if>
          </xsl:when>
          <xsl:when test="$rank = 1">
            <xsl:text>\chapter*{</xsl:text>
            <xsl:call-template name="section-title" />
            <xsl:text>}\phantomsection\markboth{</xsl:text>
            <xsl:call-template name="running-header-title" />
            <xsl:text>}{</xsl:text>
            <xsl:call-template name="running-header-title" />
            <xsl:text>}</xsl:text>
            <xsl:if test="$in-toc">
              <xsl:text>\addcontentsline{toc}{chapter}{</xsl:text>
              <xsl:call-template name="plain-section-title" />
              <xsl:text>}</xsl:text>
            </xsl:if>
          </xsl:when>
          <xsl:when test="$rank = 2">
            <xsl:text>\phantomsection\section*{</xsl:text>
            <xsl:call-template name="section-title" />
            <xsl:text>}</xsl:text>
            <xsl:if test="$in-toc and ($top-level = 'part' or $top-level = 'chapter')">
              <xsl:text>\addcontentsline{toc}{section}{</xsl:text>
              <xsl:call-template name="plain-section-title" />
              <xsl:text>}</xsl:text>
            </xsl:if>
          </xsl:when>
          <xsl:when test="$rank = 3">
            <xsl:text>\phantomsection\subsection*{</xsl:text>
            <xsl:call-template name="section-title" />
            <xsl:text>}</xsl:text>
          </xsl:when>
          <xsl:when test="$rank = 4">
            <xsl:text>\phantomsection\subsubsection*{</xsl:text>
            <xsl:call-template name="section-title" />
            <xsl:text>}</xsl:text>
          </xsl:when>
          <xsl:when test="$rank = 5">
            <xsl:text>\phantomsection\subsubsubsection*{</xsl:text>
            <xsl:call-template name="section-title" />
            <xsl:text>}</xsl:text>
          </xsl:when>
          <xsl:otherwise>
            <xsl:text>\phantomsection\subsubsubsubsection*{</xsl:text>
            <xsl:call-template name="section-title" />
            <xsl:text>}</xsl:text>
          </xsl:otherwise>
        </xsl:choose>
      </xsl:when>
      <xsl:otherwise>
        <xsl:choose>
          <xsl:when test="$rank = 0">
            <xsl:text>\part[{</xsl:text>
            <xsl:call-template name="plain-section-title" />
            <xsl:text>}]{</xsl:text>
            <xsl:call-template name="section-title" />
            <xsl:text>}\forestsetformulasection{part}</xsl:text>
          </xsl:when>
          <xsl:when test="$rank = 1">
            <xsl:text>\chapter[{</xsl:text>
            <xsl:call-template name="plain-section-title" />
            <xsl:text>}]{</xsl:text>
            <xsl:call-template name="section-title" />
            <xsl:text>}\forestsetformulasection{chapter}</xsl:text>
          </xsl:when>
          <xsl:when test="$rank = 2">
            <xsl:text>\section[{</xsl:text>
            <xsl:call-template name="plain-section-title" />
            <xsl:text>}]{</xsl:text>
            <xsl:call-template name="section-title" />
            <xsl:text>}\forestsetformulasection{section}</xsl:text>
          </xsl:when>
          <xsl:when test="$rank = 3">
            <xsl:text>\subsection[{</xsl:text>
            <xsl:call-template name="plain-section-title" />
            <xsl:text>}]{</xsl:text>
            <xsl:call-template name="section-title" />
            <xsl:text>}\forestsetformulasection{subsection}</xsl:text>
          </xsl:when>
          <xsl:when test="$rank = 4">
            <xsl:text>\subsubsection[{</xsl:text>
            <xsl:call-template name="plain-section-title" />
            <xsl:text>}]{</xsl:text>
            <xsl:call-template name="section-title" />
            <xsl:text>}\forestsetformulasection{subsubsection}</xsl:text>
          </xsl:when>
          <xsl:when test="$rank = 5">
            <xsl:text>\subsubsubsection{</xsl:text>
            <xsl:call-template name="section-title" />
            <xsl:text>}\forestsetformulasection{paragraph}</xsl:text>
          </xsl:when>
          <xsl:otherwise>
            <xsl:text>\subsubsubsubsection{</xsl:text>
            <xsl:call-template name="section-title" />
            <xsl:text>}\forestsetformulasection{subparagraph}</xsl:text>
          </xsl:otherwise>
        </xsl:choose>
      </xsl:otherwise>
    </xsl:choose>
  </xsl:template>

  <xsl:template name="plain-section-title">
    <xsl:choose>
      <xsl:when test="html:span[@class='translation-section-title']">
        <xsl:apply-templates select="html:span[@class='translation-section-title']/node()" />
      </xsl:when>
      <xsl:otherwise>
        <xsl:apply-templates />
      </xsl:otherwise>
    </xsl:choose>
  </xsl:template>

  <!-- AGENT-NOTE: Strip fragile links, citations, code listings, and index marks in running headers. -->
  <xsl:template name="running-header-title">
    <xsl:choose>
      <xsl:when test="html:span[@class='translation-section-title']">
        <xsl:apply-templates select="html:span[@class='translation-section-title']/node()" mode="running-header" />
      </xsl:when>
      <xsl:otherwise>
        <xsl:apply-templates mode="running-header" />
      </xsl:otherwise>
    </xsl:choose>
  </xsl:template>

  <xsl:template match="f:tex" mode="running-header">
    <xsl:apply-templates select="." />
  </xsl:template>

  <xsl:template match="html:code" mode="running-header">
    <xsl:text>\texttt{</xsl:text>
    <xsl:value-of select="." />
    <xsl:text>}</xsl:text>
  </xsl:template>

  <xsl:template match="f:link | f:ref | html:span" mode="running-header">
    <xsl:apply-templates mode="running-header" />
  </xsl:template>

  <xsl:template match="text()" mode="running-header">
    <xsl:value-of select="." />
  </xsl:template>

  <!-- AGENT-NOTE: Untyped note trees still carry Lean metadata and need a PDF-visible marker row. -->
  <xsl:template name="section-title">
    <xsl:call-template name="plain-section-title" />
    <xsl:call-template name="lean-marker-metadata">
      <xsl:with-param name="frontmatter" select=".." />
      <xsl:with-param name="continuation" select="true()" />
    </xsl:call-template>
  </xsl:template>

</xsl:stylesheet>
