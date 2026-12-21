<?xml version="1.0"?>
<!-- SPDX-License-Identifier: CC0-1.0 -->
<xsl:stylesheet version="1.0"
  xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
  xmlns:f="http://www.forester-notes.org"
  xmlns:html="http://www.w3.org/1999/xhtml">

  <!-- AGENT-NOTE: Delegate to article.xsl with chapter as the default top-level unit. -->
  <xsl:import href="article.xsl" />
  <xsl:param name="default-top-level" select="'chapter'" />

</xsl:stylesheet>
