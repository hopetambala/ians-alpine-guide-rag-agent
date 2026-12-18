"""A local, revision-bound reader. Never serve executable content from the EPUB."""
import json
from html import escape


def render(db, revision, sid):
    row = db.execute("SELECT * FROM sections WHERE id=?", (sid,)).fetchone()
    if not row:
        return None
    heading = escape(row["heading"])
    blocks = []
    for item in json.loads(row["blocks"]):
        if "image" in item:
            blocks.append(f'<img loading="lazy" src="/figure/{revision}/{item["image"]}" alt="{escape(item["alt"], quote=True)}">')
        elif "table" in item:
            rows = []
            for cells in item["table"]:
                rows.append("<tr>" + "".join(f"<td>{escape(cell)}</td>" for cell in cells) + "</tr>")
            blocks.append('<div class="table-scroll"><table>' + "".join(rows) + "</table></div>")
        elif "caption" in item:
            blocks.append(f'<p class="caption">{escape(item["caption"])}</p>')
        elif "text" in item:
            blocks.append(f'<p>{escape(item["text"])}</p>')
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{heading} · Ian’s Alpine Guide</title>
<link rel="stylesheet" href="/style.css"></head><body><main class="reader">
<a href="/#desk">← Study desk</a><p class="status">Freedom of the Hills · 10th edition · {escape(row['chapter'])}</p>
<h1>{heading}</h1>{''.join(blocks)}<footer>EPUB location · {escape(row['locator'])}</footer></main></body></html>""".encode()
