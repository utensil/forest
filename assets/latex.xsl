<?xml version="1.0"?>
<!-- SPDX-License-Identifier: CC0-1.0 -->
<xsl:stylesheet version="1.0"
                xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
                xmlns:html="http://www.w3.org/1999/xhtml"
                xmlns:f="http://www.forester-notes.org">

  <!-- AGENT-NOTE: Index tree frontmatters by display-uri so local ref/link resolution stays O(1) on large trees. -->
  <xsl:key name="pdf-tree-by-uri" match="f:tree/f:frontmatter" use="f:display-uri" />
  
  <xsl:template match="/f:tree/f:backmatter//f:tree[f:frontmatter/f:taxon[text()='Reference']]">
    <xsl:apply-templates select="f:frontmatter/f:meta[@name='bibtex']" />
  </xsl:template>
  
  <xsl:template match="f:frontmatter" mode="top">
    <xsl:text>\title{</xsl:text>
    <xsl:apply-templates select="f:title" />
    <xsl:text>}</xsl:text>
    <xsl:text>\author{</xsl:text>
    <xsl:for-each select="f:authors/f:author">
      <xsl:value-of select="." />
      <xsl:if test="not(position()=last())">
        <xsl:text>\and{}</xsl:text>
      </xsl:if>
    </xsl:for-each>
    <xsl:text>}</xsl:text>
    <xsl:if test="f:date">
      <xsl:text>\date{</xsl:text>
      <xsl:call-template name="publication-date">
        <xsl:with-param name="date" select="f:date" />
      </xsl:call-template>
      <xsl:text>}</xsl:text>
    </xsl:if>
  </xsl:template>

  <!-- Keep the source-authored date visible while lize.sh freezes PDF metadata. -->
  <xsl:template name="publication-date">
    <xsl:param name="date" />
    <xsl:choose>
      <xsl:when test="$date/f:month">
        <xsl:choose>
          <xsl:when test="$date/f:month = 1">January</xsl:when>
          <xsl:when test="$date/f:month = 2">February</xsl:when>
          <xsl:when test="$date/f:month = 3">March</xsl:when>
          <xsl:when test="$date/f:month = 4">April</xsl:when>
          <xsl:when test="$date/f:month = 5">May</xsl:when>
          <xsl:when test="$date/f:month = 6">June</xsl:when>
          <xsl:when test="$date/f:month = 7">July</xsl:when>
          <xsl:when test="$date/f:month = 8">August</xsl:when>
          <xsl:when test="$date/f:month = 9">September</xsl:when>
          <xsl:when test="$date/f:month = 10">October</xsl:when>
          <xsl:when test="$date/f:month = 11">November</xsl:when>
          <xsl:when test="$date/f:month = 12">December</xsl:when>
        </xsl:choose>
        <xsl:if test="$date/f:day">
          <xsl:text> </xsl:text>
          <xsl:value-of select="$date/f:day" />
          <xsl:if test="$date/f:year">
            <xsl:text>, </xsl:text>
          </xsl:if>
        </xsl:if>
      </xsl:when>
    </xsl:choose>
    <xsl:value-of select="$date/f:year" />
  </xsl:template>

  <!-- Forester 5 expands anonymous translation subsections with a parent link. -->
  <xsl:template match="f:title[html:span[@class='translation-section-title']]">
    <xsl:apply-templates select="html:span[@class='translation-section-title']/node()" />
  </xsl:template>
  
  <xsl:template match="f:tree[not(f:frontmatter/f:taxon)]">
    <xsl:apply-templates select="f:frontmatter/f:title" />
    <xsl:if test="f:frontmatter/f:display-uri[not(contains(text(), '#'))]">
      <xsl:text>\label{</xsl:text>
      <xsl:value-of select="f:frontmatter/f:display-uri" />
      <xsl:text>}</xsl:text>
    </xsl:if>
    <xsl:apply-templates select="f:mainmatter" />
  </xsl:template>
  
  <xsl:template match="f:taxon[text()='Definition']">
    <xsl:text>definition</xsl:text>
  </xsl:template>

  <xsl:template match="f:taxon[text()='Discussion']">
    <xsl:text>discussion</xsl:text>
  </xsl:template>

  <xsl:template match="f:taxon[text()='Proposition']">
    <xsl:text>proposition</xsl:text>
  </xsl:template>

  <xsl:template match="f:taxon[text()='Conjecture']">
    <xsl:text>conjecture</xsl:text>
  </xsl:template>
  
  <xsl:template match="f:taxon[text()='Theorem']">
    <xsl:text>theorem</xsl:text>
  </xsl:template>
  
  <xsl:template match="f:taxon[text()='Lemma']">
    <xsl:text>lemma</xsl:text>
  </xsl:template>
  
  <xsl:template match="f:taxon[text()='Construction']">
    <xsl:text>construction</xsl:text>
  </xsl:template>
  
  <xsl:template match="f:taxon[text()='Observation']">
    <xsl:text>observation</xsl:text>
  </xsl:template>
  
  <xsl:template match="f:taxon[text()='Convention']">
    <xsl:text>convention</xsl:text>
  </xsl:template>
  
  <xsl:template match="f:taxon[text()='Corollary']">
    <xsl:text>corollary</xsl:text>
  </xsl:template>
  
  <xsl:template match="f:taxon[text()='Axiom']">
    <xsl:text>axiom</xsl:text>
  </xsl:template>
  
  <xsl:template match="f:taxon[text()='Example']">
    <xsl:text>example</xsl:text>
  </xsl:template>
  
  <xsl:template match="f:taxon[text()='Exercise']">
    <xsl:text>exercise</xsl:text>
  </xsl:template>
  
  <xsl:template match="f:taxon[text()='Remark']">
    <xsl:text>remark</xsl:text>
  </xsl:template>

  <xsl:template match="f:taxon[text()='Notation']">
    <xsl:text>notation</xsl:text>
  </xsl:template>

  <xsl:template match="f:taxon[text()='Algorithm']">
    <xsl:text>algorithmcard</xsl:text>
  </xsl:template> 
  
  <xsl:template match="f:tree[f:frontmatter/f:taxon[text()='Proof']]">
    <xsl:text>\begin{proof}</xsl:text>
    <xsl:apply-templates select="f:mainmatter" />
    <xsl:text>\end{proof}</xsl:text>
  </xsl:template>
  
  <!-- use mdframed begin -->
  <xsl:template match="f:tree[f:frontmatter/f:taxon[not(text()='Proof' or (ancestor::f:backmatter))]]">
    <!-- AGENT-NOTE: Cards use LaTeX structural counters; Lean markers continue below long titles. -->
    <xsl:choose>
      <xsl:when test="ancestor-or-self::f:tree[@numbered='false' or @toc='false']">
        <xsl:text>\forestunnumberedcard{}</xsl:text>
      </xsl:when>
      <xsl:otherwise>
        <xsl:call-template name="step-card-counter" />
      </xsl:otherwise>
    </xsl:choose>
    <xsl:text>\begin{</xsl:text>
    <xsl:apply-templates select="f:frontmatter/f:taxon" />
    <xsl:text>}</xsl:text>
    <xsl:if test="f:frontmatter/f:title">
      <xsl:text>[{</xsl:text>
      <xsl:apply-templates select="f:frontmatter/f:title" />
      <xsl:call-template name="lean-marker-metadata">
        <xsl:with-param name="frontmatter" select="f:frontmatter" />
        <xsl:with-param name="continuation" select="true()" />
      </xsl:call-template>
      <xsl:text>}]</xsl:text>
    </xsl:if>
    <xsl:if test="f:frontmatter/f:display-uri[not(contains(text(), '#'))]">
      <xsl:text>\forestcardlabel{</xsl:text>
      <xsl:apply-templates select="f:frontmatter/f:taxon" />
      <xsl:text>}{</xsl:text>
      <xsl:value-of select="f:frontmatter/f:display-uri" />
      <xsl:text>}</xsl:text>
    </xsl:if>
    <xsl:apply-templates select="f:mainmatter" />
    <xsl:text>\end{</xsl:text>
    <xsl:apply-templates select="f:frontmatter/f:taxon" />
    <xsl:text>}</xsl:text>
  </xsl:template>

  <xsl:template name="step-card-counter">
    <xsl:variable name="depth" select="count(ancestor::f:tree)" />
    <xsl:variable name="offset">
      <xsl:choose>
        <xsl:when test="$top-level = 'part'">-1</xsl:when>
        <xsl:when test="$top-level = 'chapter'">0</xsl:when>
        <xsl:otherwise>1</xsl:otherwise>
      </xsl:choose>
    </xsl:variable>
    <xsl:variable name="rank" select="$depth + number($offset)" />
    <xsl:text>\foreststepcard{</xsl:text>
    <xsl:choose>
      <xsl:when test="$rank = 0">part</xsl:when>
      <xsl:when test="$rank = 1">chapter</xsl:when>
      <xsl:when test="$rank = 2">section</xsl:when>
      <xsl:when test="$rank = 3">subsection</xsl:when>
      <xsl:when test="$rank = 4">subsubsection</xsl:when>
      <xsl:when test="$rank = 5">paragraph</xsl:when>
      <xsl:otherwise>subparagraph</xsl:otherwise>
    </xsl:choose>
    <xsl:text>}</xsl:text>
  </xsl:template>

  <xsl:template name="lean-marker-metadata">
    <xsl:param name="frontmatter" />
    <xsl:param name="continuation" select="false()" />
    <xsl:if test="$frontmatter/f:meta[@name='lean' or @name='lean-tauceti' or @name='lean-connes']">
      <xsl:choose>
        <xsl:when test="$continuation">
          <xsl:text>\texorpdfstring{\protect\\[0.15ex]</xsl:text>
        </xsl:when>
        <xsl:otherwise>
          <xsl:text>\allowbreak\hspace{0.35em}</xsl:text>
        </xsl:otherwise>
      </xsl:choose>
      <xsl:for-each select="$frontmatter/f:meta[@name='lean']">
        <xsl:if test="position() &gt; 1">
          <xsl:text>\allowbreak\hspace{0.35em}</xsl:text>
        </xsl:if>
        <xsl:call-template name="lean-markers">
          <xsl:with-param name="markers" select="." />
          <xsl:with-param name="base" select="'https://leanprover-community.github.io/mathlib4_docs/find/\#doc/'" />
        </xsl:call-template>
      </xsl:for-each>
      <xsl:if test="$frontmatter/f:meta[@name='lean'] and ($frontmatter/f:meta[@name='lean-tauceti'] or $frontmatter/f:meta[@name='lean-connes'])">
        <xsl:text>\allowbreak\hspace{0.35em}</xsl:text>
      </xsl:if>
      <xsl:for-each select="$frontmatter/f:meta[@name='lean-tauceti']">
        <xsl:if test="position() &gt; 1">
          <xsl:text>\allowbreak\hspace{0.35em}</xsl:text>
        </xsl:if>
        <xsl:call-template name="lean-markers">
          <xsl:with-param name="markers" select="." />
          <xsl:with-param name="base" select="'https://taucetiproject.github.io/TauCeti/docs/find/\#doc/'" />
          <xsl:with-param name="short" select="true()" />
        </xsl:call-template>
      </xsl:for-each>
      <xsl:if test="$frontmatter/f:meta[@name='lean-connes'] and ($frontmatter/f:meta[@name='lean'] or $frontmatter/f:meta[@name='lean-tauceti'])">
        <xsl:text>\allowbreak\hspace{0.35em}</xsl:text>
      </xsl:if>
      <xsl:for-each select="$frontmatter/f:meta[@name='lean-connes']">
        <xsl:if test="position() &gt; 1">
          <xsl:text>\allowbreak\hspace{0.35em}</xsl:text>
        </xsl:if>
        <xsl:call-template name="lean-markers">
          <xsl:with-param name="markers" select="." />
          <xsl:with-param name="base" select="'https://utensil.github.io/connes-rigidity/docs/find/\#doc/'" />
          <xsl:with-param name="short" select="true()" />
        </xsl:call-template>
      </xsl:for-each>
      <xsl:text>\hspace{0.35em}</xsl:text>
      <xsl:if test="$continuation">
        <xsl:text>}{} </xsl:text>
      </xsl:if>
    </xsl:if>
  </xsl:template>

  <xsl:template name="lean-markers">
    <xsl:param name="markers" />
    <xsl:param name="base" />
    <xsl:param name="suffix" select="''" />
    <xsl:param name="short" select="false()" />
    <xsl:variable name="marker" select="normalize-space(substring-before(concat($markers, ','), ','))" />
    <xsl:variable name="display">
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
    </xsl:variable>
    <xsl:text>\protect\href{</xsl:text>
    <xsl:value-of select="$base" />
    <xsl:value-of select="$marker" />
    <xsl:value-of select="$suffix" />
    <xsl:text>}{\protect\leanmarker{\detokenize{</xsl:text>
    <xsl:value-of select="$display" />
    <xsl:text>}}}</xsl:text>
    <xsl:if test="contains($markers, ',')">
      <xsl:text>\allowbreak\hspace{0.35em}</xsl:text>
      <xsl:call-template name="lean-markers">
        <xsl:with-param name="markers" select="substring-after($markers, ',')" />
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
  <!-- use mdframed end -->

  <!-- use tcolorbox begin -->
  <!-- <xsl:template match="f:tree[f:frontmatter/f:taxon[not(text()='Proof' or (ancestor::f:backmatter))]]">
    <xsl:text>\begin{</xsl:text>
    <xsl:apply-templates select="f:frontmatter/f:taxon" />
    <xsl:text>}</xsl:text>
    <xsl:if test="f:frontmatter/f:title">
      <xsl:text>{{\normalfont\color{black}</xsl:text>
      <xsl:apply-templates select="f:frontmatter/f:title" />
      <xsl:text>}}</xsl:text>
    </xsl:if>
    <xsl:text>{</xsl:text>
    <xsl:if test="f:frontmatter/f:display-uri[not(contains(text(), '#'))]">
      <xsl:value-of select="f:frontmatter/f:display-uri" />
    </xsl:if>
    <xsl:text>}{</xsl:text>
    <xsl:apply-templates select="f:mainmatter" />
    <xsl:text>}\end{</xsl:text>
    <xsl:apply-templates select="f:frontmatter/f:taxon" />
    <xsl:text>}</xsl:text>
  </xsl:template> -->
  <!-- use tcolorbox end -->
  
  <xsl:template match="f:mainmatter">
    <xsl:apply-templates />
  </xsl:template>
  
  <xsl:template match="html:p">
    <xsl:text>\par{}</xsl:text>
    <!-- <xsl:text>\paragraph{</xsl:text> -->
    <xsl:apply-templates />
    <!-- <xsl:text>}</xsl:text> -->
  </xsl:template>

  <!-- AGENT-NOTE: Paragraphs with declaration links need TeX flexibility; code labels use breakable text. -->
  <xsl:template match="html:p[descendant::html:span[@class='lean-ref'] or descendant::f:link/html:code]">
    <xsl:text>\par{}\begingroup\sloppy{}</xsl:text>
    <xsl:apply-templates />
    <xsl:text>\par\endgroup</xsl:text>
  </xsl:template>
  
  <xsl:template match="html:strong">
    <xsl:text>\textbf{</xsl:text>
    <xsl:apply-templates />
    <xsl:text>}</xsl:text>
  </xsl:template>
  
  <xsl:template match="html:em">
    <xsl:text>\emph{</xsl:text>
    <xsl:apply-templates />
    <xsl:text>}</xsl:text>
  </xsl:template>
  
  <xsl:template match="f:tex[not(@display='block')]">
    <xsl:text>\(</xsl:text>
    <xsl:apply-templates />
    <xsl:text>\)</xsl:text>
  </xsl:template>
  
  <xsl:template match="f:tex[@display='block']">
    <xsl:text>\begin{equation}</xsl:text>
    <xsl:apply-templates />
    <xsl:if test="parent::f:mainmatter/parent::f:tree/f:frontmatter/f:taxon[text()='Proof'] and position()=last()">
      <xsl:text>\qedhere</xsl:text>
    </xsl:if>
    <xsl:text>\end{equation}</xsl:text>
  </xsl:template>
  
  <xsl:template match="html:ol">
    <xsl:text>\begin{enumerate}</xsl:text>
    <xsl:apply-templates />
    <xsl:text>\end{enumerate}</xsl:text>
  </xsl:template>
  
  <xsl:template match="html:ul">
    <xsl:text>\begin{itemize}</xsl:text>
    <xsl:apply-templates />
    <xsl:text>\end{itemize}</xsl:text>
  </xsl:template>
  
  <xsl:template match="html:li">
    <xsl:text>\item{}</xsl:text>
    <xsl:apply-templates />
    <xsl:if test="(parent::html:ol/parent::f:mainmatter/parent::f:tree/f:frontmatter/f:taxon[text()='Proof'] or parent::html:ul/parent::f:mainmatter/parent::f:tree/f:frontmatter/f:taxon[text()='Proof']) and position()=last()">
      <xsl:text>\qedhere</xsl:text>
    </xsl:if>
  </xsl:template>
  
  <!-- <xsl:template match="f:ref[@taxon]">
    <xsl:value-of select="@taxon" />
    <xsl:text>\unskip~</xsl:text>
    <xsl:text>\ref{</xsl:text>
    <xsl:value-of select="@display-uri" />
    <xsl:text>}</xsl:text>
  </xsl:template>
  
  <xsl:template match="f:ref[not(@taxon)]">
    <xsl:text>\S~\ref{</xsl:text>
    <xsl:value-of select="@display-uri" />
    <xsl:text>}</xsl:text>
  </xsl:template> -->

  <xsl:template match="f:ref">
    <xsl:variable name="target" select="key('pdf-tree-by-uri', @display-uri)[parent::f:tree[ancestor::f:tree] and not(ancestor::f:backmatter)][1]" />
    <xsl:choose>
      <xsl:when test="$target[ancestor-or-self::f:tree[@numbered='false' or @toc='false'] and f:taxon and not(f:taxon='Proof')]">
        <xsl:text>\hyperref[</xsl:text>
        <xsl:value-of select="@display-uri" />
        <xsl:text>]{</xsl:text>
        <xsl:value-of select="$target[1]/f:taxon" />
        <xsl:if test="$target[1]/f:title">
          <xsl:text> (</xsl:text>
          <xsl:apply-templates select="$target[1]/f:title" />
          <xsl:text>)</xsl:text>
        </xsl:if>
        <xsl:text>}</xsl:text>
      </xsl:when>
      <xsl:when test="$target[ancestor-or-self::f:tree[@numbered='false' or @toc='false'] and not(f:taxon)]">
        <xsl:text>\hyperref[</xsl:text>
        <xsl:value-of select="@display-uri" />
        <xsl:text>]{</xsl:text>
        <xsl:for-each select="$target[1]/f:title">
          <xsl:call-template name="plain-section-title" />
        </xsl:for-each>
        <xsl:text>}</xsl:text>
      </xsl:when>
      <xsl:when test="$target">
        <xsl:text>\Cref{</xsl:text>
        <xsl:value-of select="@display-uri" />
        <xsl:text>}</xsl:text>
      </xsl:when>
      <xsl:otherwise>
        <xsl:choose>
          <xsl:when test="@taxon">
            <xsl:value-of select="@taxon" />
            <xsl:text>\unskip~</xsl:text>
          </xsl:when>
          <xsl:otherwise>
            <xsl:text>\S~</xsl:text>
          </xsl:otherwise>
        </xsl:choose>
        <xsl:text>\href{</xsl:text>
        <xsl:value-of select="@uri" />
        <xsl:text>}{[</xsl:text>
        <xsl:value-of select="@display-uri" />
        <xsl:text>]}</xsl:text>
      </xsl:otherwise>
    </xsl:choose>
  </xsl:template>
  
  <xsl:template match="f:link[@type='local']">
    <xsl:variable name="target" select="key('pdf-tree-by-uri', @display-uri)[parent::f:tree[ancestor::f:tree] and not(ancestor::f:backmatter)][1]" />
    <xsl:variable name="ref-target" select="key('pdf-tree-by-uri', @display-uri)[ancestor::f:backmatter and f:taxon='Reference'][1]" />
    <xsl:choose>
      <xsl:when test="$target">
        <xsl:variable name="target-depth" select="count($target/parent::f:tree/ancestor::f:tree)" />
        <xsl:variable name="is-bare-section-ref" select="boolean(f:contextual-number) and count(node()) = 2 and normalize-space(translate(text()[1], '&#160;', ' ')) = '§'" />
        <xsl:text>\hyperref[</xsl:text>
        <xsl:value-of select="@display-uri" />
        <xsl:text>]{</xsl:text>
        <xsl:choose>
          <xsl:when test="f:contextual-number and $target[ancestor-or-self::f:tree[@numbered='false' or @toc='false'] and f:taxon and not(f:taxon='Proof')]">
            <xsl:value-of select="$target/f:taxon" />
            <xsl:if test="$target/f:title">
              <xsl:text> (</xsl:text>
              <xsl:apply-templates select="$target/f:title" />
              <xsl:text>)</xsl:text>
            </xsl:if>
          </xsl:when>
          <xsl:when test="f:contextual-number and $target[ancestor-or-self::f:tree[@numbered='false' or @toc='false'] and not(f:taxon)] and $target/f:title">
            <xsl:for-each select="$target/f:title">
              <xsl:call-template name="plain-section-title" />
            </xsl:for-each>
          </xsl:when>
          <xsl:when test="$is-bare-section-ref and not($target/f:taxon) and $top-level = 'part' and $target-depth = 1">
            <xsl:text>Part~\ref*{</xsl:text>
            <xsl:value-of select="@display-uri" />
            <xsl:text>}</xsl:text>
          </xsl:when>
          <xsl:when test="$is-bare-section-ref and not($target/f:taxon) and (($top-level = 'part' and $target-depth = 2) or ($top-level = 'chapter' and $target-depth = 1))">
            <xsl:text>Chapter~\ref*{</xsl:text>
            <xsl:value-of select="@display-uri" />
            <xsl:text>}</xsl:text>
          </xsl:when>
          <xsl:otherwise>
            <xsl:apply-templates />
          </xsl:otherwise>
        </xsl:choose>
        <xsl:text>}</xsl:text>
      </xsl:when>
      <xsl:when test="$ref-target">
        <!-- AGENT-NOTE: Named theorem-title citations need a continuation line before the hyperlink box. -->
        <xsl:if test="ancestor::f:title and ancestor::f:tree[parent::f:mainmatter]/f:frontmatter/f:taxon and ../preceding-sibling::node()[normalize-space()]">
          <xsl:text>\protect\newline</xsl:text>
        </xsl:if>
        <xsl:text>\cite</xsl:text>
        <xsl:if test="../@tid">
          <xsl:text>[</xsl:text>
          <xsl:value-of select="../@tid" />
          <xsl:text>]</xsl:text>
        </xsl:if>
        <xsl:text>{</xsl:text>
        <xsl:value-of select="@display-uri" />
        <xsl:text>}</xsl:text>
      </xsl:when>
      <xsl:otherwise>
        <xsl:text>\href{</xsl:text>
        <xsl:value-of select="@uri" />
        <xsl:text>}{</xsl:text>
        <xsl:choose>
          <!-- A contextual number is meaningful only when its target is in this PDF. -->
          <xsl:when test="f:contextual-number">
            <xsl:text>[</xsl:text>
            <xsl:value-of select="@display-uri" />
            <xsl:text>]</xsl:text>
          </xsl:when>
          <xsl:otherwise>
            <xsl:apply-templates />
          </xsl:otherwise>
        </xsl:choose>
        <xsl:text>}</xsl:text>
      </xsl:otherwise>
    </xsl:choose>
  </xsl:template>
  
  <xsl:template match="f:link[@type='external']">
    <xsl:choose>
      <xsl:when test="html:code and count(node()) = 1">
        <xsl:text>\href{</xsl:text>
        <xsl:value-of select="@href" />
        <xsl:text>}{\leanref{</xsl:text>
        <xsl:value-of select="html:code" />
        <xsl:text>}}</xsl:text>
      </xsl:when>
      <xsl:otherwise>
        <xsl:text>\href{</xsl:text>
        <xsl:value-of select="@href" />
        <xsl:text>}{</xsl:text>
        <xsl:apply-templates />
        <xsl:text>}</xsl:text>
      </xsl:otherwise>
    </xsl:choose>
  </xsl:template>

  <!-- AGENT-NOTE: Inline Lean references need URL-style breakpoints while preserving one clickable link. -->
  <xsl:template match="html:span[@class='lean-ref']">
    <xsl:text>\href{</xsl:text>
    <xsl:value-of select="f:link/@href" />
    <xsl:text>}{\leanref{</xsl:text>
    <xsl:value-of select="f:link/html:code" />
    <xsl:text>}}</xsl:text>
  </xsl:template>
  
  <xsl:template match="f:contextual-number">
    <xsl:text>\ref*{</xsl:text>
    <xsl:value-of select="ancestor::f:link[1]/@display-uri" />
    <xsl:text>}</xsl:text>
  </xsl:template>
  <xsl:template match="f:headline" />
  
  <xsl:template match="f:resource">
    <xsl:choose>
        <xsl:when test="not(ancestor::html:table)">
            <!-- https://tex.stackexchange.com/a/630191/75671 -->
            <!-- <xsl:text>\unskip \hspace*{\fill} \break</xsl:text> -->
            <xsl:text>&#xa;&#xa;{\centering</xsl:text>
            <!-- https://tex.stackexchange.com/a/550265/75671 -->
            <!-- https://tex.stackexchange.com/a/308876/75671 -->
            <!-- <xsl:text>\fontsize{14}{14}\selectfont</xsl:text> -->
            <!-- https://latexref.xyz/_005cincludegraphics.html -->
            <!-- <xsl:text>\begin{center}</xsl:text> -->
            <xsl:text>\includestandalone[width=1.0\textwidth]{</xsl:text>
            <xsl:value-of select="@hash" />
            <xsl:text>}</xsl:text>
            <xsl:text>}&#xa;&#xa;</xsl:text>
            <!-- <xsl:text>\end{center}</xsl:text> -->
        </xsl:when>
        <xsl:otherwise>
            <xsl:text>&#xa;&#xa;{\centering</xsl:text>
            <xsl:variable name="colcount" select="count(ancestor::html:table/html:thead/html:tr/html:th)" />
            <xsl:text>\includestandalone[width=</xsl:text>
            <xsl:value-of select="1 div $colcount" />
            <xsl:text>\textwidth]{</xsl:text>
            <xsl:value-of select="@hash" />
            <xsl:text>}</xsl:text>
            <xsl:text>}&#xa;&#xa;</xsl:text>
        </xsl:otherwise>
    </xsl:choose>
  </xsl:template>

  <xsl:template match="html:code">
    <xsl:text>\lstinline|</xsl:text>
    <xsl:apply-templates />
    <xsl:text>|</xsl:text>
  </xsl:template>

  <xsl:template match="html:code[contains(concat(' ', @class, ' '), ' highlight ')]">
    <xsl:text>\begin{lstlisting}[mathescape=true,language=</xsl:text>
    <xsl:value-of select="substring-before(@class, ' ')" />
    <xsl:text>]</xsl:text>
    <xsl:apply-templates />
    <xsl:text>\end{lstlisting}</xsl:text>
  </xsl:template>

    <!-- https://stackoverflow.com/a/9612082/200764 -->
    <xsl:variable name="vLower" select=
    "'abcdefghijklmnopqrstuvwxyz'"/>
    <xsl:variable name="vUpper" select=
    "'ABCDEFGHIJKLMNOPQRSTUVWXYZ'"/>
    <xsl:template name="capitalizeFirstLetter">
        <xsl:param name="pText" select="."/>
        <xsl:value-of select=
        "concat(translate(substring($pText,1,1), $vLower, $vUpper),
                substring($pText, 2)
                )"/>
    </xsl:template>

  <xsl:template match="html:span[@class='newvocab']">
    <xsl:text>\textbf{\color{blue}</xsl:text>
    <xsl:apply-templates />
    <xsl:text>}</xsl:text>
    <xsl:text>\index{</xsl:text>
        <xsl:call-template name="capitalizeFirstLetter">
            <xsl:with-param name="pText" select="."/>
        </xsl:call-template>
    <xsl:text>}</xsl:text>
  </xsl:template>

  <xsl:template match="html:span[@class='vocab']">
    <xsl:text>\textbf{</xsl:text>
    <xsl:apply-templates />
    <xsl:text>}</xsl:text>
  </xsl:template>

  <xsl:template match="html:blockquote">
    <xsl:text>\begin{displayquote}</xsl:text>
    <xsl:apply-templates />
    <xsl:text>\end{displayquote}</xsl:text>
  </xsl:template>

  <xsl:template match="html:span[@class='placeholder']">
    <xsl:text>\texttt{</xsl:text>
    <xsl:apply-templates />
    <xsl:text>}</xsl:text>
  </xsl:template>

  <xsl:template match="html:span[@class='related']">
  </xsl:template>

  <xsl:template match="html:span[@class='todo']">
    <xsl:text>\todo[uts]{</xsl:text>
    <xsl:apply-templates />
    <xsl:text>}</xsl:text>
  </xsl:template>

  <xsl:template match="html:span[@class='todolist']">
    <xsl:text>\listoftodos</xsl:text>
  </xsl:template>

  <xsl:template match="html:span[@class='optional']">
    <xsl:text>{\color{Grey}</xsl:text>
    <xsl:apply-templates />
    <xsl:text>}</xsl:text>
  </xsl:template>

  <xsl:template match="html:table">
    <xsl:text>
    \resizebox{\columnwidth}{!}{%&#xa;
    \begin{tabular}{</xsl:text>
    <xsl:for-each select="html:thead/html:tr/html:th">
        <xsl:text> c </xsl:text>
    </xsl:for-each>
    <xsl:text>}</xsl:text>
    <xsl:text>\toprule&#xa;</xsl:text>
    <xsl:for-each select="html:thead/html:tr/html:th">
        <xsl:if test="position() > 1"><xsl:text> &amp; </xsl:text></xsl:if>
        <xsl:apply-templates />
    </xsl:for-each>
    <xsl:text> \\ \midrule&#xa;</xsl:text>
    <xsl:for-each select="html:tbody/html:tr">
        <xsl:for-each select="html:td">
            <xsl:if test="position() > 1"><xsl:text> &amp; </xsl:text></xsl:if>
            <xsl:apply-templates />
        </xsl:for-each>
        <xsl:text> \\&#xa;</xsl:text>
    </xsl:for-each>
    <xsl:text>\bottomrule&#xa;</xsl:text>
    <xsl:text>\end{tabular}</xsl:text>
    <xsl:text>}</xsl:text>
  </xsl:template>

  <xsl:template match="html:span[@class='langblock']">
    <xsl:text>{\small \em \color{gray}</xsl:text>
    <xsl:apply-templates />
    <xsl:text>}</xsl:text>
  </xsl:template>

  <xsl:template match="html:span[@class='webonly']">
  </xsl:template>

</xsl:stylesheet>
