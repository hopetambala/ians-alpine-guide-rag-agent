"""Build the gift invitation as one offline-capable HTML file for print QR or email."""
import argparse
import base64
from pathlib import Path

SITE = Path(__file__).resolve().parent / "site"
PROJECT = "https://github.com/hopetambala/ians-alpine-guide-rag-agent/blob/main"
SETUP = PROJECT + "/setup.md"


def build():
    page = (SITE / "index.html").read_text()
    image = "data:image/webp;base64," + base64.b64encode((SITE / "sierra.webp").read_bytes()).decode("ascii")
    css = (SITE / "style.css").read_text().replace("url('/sierra.webp')", "url('" + image + "')")
    terrain = base64.b64encode((SITE / "terrain.webp").read_bytes()).decode("ascii")
    css = css.replace("url('/terrain.webp')", "url('data:image/webp;base64," + terrain + "')")
    scripts = "\n".join("<script>" + (SITE / filename).read_text() + "</script>"
                        for filename in ("gift-book.js", "gift.js"))
    before, live = page.split("<!-- interactive-desk:begin -->")
    _, after = live.split("<!-- interactive-desk:end -->")
    page = before + after
    replacements = {
        '<body class="gift-home"': '<body class="gift-home" data-invitation',
        '<link rel="stylesheet" href="/style.css">': "<style>" + css + "</style>",
        '<script defer src="/site.js"></script>': "",
        '<script defer src="/gift-book.js"></script>': "",
        '<script defer src="/gift.js"></script>': "",
        '</body>': scripts + "\n</body>",
        'src="/sierra.webp"': 'src="' + image + '"',
        'href="/setup"': 'href="' + SETUP + '"',
    }
    for attr, filename, mime in (("poster", "contour-preview.png", "image/png"),
                                 ("src", "contour-preview.mp4", "video/mp4")):
        data = base64.b64encode((SITE / filename).read_bytes()).decode("ascii")
        replacements[f'{attr}="/{filename}"'] = f'{attr}="data:{mime};base64,{data}"'
    for original, replacement in replacements.items():
        if page.count(original) != 1:
            raise ValueError("The gift template changed at " + original)
        page = page.replace(original, replacement)
    return page


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="Destination HTML file")
    args = parser.parse_args()
    destination = args.output
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(build(), encoding="utf-8")
