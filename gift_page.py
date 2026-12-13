"""Build the gift invitation as one offline-capable HTML file for print QR or email."""
import argparse
import base64
from pathlib import Path

SITE = Path(__file__).resolve().parent / "site"
PROJECT = "https://github.com/hopetambala/ians-alpine-guide-rag-agent/blob/main"
SETUP = PROJECT + "/setup.md"
COURSE_REVIEW = PROJECT + "/review/course-preparation.md"

# This is the public desk preview. All copy and the sample exercise are original.
PREVIEW = f"""
      <section id="preview" class="invite-preview" aria-labelledby="preview-title">
        <div><p class="eyebrow">A first lesson together</p><h2 id="preview-title">Get to know<br>your practice cord.</h2>
          <p>Lay your cord on a table. Find its two ends, then bring a little of the middle back alongside itself to make a U.</p>
          <p>If you haven’t got the cord handy, draw the same shape on paper.</p>
        </div>
        <div class="preview-check"><h3>Which part is the bight?</h3>
          <p>Point to it before you peek.</p>
          <details><summary>Reveal the answer</summary><p>The U-shaped bend in the middle is a bight. Trace it with your finger. Both ends of the cord are still free.</p></details>
          <p>In the full tutor, ask “What is a bight?” to find it in your own copy. Open the reading, then choose whether to save your knowledge check.</p>
        </div>
      </section>
      <section id="start" class="invite-start" aria-labelledby="start-title"><h2 id="start-title">Make the guide yours.</h2>
        <p>On your computer, follow the setup guide to import your copy of the book and start the study desk. You can use the desk in your browser or bring it into Claude, Codex, ChatGPT, or Cursor.</p>
        <div class="actions"><a class="primary" href="{SETUP}">Set up your guide <span aria-hidden="true">↗</span></a>
          <a class="inline-link" href="http://127.0.0.1:8741/">Open my running local guide →</a></div>
        <p class="status">The local guide opens on the computer where you started it. Your reading history and practice notes live there.</p>
      </section>
"""

COURSES = f"""
      <section id="courses" class="invite-courses" aria-labelledby="courses-title">
        <h2 id="courses-title">Take it to class.</h2>
        <p>Pick a course that interests you. The tutor can suggest readings and help you collect questions to bring to an instructor.</p>
        <div class="next-stops">
          <a href="https://wildernesstravelcourse.org/the-course/"><h2>Wilderness Travel Course <span aria-hidden="true">↗</span></h2><p>Explore the Sierra Club course and its outings.</p></a>
          <a href="https://www.internationalalpineguides.com/intro-mountaineering"><h2>Intro Mountaineering <span aria-hidden="true">↗</span></h2><p>Read the International Alpine Guides course description.</p></a>
        </div>
        <a class="inline-link" href="{COURSE_REVIEW}">Read the course preparation review →</a>
      </section>
"""


def build():
    page = (SITE / "index.html").read_text()
    image = "data:image/webp;base64," + base64.b64encode((SITE / "sierra.webp").read_bytes()).decode("ascii")
    css = (SITE / "style.css").read_text().replace("url('/sierra.webp')", "url('" + image + "')")
    script = (SITE / "gift.js").read_text()
    before, live = page.split("<!-- interactive-desk:begin -->")
    _, after = live.split("<!-- interactive-desk:end -->")
    _, footer = after.split("</main>")
    page = before + PREVIEW + COURSES + "</main>" + footer
    replacements = {
        '<link rel="stylesheet" href="/style.css">': "<style>" + css + "</style>",
        '<script defer src="/site.js"></script>': "",
        '<script defer src="/gift.js"></script>': "",
        '</body>': "<script>" + script + "</script>\n</body>",
        'src="/sierra.webp"': 'src="' + image + '"',
        '<a href="#path">Lessons</a><a href="#desk">Ask the tutor</a><a href="/companion">Companion</a>':
            '<a href="#preview">First lesson</a><a href="#start">Set up</a><a href="#courses">Courses</a>',
        'href="#path">Explore your lessons': 'href="#preview">Try your first lesson',
        'href="#lesson-cord-vocabulary"': 'href="#preview"',
        'href="#desk">Ask a book question': 'href="#preview">Meet your first book question',
        'href="/setup"': 'href="' + SETUP + '"',
        'Use the study desk here or connect your chat app.': 'Open the study desk on your computer or connect your chat app.',
    }
    for original, replacement in replacements.items():
        if page.count(original) != 1:
            raise ValueError("The gift template changed at " + original)
        page = page.replace(original, replacement)
    return page


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="Destination HTML file")
    destination = parser.parse_args().output
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(build(), encoding="utf-8")
