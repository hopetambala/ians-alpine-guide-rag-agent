"""Render the small Markdown subset used in the bundled, allowlisted project guides."""
import html
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
GITHUB = "https://github.com/hopetambala/ians-alpine-guide-rag-agent/blob/main/"
LOCAL = {"setup.md": "/setup", "README.md": "/readme", "review/course-preparation.md": "/review"}


def inline(text, directory):
    pieces = []
    end = 0
    for match in re.finditer(r"\[([^\]]+)\]\(([^)]+)\)|`([^`]+)`|\*\*([^*]+)\*\*", text):
        pieces.append(html.escape(text[end:match.start()]))
        label, url, code, strong = match.groups()
        if url:
            if not url.startswith(("https://", "http://", "#")):
                local = (directory / url).resolve()
                relative = local.relative_to(ROOT).as_posix() if local.is_relative_to(ROOT) else ""
                url = LOCAL.get(relative, GITHUB + relative)
            pieces.append(f'<a href="{html.escape(url, quote=True)}">{html.escape(label)}</a>')
        elif code:
            pieces.append(f"<code>{html.escape(code)}</code>")
        else:
            pieces.append(f"<strong>{html.escape(strong)}</strong>")
        end = match.end()
    pieces.append(html.escape(text[end:]))
    return "".join(pieces)


def document_page(path):
    parts = []
    lines = iter(path.read_text().splitlines())
    for line in lines:
        if not line.strip():
            continue
        if line.startswith("```"):
            code = []
            for source in lines:
                if source.startswith("```"):
                    break
                code.append(source)
            parts.append("<pre><code>" + html.escape("\n".join(code)) + "</code></pre>")
        elif match := re.match(r"^(#{1,4}) (.+)", line):
            level = len(match[1])
            anchor = re.sub(r"[^\w -]", "", match[2].lower()).replace(" ", "-")
            parts.append(f'<h{level} id="{anchor}">{inline(match[2], path.parent)}</h{level}>')
        elif line.startswith("|"):
            rows = [line]
            for line in lines:
                if not line.startswith("|"):
                    break
                rows.append(line)
            parts.append('<div class="table-scroll"><table>')
            for i, row in enumerate(rows):
                if re.fullmatch(r"[|:\s-]+", row):
                    continue
                tag = "th" if i == 0 else "td"
                parts.append("<tr>" + "".join(f"<{tag}>{inline(cell.strip(), path.parent)}</{tag}>"
                             for cell in row.strip("|").split("|")) + "</tr>")
            parts.append("</table></div>")
        elif line.startswith("> "):
            parts.append("<blockquote>" + inline(line[2:], path.parent) + "</blockquote>")
        else:
            parts.append("<p>" + inline(line, path.parent) + "</p>")
    return ('''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport"
content="width=device-width,initial-scale=1"><title>Ian’s Alpine Guide · Field notes</title>
<link rel="stylesheet" href="/docs.css"><main><a href="/">← Ian’s Alpine Guide</a>'''
            + "".join(parts) + "</main></html>").encode()
