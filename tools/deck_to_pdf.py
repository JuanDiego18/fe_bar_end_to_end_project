"""Render deck/*.md (one '---' separated section per slide) to a landscape, one-slide-per-page PDF via headless Chrome.
Usage: python3 tools/deck_to_pdf.py deck/harvest_lane_stockout_copilot_deck.md deck/harvest_lane_stockout_copilot_deck.pdf"""
import re, subprocess, sys, tempfile, markdown
src, out = sys.argv[1], sys.argv[2]
text = open(src).read()
text = re.sub(r"^---\n.*?\n---\n", "", text, count=1, flags=re.S)          # drop front matter
slides = [s.strip() for s in re.split(r"\n---\n", text) if s.strip()]
css = """
@page { size: 13.333in 7.5in; margin: 0; }
body { margin: 0; font-family: -apple-system, 'Helvetica Neue', Arial, sans-serif; color: #1B3139; }
.slide { width: 13.333in; height: 7.5in; box-sizing: border-box; padding: 0.55in 0.8in; page-break-after: always;
         position: relative; background: #ffffff; border-top: 14px solid #FF3621; }
.slide:first-child { background: #1B3139; color: #ffffff; }
.slide:first-child h1 { color: #ffffff; font-size: 44px; } .slide:first-child strong { color: #FFB199; }
h1 { font-size: 34px; margin: 0 0 18px 0; color: #1B3139; } h1 .n { color: #FF3621; }
p, li { font-size: 21px; line-height: 1.38; } li { margin-bottom: 6px; }
table { border-collapse: collapse; width: 100%; font-size: 18px; margin-top: 6px; }
th { background: #1B3139; color: #fff; text-align: left; padding: 7px 10px; }
td { padding: 6px 10px; border-bottom: 1px solid #DCE0E2; } tr:nth-child(even) td { background: #F5F7F8; }
em { color: #5A6F77; } strong { color: #FF3621; } .slide:not(:first-child) td strong, .slide:not(:first-child) li strong { color: #C4271A; }
.footer { position: absolute; bottom: 0.25in; right: 0.8in; font-size: 12px; color: #8A9BA2; }
"""
html = ["<html><head><meta charset='utf-8'><style>", css, "</style></head><body>"]
for i, s in enumerate(slides, 1):
    s = re.sub(r"^# Slide \d+ · ", "# ", s)
    html.append(f"<div class='slide'>{markdown.markdown(s, extensions=['tables'])}"
                f"<div class='footer'>Harvest Lane Markets · Replenishment Copilot · {i}/{len(slides)}</div></div>")
html.append("</body></html>")
with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False) as f:
    f.write("\n".join(html)); path = f.name
chrome = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
subprocess.run([chrome, "--headless", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={out}", f"file://{path}"],
               check=True, capture_output=True)
print(f"wrote {out} ({len(slides)} slides)")
