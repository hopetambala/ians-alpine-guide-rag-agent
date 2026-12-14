import base64
import unittest
from html.parser import HTMLParser
from urllib.parse import urlsplit

from gift_page import SETUP, SITE, build


class GiftMarkup(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.nodes = []
        self.feed(html)

    def handle_starttag(self, name, attrs):
        self.nodes.append((name, dict(attrs)))


class GiftInvitationTests(unittest.TestCase):
    def test_panoramic_opening_is_the_default_for_the_printed_card_and_local_desk(self):
        for page in (build(), (SITE / "index.html").read_text()):
            body = next(attrs for tag, attrs in GiftMarkup(page).nodes if tag == "body")
            self.assertEqual(body["data-opening"], "panorama")

    def test_local_and_public_pages_lead_with_the_same_agent_handoff(self):
        for page in ((SITE / "index.html").read_text(), build()):
            nodes = GiftMarkup(page).nodes
            hero, handoff = page.split('<section id="agent-setup"', 1)
            self.assertIn("10th edition", hero)
            self.assertIn("<em>Mountaineering: The Freedom of the Hills</em>", hero)
            self.assertIn("data-card-unlocked", hero)
            self.assertIn("data-card-instructions", hero)
            self.assertIn("data-download-book", hero)
            self.assertIn('name="referrer" content="no-referrer"', hero)
            self.assertNotIn("#book=", page)
            self.assertFalse(any(tag == "input" and attrs.get("type") == "file" for tag, attrs in nodes))
            self.assertIn('id="start-guide" href="#agent-setup"', hero)
            prompt = next(attrs for tag, attrs in nodes if tag == "textarea" and attrs["id"] == "setup-prompt")
            self.assertIn("readonly", prompt)
            self.assertIn("https://github.com/hopetambala/ians-alpine-guide-rag-agent", handoff)
            self.assertIn("https://hopetambala.github.io/ians-alpine-guide-rag-agent/setup.md", handoff)
            self.assertIn("call guide_status", handoff)
            self.assertIn("secure tunnel", handoff)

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
        self.assertTrue({SETUP, "http://127.0.0.1:8741/"} <= links)
        self.assertNotIn("#lesson-cord-vocabulary", links)
        self.assertNotIn("Which part is the bight?", page)
        self.assertTrue({"unwrap-gift", "skip-gift", "replay-gift", "gift-screen", "field-guide", "preview"} <= ids)
        self.assertFalse(any(tag == "form" or tag == "script" and "src" in attrs for tag, attrs in nodes))
        picture = next(attrs["src"] for tag, attrs in nodes if tag == "img")
        self.assertTrue(picture.startswith("data:image/webp;base64,"))
        self.assertEqual(base64.b64decode(picture.split(",", 1)[1]), (SITE / "sierra.webp").read_bytes())
        self.assertNotIn("/api/", page)
        self.assertNotIn("/sierra.webp", page)
        self.assertNotIn("Loading lessons", page)
        self.assertIn("prefers-reduced-motion", page)
