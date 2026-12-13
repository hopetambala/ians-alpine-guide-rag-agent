"""Build the gift invitation as one offline-capable HTML file for print QR or email."""
import argparse
import base64
from html import escape
from pathlib import Path

from course_paths import PATHS
from curriculum import LESSONS

SITE = Path(__file__).resolve().parent / "site"
PROJECT = "https://github.com/hopetambala/ians-alpine-guide-rag-agent/blob/main"
SETUP = PROJECT + "/setup.md"
COURSE_REVIEW = PROJECT + "/review/course-preparation.md"

# This is the public desk preview. All copy and the sample exercise are original.
PREVIEW = f"""
      <section id="preview" class="invite-preview" aria-labelledby="preview-title">
        <div><p class="eyebrow">A first lesson together</p><h2 id="preview-title">Get to know<br> your practice cord.</h2>
          <p>Lay your cord on a table. Find its two ends, then bring a little of the middle back alongside itself to make a U.</p>
          <p>If you haven’t got the cord handy, draw the same shape on paper.</p>
        </div>
        <div class="preview-check"><h3>Which part is the bight?</h3>
          <p>Point to it before you peek.</p>
          <details><summary>Reveal the answer</summary><p>The U-shaped bend in the middle is a bight. Trace it with your finger. Both ends of the cord are still free.</p></details>
          <p>In the full tutor, ask “What is a bight?” to find it in the book Hope bought you. Open the reading, then choose whether to save your knowledge check.</p>
        </div>
      </section>
      <section id="start" class="invite-start" aria-labelledby="start-title"><h2 id="start-title">Open your study desk.</h2>
        <p>Once you’ve followed the setup guide and started the desk, open it in your browser to read, ask a question, or choose a lesson.</p>
        <div class="actions"><a class="primary" href="http://127.0.0.1:8741/">Open my running local guide <span aria-hidden="true">↗</span></a></div>
        <p class="status">The local guide opens on the computer where you started it. Your saved checks, equipment inventory and practice notes live there. In Companion, choose a course goal or look up official weather, avalanche and access sources for a supported area.</p>
      </section>
"""

def course_preview(code, name):
    titles = {lesson["id"]: lesson["title"] for lesson in LESSONS}
    items = "".join(f"<li>{escape(titles[key])}</li>" for key in PATHS[code])
    return f"<details><summary>Preview the {len(PATHS[code])} {name} lessons</summary><ol>{items}</ol></details>"


COURSES = f"""
      <section id="courses" class="invite-courses" aria-labelledby="courses-title">
        <h2 id="courses-title">Take it to class.</h2>
        <p>Pick a course that interests you. The tutor can suggest readings and help you collect questions to bring to an instructor.</p>
        <div class="next-stops">
          <a href="https://wildernesstravelcourse.org/the-course/"><h2>Wilderness Travel Course <span aria-hidden="true">↗</span></h2><p>Explore the Sierra Club course and its outings.</p></a>
          <a href="https://www.internationalalpineguides.com/intro-mountaineering"><h2>Intro Mountaineering <span aria-hidden="true">↗</span></h2><p>Read the International Alpine Guides course description.</p></a>
        </div>
        <div class="course-previews">
          {course_preview("wtc", "WTC")}
          {course_preview("iag", "IAG")}
        </div>
        <a class="inline-link" href="{COURSE_REVIEW}">Read the course preparation review →</a>
      </section>
"""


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
    _, footer = after.split("</main>")
    page = before + PREVIEW + COURSES + "</main>" + footer
    replacements = {
        '<link rel="stylesheet" href="/style.css">': "<style>" + css + "</style>",
        '<script defer src="/site.js"></script>': "",
        '<script defer src="/gift-book.js"></script>': "",
        '<script defer src="/gift.js"></script>': "",
        '</body>': scripts + "\n</body>",
        'src="/sierra.webp"': 'src="' + image + '"',
        '<a href="#path">Lessons</a><a href="/companion">Companion</a>':
            '<a href="#preview">First lesson</a><a href="#courses">Courses</a>',
        'href="#lesson-cord-vocabulary">Try a lesson first': 'href="#preview">Try a lesson first',
        'href="#lesson-cord-vocabulary">Try the cord lesson': 'href="#preview">Try the cord lesson',
        'href="#desk">Ask a book question': 'href="#preview">Meet your first book question',
        'href="/setup"': 'href="' + SETUP + '"',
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
