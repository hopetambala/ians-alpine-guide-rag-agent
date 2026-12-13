import base64
import unittest
from html.parser import HTMLParser
from urllib.parse import urlsplit

from gift_page import COURSE_REVIEW, SETUP, SITE, build


class GiftMarkup(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.nodes = []
        self.feed(html)

    def handle_starttag(self, name, attrs):
        self.nodes.append((name, dict(attrs)))


class GiftInvitationTests(unittest.TestCase):
    def test_local_and_public_pages_lead_with_the_same_agent_handoff(self):
        for page in ((SITE / "index.html").read_text(), build()):
            nodes = GiftMarkup(page).nodes
            hero, handoff = page.split('<section id="agent-setup"', 1)
            self.assertIn("a standard textbook for beginning mountaineers", hero)
            self.assertIn("<em>Mountaineering: The Freedom of the Hills</em>, 10th edition", hero)
            self.assertIn("Hope bought you", hero)
            self.assertIn("Scan the QR code on your personal printed gift card", hero)
            self.assertIn("Save it on the computer", hero)
            self.assertIn("file’s local path", hero)
            self.assertIn("download the EPUB from my printed gift card. Ask me for its local file path", handoff)
            book = page.split('<article id="your-book">', 1)[1].split("</article>", 1)[0]
            self.assertIn("Your gift includes the complete EPUB", book)
            self.assertIn("Open the file Hope gave you", book)
            self.assertIn("data-download-book", book)
            self.assertIn("data-card-instructions", book)
            self.assertNotIn("mountaineers.org", book)
            self.assertIn('name="referrer" content="no-referrer"', hero)
            self.assertNotIn("#book=", page)
            self.assertFalse(any(tag == "input" and attrs.get("type") == "file" for tag, attrs in nodes))
            self.assertIn('id="start-guide" href="#agent-setup">Connect your personal AI agent', hero)
            self.assertLess(handoff.index('id="setup-prompt"'), handoff.index('id="how"'))
            prompt = next(attrs for tag, attrs in nodes if tag == "textarea" and attrs["id"] == "setup-prompt")
            self.assertIn("readonly", prompt)
            self.assertIn("https://github.com/hopetambala/ians-alpine-guide-rag-agent.", handoff)
            self.assertIn("https://hopetambala.github.io/ians-alpine-guide-rag-agent/setup.md", handoff)
            self.assertIn("call guide_status", handoff)
            self.assertIn("standard ChatGPT web chat, you run those commands", handoff)

    def test_offline_invitation_has_working_destinations_and_embedded_assets(self):
        page = build()
        nodes = GiftMarkup(page).nodes
        ids = {attrs["id"] for _, attrs in nodes if "id" in attrs}
        links = {attrs["href"] for tag, attrs in nodes if tag == "a"}
        for url in links:
            if url.startswith("#"):
                self.assertIn(url[1:], ids)
            else:
                self.assertIn(urlsplit(url).scheme, {"http", "https"})
        self.assertTrue({SETUP, COURSE_REVIEW, "http://127.0.0.1:8741/",
                         "https://wildernesstravelcourse.org/the-course/",
                         "https://www.internationalalpineguides.com/intro-mountaineering"} <= links)
        self.assertTrue({"unwrap-gift", "skip-gift", "replay-gift", "gift-screen", "field-guide", "preview"} <= ids)
        self.assertFalse(any(tag == "form" or tag == "script" and "src" in attrs for tag, attrs in nodes))
        picture = next(attrs["src"] for tag, attrs in nodes if tag == "img")
        self.assertTrue(picture.startswith("data:image/webp;base64,"))
        self.assertEqual(base64.b64decode(picture.split(",", 1)[1]), (SITE / "sierra.webp").read_bytes())
        self.assertNotIn("/api/", page)
        self.assertNotIn("/sierra.webp", page)
        self.assertNotIn("Loading lessons", page)
        self.assertIn("prefers-reduced-motion", page)
