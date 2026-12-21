<?xml version="1.0"?>
<!-- SPDX-License-Identifier: CC0-1.0 -->
<xsl:stylesheet version="1.0"
    xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
    xmlns:beamer="http://ctan.org/pkg/beamer"
    xmlns:indenting="jonmsterling:indenting"
    xmlns:fr="http://www.forester-notes.org"
    xmlns:html="http://www.w3.org/1999/xhtml"
>

    <!-- Forester 5 adds root context to nested translation section titles. -->
    <xsl:template match="fr:title[html:span[@class='translation-section-title']]">
        <xsl:apply-templates select="html:span[@class='translation-section-title']/node()" />
    </xsl:template>

    <!-- AGENT-NOTE: Keep the taxon and contextual number inside one link, matching Part/Chapter/unnumbered titles. -->
    <xsl:template
        match="fr:link[@href][fr:contextual-number][not(parent::html:span[@class='link-reference-full'])]">
        <xsl:variable name="in-backmatter" select="boolean(ancestor::fr:backmatter)" />
        <xsl:variable name="target-tree" select="key('tree-with-uri', fr:contextual-number[1]/@uri)[1]" />
        <xsl:variable name="is-bare-section-ref"
            select="count(node()) = 2 and normalize-space(translate(text()[1], '&#160;', ' ')) = '§'" />
        <xsl:variable name="target-unit">
            <xsl:if test="$target-tree">
                <xsl:call-template name="structural-unit">
                    <xsl:with-param name="node" select="$target-tree" />
                </xsl:call-template>
            </xsl:if>
        </xsl:variable>
        <span class="link {@type}">
            <a href="{@href}">
                <xsl:attribute name="title">
                    <xsl:value-of select="@title" />
                    <xsl:if test="@display-uri">
                        <xsl:text> [</xsl:text>
                        <xsl:value-of select="@display-uri" />
                        <xsl:text>]</xsl:text>
                    </xsl:if>
                </xsl:attribute>
                <xsl:choose>
                    <xsl:when test="$target-tree and not($in-backmatter) and $target-tree/ancestor-or-self::fr:tree[@numbered='false' or @toc='false'] and $target-tree/fr:frontmatter/fr:taxon and not($target-tree/fr:frontmatter/fr:taxon = 'Proof')">
                        <xsl:value-of select="$target-tree/fr:frontmatter/fr:taxon" />
                        <xsl:if test="$target-tree/fr:frontmatter/fr:title">
                            <xsl:text> (</xsl:text>
                            <xsl:apply-templates select="$target-tree/fr:frontmatter/fr:title" />
                            <xsl:text>)</xsl:text>
                        </xsl:if>
                    </xsl:when>
                    <xsl:when test="$target-tree and not($in-backmatter) and $is-bare-section-ref and not($target-tree/fr:frontmatter/fr:taxon) and $target-tree/ancestor-or-self::fr:tree[@numbered='false' or @toc='false'] and $target-tree/fr:frontmatter/fr:title">
                        <xsl:apply-templates select="$target-tree/fr:frontmatter/fr:title" />
                    </xsl:when>
                    <xsl:when test="$target-tree and not($in-backmatter) and $is-bare-section-ref and not($target-tree/fr:frontmatter/fr:taxon) and $target-unit = 'part'">
                        <xsl:text>Part&#160;</xsl:text>
                        <xsl:apply-templates select="fr:contextual-number" />
                    </xsl:when>
                    <xsl:when test="$target-tree and not($in-backmatter) and $is-bare-section-ref and not($target-tree/fr:frontmatter/fr:taxon) and $target-unit = 'chapter'">
                        <xsl:text>Chapter&#160;</xsl:text>
                        <xsl:apply-templates select="fr:contextual-number" />
                    </xsl:when>
                    <xsl:otherwise>
                        <xsl:apply-templates />
                    </xsl:otherwise>
                </xsl:choose>
            </a>
        </span>
    </xsl:template>

    <xsl:template
        match="fr:link[@href][fr:contextual-number][not(parent::html:span[@class='link-reference-full'])]//text()">
        <xsl:value-of select="." />
    </xsl:template>

    <!-- <xsl:template name="numbered-taxon">
        <span class="taxon">
            <xsl:apply-templates select="fr:taxon" />
            <xsl:if test="count(ancestor::*) > 1 and (not(ancestor-or-selfr::fr:tree[@numbered='false' or
    @toc='false']) and count(../../fr:tree) >= 1) or fr:number">
                <xsl:if test="fr:taxon">
                    <xsl:text>&#160;</xsl:text>
                </xsl:if>
                <xsl:choose>
                    <xsl:when test="fr:number">
                        <xsl:value-of select="fr:number" />
                    </xsl:when>
                    <xsl:otherwise>
                        <xsl:number format="1.1" count="fr:tree[ancestor::fr:tree and not(@toc='false') and
    not(@numbered='false')]" level="multiple" />
                    </xsl:otherwise>
                </xsl:choose>
                <xsl:text>.&#160;</xsl:text>
            </xsl:if>
        </span>
    </xsl:template> -->

    <xsl:template name="splitlean">
        <xsl:param name="pText" select="." />
        <xsl:param name="sep" select="." />
        <xsl:param name="base" />
        <xsl:param name="suffix" select="''" />
        <xsl:param name="short" select="false()" />
        <xsl:if test="string-length($pText)">
            <xsl:variable name="marker" select="normalize-space(substring-before(concat($pText,$sep),$sep))" />
            <xsl:if test="not($pText=.)">
                <!-- <xsl:text>,</xsl:text> -->
            </xsl:if>
            <a target="_blank"
                href="{$base}{$marker}{$suffix}">
                <!-- <xsl:text>L∃∀N</xsl:text> -->
                <xsl:choose>
                    <xsl:when test="$short">
                        <xsl:call-template name="lean-short-name">
                            <xsl:with-param name="name" select="$marker" />
                        </xsl:call-template>
                    </xsl:when>
                    <xsl:otherwise>
                        <xsl:value-of select="$marker" />
                    </xsl:otherwise>
                </xsl:choose>
            </a>
            <xsl:call-template name="splitlean">
                <xsl:with-param name="pText" select="substring-after($pText, $sep)" />
                <xsl:with-param name="sep" select="$sep" />
                <xsl:with-param name="base" select="$base" />
                <xsl:with-param name="suffix" select="$suffix" />
                <xsl:with-param name="short" select="$short" />
            </xsl:call-template>
        </xsl:if>
    </xsl:template>

    <xsl:template name="lean-short-name">
        <xsl:param name="name" />
        <xsl:choose>
            <xsl:when test="contains($name, '.')">
                <xsl:call-template name="lean-short-name">
                    <xsl:with-param name="name" select="substring-after($name, '.')" />
                </xsl:call-template>
            </xsl:when>
            <xsl:otherwise>
                <xsl:value-of select="$name" />
            </xsl:otherwise>
        </xsl:choose>
    </xsl:template>

    <xsl:template match="fr:meta[@name='lean']">
        <span class="meta-lean" tabindex="0" aria-label="Lean formalization links">
            <div class="meta-lean-list">
                <xsl:call-template name="splitlean">
                    <xsl:with-param name="pText" select="." />
                    <xsl:with-param name="sep" select="','" />
                    <xsl:with-param name="base" select="'https://leanprover-community.github.io/mathlib4_docs/find/#doc/'" />
                </xsl:call-template>
            </div>
            <!-- <span class="meta-lean-symbol">✓</span> -->
            <span class="meta-lean-symbol">L∃∀N</span>
        </span>
    </xsl:template>

    <xsl:template match="fr:meta[@name='lean-tauceti']">
        <span class="meta-lean" tabindex="0" aria-label="Lean formalization links">
            <div class="meta-lean-list">
                <xsl:call-template name="splitlean">
                    <xsl:with-param name="pText" select="." />
                    <xsl:with-param name="sep" select="','" />
                    <xsl:with-param name="base" select="'https://taucetiproject.github.io/TauCeti/docs/find/#doc/'" />
                    <xsl:with-param name="short" select="true()" />
                </xsl:call-template>
            </div>
            <span class="meta-lean-symbol">L∃∀N</span>
        </span>
    </xsl:template>

    <xsl:template match="fr:meta[@name='lean-connes']">
        <span class="meta-lean" tabindex="0" aria-label="Connes Lean formalization links">
            <div class="meta-lean-list">
                <xsl:call-template name="splitlean">
                    <xsl:with-param name="pText" select="." />
                    <xsl:with-param name="sep" select="','" />
                    <xsl:with-param name="base" select="'https://utensil.github.io/connes-rigidity/docs/find/#doc/'" />
                    <xsl:with-param name="short" select="true()" />
                </xsl:call-template>
            </div>
            <span class="meta-lean-symbol">L∃∀N</span>
        </span>
    </xsl:template>

    <!-- Forest and the Connes reference share a GitHub Pages origin. Keep
         declaration fragments intact instead of routing this sibling site as
         a local Forest tree. -->
    <xsl:template
        match="fr:link[@type='external'][starts-with(@href, 'https://utensil.github.io/connes-rigidity/docs/find/#doc/')]"
        priority="20">
        <span class="link external">
            <a href="{@href}">
                <xsl:copy-of select="node()" />
            </a>
        </span>
    </xsl:template>

    <!-- Override the addr template -->
    <xsl:template match="fr:display-uri" priority="10">
        <a class="slug" href="{../fr:route}">
            <xsl:text>[</xsl:text>
            <xsl:value-of select="." />
            <xsl:text>]</xsl:text>
        </a>
        <!-- uts-begin -->
        <xsl:variable name="has-buttons"
            select="boolean((../fr:display-uri = /fr:tree/fr:frontmatter/fr:display-uri) or ../fr:meta[@name='pdf' or @name='lean' or @name='lean-tauceti' or @name='lean-connes'])" />
        <div>
            <xsl:attribute name="class">
                <xsl:text>link-buttons</xsl:text>
                <xsl:if test="$has-buttons">
                    <xsl:text> has-link-buttons</xsl:text>
                </xsl:if>
            </xsl:attribute>
            <!-- : Add the source link to the source of the tree, only works for my own forest -->
            <xsl:if test="../fr:display-uri=/fr:tree/fr:frontmatter/fr:display-uri">
                <xsl:choose>
                    <xsl:when test="../fr:taxon[text()='Person']">
                        <a class="link-button link-source" title="source"
                            href="https://github.com/utensil/forest/blob/main/trees/people/{../fr:display-uri}.tree">
                            <xsl:text>✍️</xsl:text>
                            <span>source</span>
                        </a>
                    </xsl:when>
                    <xsl:when test="../fr:taxon[text()='Reference']">
                        <a class="link-button link-source" title="source" target="_blank"
                            href="https://github.com/utensil/forest/blob/main/trees/refs/{../fr:display-uri}.tree">
                            <xsl:text>✍️</xsl:text>
                            <span>source</span>
                        </a>
                    </xsl:when>
                    <xsl:when test="../fr:taxon[text()='Proof']">
                        <a class="link-button link-source" title="source" target="_blank"
                            href="https://github.com/utensil/forest/blob/main/trees/{../../fr:backmatter/fr:context/fr:tree/fr:frontmatter/fr:display-uri}.tree">
                            <xsl:text>✍️</xsl:text>
                            <span>source</span>
                        </a>
                    </xsl:when>
                    <xsl:otherwise>
                        <a class="link-button link-source" title="source" target="_blank"
                            href="https://github.com/utensil/forest/blob/main/trees/{../fr:display-uri}.tree">
                            <xsl:text>✍️</xsl:text>
                            <span>source</span>
                        </a>
                    </xsl:otherwise>
                </xsl:choose>
            </xsl:if>
            <xsl:if test="../fr:meta[@name='pdf']">
                <a target="_blank" title="PDF" class="link-button link-pdf" href="{/fr:tree/@base-url}{../fr:display-uri}.pdf">
                    📄<span>PDF</span></a>
            </xsl:if>
            <xsl:if test="../fr:meta[@name='lean' or @name='lean-tauceti' or @name='lean-connes']">
                <xsl:apply-templates select="../fr:meta[@name='lean' or @name='lean-tauceti' or @name='lean-connes']" />
            </xsl:if>
            <xsl:if test="../fr:display-uri=/fr:tree/fr:frontmatter/fr:display-uri and ../fr:meta[@name='multilang']">
                <a id="langblock-toggle" class="link-button" href="javascript:void(0)"
                    title="Show hidden languages">🌎</a>
            </xsl:if>
            <!-- AGENT-NOTE: This provenance mark is intentionally web-only; PDF output stays unchanged. -->
            <xsl:if test="../fr:meta[@name='agent-authored'][not(normalize-space(.)='false')]">
                <span class="agent-authored-watermark" role="note" aria-label="Agent drafted"
                    title="Agent drafted">
                    <span class="agent-authored-watermark-label" aria-hidden="true">
                        <span>AGENT</span>
                        <span>DRAFTED</span>
                    </span>
                </span>
            </xsl:if>
        </div>
        <!-- uts-end -->
    </xsl:template>

    <!-- uts-begin: Override embeded-tex to be injected SVG to support dark theme, resize etc. -->
    <xsl:template match="fr:embedded-tex">
        <center>
            <img src="resources/{@hash}.svg" class="embedded-tex-svg" />
            <!-- <img src="resources/{@hash}.svg" onload="SVGInject(this)"
            class="embedded-tex-svg"/> -->
        </center>
    </xsl:template>
    <!-- uts-end -->


    <!-- AGENT-NOTE: Map root \meta{top-level} (part|chapter|section) to web structural units, numbering, and refs. -->
    <xsl:template name="structural-unit">
        <xsl:param name="node" select="." />
        <xsl:if test="not($node/fr:frontmatter/fr:taxon) and $node/ancestor::fr:tree and not($node/ancestor::fr:backmatter)">
            <xsl:variable name="depth" select="count($node/ancestor::fr:tree)" />
            <xsl:variable name="offset">
                <xsl:choose>
                    <xsl:when test="$top-level = 'part'">-1</xsl:when>
                    <xsl:when test="$top-level = 'chapter'">0</xsl:when>
                    <xsl:otherwise>1</xsl:otherwise>
                </xsl:choose>
            </xsl:variable>
            <xsl:variable name="rank" select="$depth + number($offset)" />
            <xsl:choose>
                <xsl:when test="$rank = 0">part</xsl:when>
                <xsl:when test="$rank = 1">chapter</xsl:when>
                <xsl:when test="$rank = 2">section</xsl:when>
                <xsl:when test="$rank = 3">subsection</xsl:when>
                <xsl:when test="$rank = 4">subsubsection</xsl:when>
                <xsl:when test="$rank = 5">paragraph</xsl:when>
                <xsl:otherwise>subparagraph</xsl:otherwise>
            </xsl:choose>
        </xsl:if>
    </xsl:template>

    <xsl:template name="chapter-number-in-part">
        <!-- Context: a depth-2 tree (child of a depth-1 Part). O(chapters) via preceding-sibling instead of O(all-nodes) level="any". -->
        <xsl:value-of
            select="1 + count(preceding-sibling::fr:tree[not(@toc='false' or @numbered='false')]) + count(../parent::fr:tree/preceding-sibling::fr:tree[not(@toc='false' or @numbered='false')]/fr:mainmatter/fr:tree[not(@toc='false' or @numbered='false')])" />
    </xsl:template>

    <xsl:template name="tree-number-string">
        <xsl:choose>
            <xsl:when test="$top-level = 'part'">
                <xsl:variable name="depth" select="count(ancestor::fr:tree)" />
                <xsl:choose>
                    <xsl:when test="$depth = 1">
                        <xsl:number format="I"
                            count="fr:tree[not(@toc='false' or @numbered='false')]"
                            level="single" />
                    </xsl:when>
                    <xsl:when test="$depth = 2">
                        <xsl:call-template name="chapter-number-in-part" />
                    </xsl:when>
                    <xsl:otherwise>
                        <xsl:for-each select="ancestor::fr:tree[count(ancestor::fr:tree) = 2]">
                            <xsl:call-template name="chapter-number-in-part" />
                        </xsl:for-each>
                        <xsl:text>.</xsl:text>
                        <xsl:number format="1.1" level="multiple"
                            from="/fr:tree/fr:mainmatter/fr:tree/fr:mainmatter/fr:tree"
                            count="fr:tree[ancestor::fr:tree[ancestor::fr:tree[ancestor::fr:tree]] and not(@toc='false' or @numbered='false')]" />
                    </xsl:otherwise>
                </xsl:choose>
            </xsl:when>
            <xsl:otherwise>
                <xsl:number format="1.1"
                    count="fr:tree[ancestor::fr:tree and (not(@toc='false' or @numbered='false'))]"
                    level="multiple" />
            </xsl:otherwise>
        </xsl:choose>
    </xsl:template>

    <xsl:template match="fr:tree" mode="tree-taxon-with-number">
        <xsl:param name="suffix" select="''" />
        <xsl:param name="taxon" select="fr:frontmatter/fr:taxon" />
        <xsl:param name="number" select="fr:frontmatter/fr:number" />
        <xsl:param name="fallback-number" />
        <xsl:param name="in-backmatter" select="ancestor::fr:backmatter" />

        <xsl:variable name="tree-is-root" select="not(parent::*)" />
        <xsl:variable name="depth" select="count(ancestor::fr:tree)" />
        <xsl:variable name="structural-unit">
            <xsl:call-template name="structural-unit" />
        </xsl:variable>

        <xsl:variable name="explicitly-unnumbered"
            select="boolean(ancestor-or-self::fr:tree[@numbered='false' or @toc='false'])" />
        <!-- In book modes (part/chapter), keep web numbering 1-to-1 with PDF counters (never implicitly unnumber). -->
        <xsl:variable name="implicitly-unnumbered"
            select="$top-level = 'section' and count(../fr:tree) = 1 and not(count(fr:mainmatter/fr:tree) &gt; 1)" />

        <xsl:variable name="should-number"
            select="$number != '' or (not($in-backmatter) and not($tree-is-root) and not($explicitly-unnumbered) and not($implicitly-unnumbered))" />

        <xsl:variable name="effective-taxon">
            <xsl:choose>
                <xsl:when test="$taxon != ''">
                    <xsl:value-of select="$taxon" />
                </xsl:when>
                <xsl:when test="$should-number and not($in-backmatter) and $structural-unit = 'part'">
                    <xsl:text>Part</xsl:text>
                </xsl:when>
                <xsl:when test="$should-number and not($in-backmatter) and $structural-unit = 'chapter'">
                    <xsl:text>Chapter</xsl:text>
                </xsl:when>
            </xsl:choose>
        </xsl:variable>

        <xsl:if test="$effective-taxon != ''">
            <xsl:value-of select="$effective-taxon" />
            <xsl:if test="$should-number or $fallback-number != ''">
                <xsl:text>&#160;</xsl:text>
            </xsl:if>
        </xsl:if>

        <xsl:choose>
            <xsl:when test="$should-number">
                <xsl:choose>
                    <xsl:when test="$number != ''">
                        <xsl:value-of select="$number" />
                    </xsl:when>
                    <xsl:otherwise>
                        <xsl:call-template name="tree-number-string" />
                    </xsl:otherwise>
                </xsl:choose>
            </xsl:when>
            <xsl:when test="$fallback-number != ''">
                <xsl:value-of select="$fallback-number" />
            </xsl:when>
        </xsl:choose>

        <xsl:if test="$effective-taxon != '' or $fallback-number != '' or $should-number">
            <xsl:value-of select="$suffix" />
        </xsl:if>
    </xsl:template>

    <xsl:template match="fr:tree" mode="contextual-number">
        <xsl:param name="suffix" select="''" />
        <xsl:param name="number" select="fr:frontmatter/fr:number" />
        <xsl:param name="fallback-number" />
        <xsl:param name="in-backmatter" select="ancestor::fr:backmatter" />

        <xsl:variable name="tree-is-root" select="not(parent::*)" />
        <xsl:variable name="structural-unit">
            <xsl:call-template name="structural-unit" />
        </xsl:variable>
        <xsl:variable name="explicitly-unnumbered"
            select="boolean(ancestor-or-self::fr:tree[@numbered='false' or @toc='false'])" />
        <xsl:variable name="implicitly-unnumbered"
            select="$top-level = 'section' and count(../fr:tree) = 1 and not(count(fr:mainmatter/fr:tree) &gt; 1)" />

        <xsl:variable name="should-number"
            select="$number != '' or (not($in-backmatter) and not($tree-is-root) and not($explicitly-unnumbered) and not($implicitly-unnumbered))" />

        <xsl:choose>
            <xsl:when test="$should-number">
                <xsl:choose>
                    <xsl:when test="$number != ''">
                        <xsl:value-of select="$number" />
                    </xsl:when>
                    <xsl:otherwise>
                        <xsl:call-template name="tree-number-string" />
                    </xsl:otherwise>
                </xsl:choose>
            </xsl:when>
            <xsl:when test="$fallback-number != ''">
                <xsl:value-of select="$fallback-number" />
            </xsl:when>
        </xsl:choose>

        <xsl:if test="$fallback-number != '' or $should-number">
            <xsl:value-of select="$suffix" />
        </xsl:if>
    </xsl:template>

    <xsl:template match="fr:ref">
        <xsl:variable name="in-backmatter" select="boolean(ancestor::fr:backmatter)" />
        <xsl:variable name="target-tree" select="key('tree-with-uri', current()/@uri)[1]" />
        <xsl:variable name="fallback-number">
            <xsl:text>[</xsl:text>
            <xsl:value-of select="@uri" />
            <xsl:text>]</xsl:text>
        </xsl:variable>

        <xsl:variable name="target-unit">
            <xsl:if test="$target-tree">
                <xsl:call-template name="structural-unit">
                    <xsl:with-param name="node" select="$target-tree" />
                </xsl:call-template>
            </xsl:if>
        </xsl:variable>

        <xsl:variable name="taxon">
            <xsl:choose>
                <xsl:when test="@taxon">
                    <xsl:value-of select="@taxon" />
                </xsl:when>
                <xsl:when test="$target-tree/fr:frontmatter/fr:taxon">
                    <xsl:value-of select="$target-tree/fr:frontmatter/fr:taxon" />
                </xsl:when>
                <xsl:when test="not($in-backmatter) and $target-unit = 'part'">
                    <xsl:text>Part</xsl:text>
                </xsl:when>
                <xsl:when test="not($in-backmatter) and $target-unit = 'chapter'">
                    <xsl:text>Chapter</xsl:text>
                </xsl:when>
                <xsl:otherwise>
                    <xsl:text>§</xsl:text>
                </xsl:otherwise>
            </xsl:choose>
        </xsl:variable>

        <a class="link local">
            <xsl:attribute name="href">
                <xsl:choose>
                    <xsl:when test="$target-tree">
                        <xsl:text>#</xsl:text>
                        <xsl:value-of select="generate-id($target-tree)" />
                    </xsl:when>
                    <xsl:otherwise>
                        <xsl:value-of select="@href" />
                    </xsl:otherwise>
                </xsl:choose>
            </xsl:attribute>

            <xsl:choose>
                <xsl:when test="$target-tree and not($in-backmatter) and $target-tree/ancestor-or-self::fr:tree[@numbered='false' or @toc='false'] and $target-tree/fr:frontmatter/fr:taxon and not($target-tree/fr:frontmatter/fr:taxon = 'Proof')">
                    <xsl:value-of select="$target-tree/fr:frontmatter/fr:taxon" />
                    <xsl:if test="$target-tree/fr:frontmatter/fr:title">
                        <xsl:text> (</xsl:text>
                        <xsl:apply-templates select="$target-tree/fr:frontmatter/fr:title" />
                        <xsl:text>)</xsl:text>
                    </xsl:if>
                </xsl:when>
                <xsl:when test="$target-tree and not($in-backmatter) and not(@taxon) and not($target-tree/fr:frontmatter/fr:taxon) and $target-tree/ancestor-or-self::fr:tree[@numbered='false' or @toc='false'] and $target-tree/fr:frontmatter/fr:title">
                    <xsl:apply-templates select="$target-tree/fr:frontmatter/fr:title" />
                </xsl:when>
                <xsl:when test="$target-tree">
                    <xsl:apply-templates select="$target-tree" mode="tree-taxon-with-number">
                        <xsl:with-param name="in-backmatter" select="$in-backmatter" />
                        <xsl:with-param name="number" select="@number" />
                        <xsl:with-param name="fallback-number" select="$fallback-number" />
                        <xsl:with-param name="taxon" select="$taxon" />
                    </xsl:apply-templates>
                </xsl:when>
                <xsl:otherwise>
                    <xsl:value-of select="$taxon" />
                    <xsl:text>&#160;</xsl:text>
                    <xsl:choose>
                        <xsl:when test="@number">
                            <xsl:value-of select="@number" />
                        </xsl:when>
                        <xsl:otherwise>
                            <xsl:value-of select="$fallback-number" />
                        </xsl:otherwise>
                    </xsl:choose>
                </xsl:otherwise>
            </xsl:choose>
        </a>
    </xsl:template>

    <!-- AGENT-NOTE: Emit static classes and data-expanded to avoid CSS :has() scans on large trees. -->
    <xsl:template match="fr:tree[fr:mainmatter[*] or not(@hidden-when-empty = 'true')]">
        <xsl:variable name="structural-unit">
            <xsl:call-template name="structural-unit" />
        </xsl:variable>
        <xsl:variable name="is-agent-authored"
            select="boolean(fr:frontmatter/fr:display-uri and fr:frontmatter/fr:meta[@name='agent-authored'][not(normalize-space(.)='false')])" />
        <xsl:variable name="is-leaf"
            select="not(fr:mainmatter//fr:tree[fr:mainmatter[*] or not(@hidden-when-empty = 'true')])" />
        <section>
            <xsl:attribute name="lang">
                <xsl:choose>
                    <xsl:when test="fr:frontmatter/fr:meta[@name='lang']">
                        <xsl:value-of select="fr:frontmatter/fr:meta[@name='lang']" />
                    </xsl:when>
                    <xsl:otherwise>en</xsl:otherwise>
                </xsl:choose>
            </xsl:attribute>

            <xsl:attribute name="class">
                <xsl:text>block</xsl:text>
                <xsl:if test="@show-metadata = 'false'">
                    <xsl:text> hide-metadata</xsl:text>
                </xsl:if>
                <xsl:if test="$is-agent-authored">
                    <xsl:text> agent-authored</xsl:text>
                </xsl:if>
                <xsl:if test="$is-leaf">
                    <xsl:text> leaf-block</xsl:text>
                </xsl:if>
                <xsl:if test="$structural-unit != ''">
                    <xsl:text> structural-block</xsl:text>
                </xsl:if>
            </xsl:attribute>

            <xsl:if test="fr:frontmatter/fr:taxon">
                <xsl:attribute name="data-taxon">
                    <xsl:value-of select="fr:frontmatter/fr:taxon" />
                </xsl:attribute>
            </xsl:if>
            <xsl:if test="$structural-unit != ''">
                <xsl:attribute name="data-structural-unit">
                    <xsl:value-of select="$structural-unit" />
                </xsl:attribute>
            </xsl:if>
            <xsl:if test="not(@show-heading='false')">
                <xsl:attribute name="data-expanded">
                    <xsl:choose>
                        <xsl:when test="@expanded = 'false'">false</xsl:when>
                        <xsl:otherwise>true</xsl:otherwise>
                    </xsl:choose>
                </xsl:attribute>
            </xsl:if>

            <xsl:choose>
                <xsl:when test="not(@show-heading='false')">
                    <details id="{generate-id(.)}">
                        <xsl:if test="not(@expanded = 'false')">
                            <xsl:attribute name="open">open</xsl:attribute>
                        </xsl:if>
                        <summary>
                            <xsl:apply-templates select="fr:frontmatter" />
                        </summary>
                        <xsl:apply-templates select="fr:mainmatter" />
                        <xsl:apply-templates select="fr:frontmatter/fr:meta[@name='bibtex']" />
                    </details>
                </xsl:when>
                <xsl:otherwise>
                    <xsl:apply-templates select="fr:mainmatter" />
                </xsl:otherwise>
            </xsl:choose>
        </section>

        <xsl:apply-templates select="fr:backmatter" />
    </xsl:template>

    <xsl:template match="fr:tree" mode="toc">
        <xsl:variable name="structural-unit">
            <xsl:call-template name="structural-unit" />
        </xsl:variable>
        <li>
            <xsl:if test="$structural-unit != ''">
                <xsl:attribute name="data-structural-unit">
                    <xsl:value-of select="$structural-unit" />
                </xsl:attribute>
            </xsl:if>
            <xsl:for-each select="fr:frontmatter">
                <a class="bullet">
                    <xsl:choose>
                        <xsl:when test="fr:display-uri and fr:route">
                            <xsl:attribute name="href">
                                <xsl:value-of select="fr:route" />
                            </xsl:attribute>
                            <xsl:attribute name="title">
                                <xsl:value-of select="fr:title/@text" />
                                <xsl:text>&#160;[</xsl:text>
                                <xsl:value-of select="fr:display-uri" />
                                <xsl:text>]</xsl:text>
                            </xsl:attribute>
                        </xsl:when>
                        <xsl:otherwise>
                            <xsl:attribute name="href">
                                <xsl:text>#</xsl:text>
                                <xsl:value-of select="generate-id(..)" />
                            </xsl:attribute>
                            <xsl:attribute name="title">
                                <xsl:value-of select="fr:title" />
                            </xsl:attribute>
                        </xsl:otherwise>
                    </xsl:choose>
                    <xsl:text>■</xsl:text>
                </a>
                <span class="link local" data-target="#{generate-id(..)}">
                    <!-- uts-begin: Override the toc template to add data-taxon -->
                    <span class="taxon" data-taxon="{fr:taxon}">
                        <xsl:apply-templates select=".." mode="tree-taxon-with-number">
                            <xsl:with-param name="suffix">.&#160;</xsl:with-param>
                        </xsl:apply-templates>
                    </span>
                    <!-- uts-end -->
                  <xsl:apply-templates select="fr:title" />
                </span>
            </xsl:for-each>
            <xsl:apply-templates select="fr:mainmatter" mode="toc" />
        </li>
    </xsl:template>

    <!-- <xsl:template match="html:span[@class='todo']" mode="render">
        <span class="rendered-todo">
            <xsl:apply-templates />
        </span>
    </xsl:template> -->
    <xsl:template match="html:span[@class='todo']">
        <span class="todo">
            <xsl:apply-templates />
        </span>
    </xsl:template>

    <!-- <xsl:template match="html:div[@class='embeded-shader']">
        <xsl:element namespace="http://www.w3.org/1999/xhtml" name="{local-name()}">
        <xsl:apply-templates select="@* | node()" />
        </xsl:element>
    </xsl:template> -->

    <!-- uts-begin: extend mainmatter -->
    <!-- <xsl:template match="fr:mainmatter">
        <div class="tree-content">
            <xsl:if test="../*/html:span[@class='todo']">
                <xsl:for-each select="../*/html:span[@class='todo']">
                    <xsl:apply-templates select="." mode="render" />
                </xsl:for-each>
            </xsl:if>
            <xsl:apply-templates />
        </div>
    </xsl:template> -->
    <!-- uts-end -->

    <xsl:template match="fr:resource">
        <xsl:apply-templates select="fr:resource-content" />
    </xsl:template>

    <xsl:template match="fr:resource-content">
        <center>
            <xsl:apply-templates />
        </center>
    </xsl:template>

    <!-- uts-begin: add embedded-tex-svg class for dark mode inversion -->
    <xsl:template match="fr:resource-content//html:img">
        <img class="embedded-tex-svg" src="{@src}" />
    </xsl:template>
    <!-- uts-end -->

    <xsl:template match="fr:img[@src]">
        <figure>
            <img src="{@src}" />
        </figure>
    </xsl:template>

    <xsl:template match="html:span[@class='link-reference-full']/fr:link//text()">
        <a href="{ancestor::fr:link[1]/@href}">
            <span class="link-title">
                <xsl:value-of select="ancestor::fr:link[1]/@title" />
            </span>
            <span class="link-citek">
                <xsl:value-of select="." />
            </span>
        </a>
    </xsl:template>


    <xsl:template match="html:div[@class='typst-root loading']//fr:link[@type='external']">
        <xsl:text>#link("</xsl:text>
        <xsl:value-of select="@href" />
        <xsl:text>", underline(text(black)[</xsl:text>
        <xsl:value-of select="." />
        <xsl:text>]))</xsl:text>
    </xsl:template>

    <xsl:template match="html:div[@class='typst-root loading']//fr:link[@type='local']">
        <xsl:text>#link("</xsl:text>
        <xsl:value-of select="@href" />
        <xsl:text>", underline(stroke: (dash: "dotted"), text(black)[</xsl:text>
        <xsl:value-of select="." />
        <xsl:text>]))</xsl:text>
    </xsl:template>

    <xsl:template
        match="html:div[@class='typst-root loading']//html:span[@class='link-reference']/fr:link">
        <xsl:text>#link("</xsl:text>
        <xsl:value-of select="@href" />
        <xsl:text>", text(rgb("#10731d"))[</xsl:text>
        <xsl:value-of select="." />
        <xsl:text>])</xsl:text>
    </xsl:template>

    <xsl:template match="html:div[@class='typst-root loading']//fr:ref">
        <xsl:text>#link("</xsl:text>
        <xsl:value-of select="@href" />
        <xsl:text>", underline(stroke: (dash: "dotted"), text(black)[§ [</xsl:text>
        <xsl:value-of select="@addr" />
        <xsl:text>]]))</xsl:text>
    </xsl:template>

    <!-- A simple hack to make fr:tex pass through markdown-it, but not handling more escape cases
    yet -->
    <!-- <xsl:template match="html:div[@class='markdownit grace-loading']//fr:tex[@display='block']">
    <xsl:text>\\[</xsl:text>
    <xsl:value-of select="." />
    <xsl:text>\\]</xsl:text>
    </xsl:template>
    <xsl:template match="html:div[@class='markdownit grace-loading']//fr:tex[not(@display='block')]">
    <xsl:text>\\(</xsl:text>
    <xsl:value-of select="." />
    <xsl:text>\\)</xsl:text>
    </xsl:template> -->

</xsl:stylesheet>
