<?xml version="1.0"?>
<xsl:stylesheet version="1.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform">
  <xsl:output method="html" encoding="UTF-8" indent="yes"/>

  <xsl:template match="/">
    <html>
      <head>
        <title>RTMP Status</title>
        <style>
          body { font-family: sans-serif; margin: 24px; }
          h1 { margin-top: 0; }
          pre { background: #f5f5f5; padding: 12px; border-radius: 6px; overflow: auto; }
          table { border-collapse: collapse; }
          th, td { border: 1px solid #ccc; padding: 6px 10px; }
          th { background: #eee; text-align: left; }
        </style>
      </head>
      <body>
        <h1>RTMP Server Status</h1>
        <xsl:choose>
          <xsl:when test="rtmp/server/application">
            <table>
              <tr>
                <th>Application</th>
                <th>Streams</th>
              </tr>
              <xsl:for-each select="rtmp/server/application">
                <tr>
                  <td><xsl:value-of select="name"/></td>
                  <td>
                    <xsl:choose>
                      <xsl:when test="live/stream">
                        <xsl:for-each select="live/stream">
                          <div>
                            <strong><xsl:value-of select="name"/></strong>
                            <xsl:if test="time"> (<xsl:value-of select="time"/>s)</xsl:if>
                          </div>
                        </xsl:for-each>
                      </xsl:when>
                      <xsl:otherwise>none</xsl:otherwise>
                    </xsl:choose>
                  </td>
                </tr>
              </xsl:for-each>
            </table>
          </xsl:when>
          <xsl:otherwise>
            <p>No stream data yet.</p>
          </xsl:otherwise>
        </xsl:choose>

        <h2>Raw XML</h2>
        <pre><xsl:copy-of select="."/></pre>
      </body>
    </html>
  </xsl:template>
</xsl:stylesheet>
