"""Render docs/writeup.md into a static Hugging Face Space (index.html + figure + README with sdk: static).
Usage: python scripts/build_writeup_space.py <out-dir>"""
import pathlib, shutil, sys
import markdown

ROOT = pathlib.Path(__file__).resolve().parents[1]
out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
md = (ROOT / "docs/writeup.md").read_text()
body = markdown.markdown(md, extensions=["tables", "fenced_code"])
html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>PrecisionPatch</title>
<style>
:root {{ --bg:#fff; --ink:#1b1f24; --muted:#5a6370; --line:#d9dee4; --code:#f4f6f8; --accent:#1d6a85; }}
@media (prefers-color-scheme: dark) {{ :root {{ --bg:#111418; --ink:#e6eaee; --muted:#9aa4af; --line:#2a3139; --code:#1a1f25; --accent:#62b3d0; }} }}
body {{ margin:0; background:var(--bg); color:var(--ink); font:16px/1.65 system-ui,-apple-system,"Segoe UI",sans-serif; }}
main {{ max-width:760px; margin:0 auto; padding:24px 16px 64px; }}
h1 {{ font-size:1.6em; line-height:1.3; }} h2 {{ margin-top:1.8em; border-bottom:1px solid var(--line); padding-bottom:.2em; }}
a {{ color:var(--accent); }} img {{ max-width:100%; background:#fff; border:1px solid var(--line); border-radius:6px; }}
table {{ border-collapse:collapse; width:100%; font-size:.95em; display:block; overflow-x:auto; }}
th,td {{ border:1px solid var(--line); padding:6px 8px; text-align:left; }}
code {{ background:var(--code); padding:1px 4px; border-radius:4px; font-size:.9em; }}
pre {{ background:var(--code); padding:12px; border-radius:6px; overflow-x:auto; }} pre code {{ padding:0; }}
</style></head><body><main>{body}</main></body></html>"""
(out / "index.html").write_text(html)
shutil.copy(ROOT / "figures/main_test.png", out / "main_test.png")
(out / "README.md").write_text("""---
title: PrecisionPatch
emoji: 🧮
colorFrom: blue
colorTo: gray
sdk: static
pinned: false
license: apache-2.0
short_description: A Halo-trained 4B model proposing verified FP fixes
---

Writeup for the White Circle Halo Competition (track ft-hf). See index.html.
""")
print("built", out)
