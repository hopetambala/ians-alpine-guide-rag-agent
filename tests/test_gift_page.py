import base64
import importlib.util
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
    @unittest.skipUnless(importlib.util.find_spec("playwright"), "Install Playwright and Chromium")
    def test_compass_loops_until_unwrapped_and_stops_on_reveal(self):
        from playwright.sync_api import expect, sync_playwright

        html = build()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(reduced_motion="no-preference")
            page.route("**/*", lambda route: route.fulfill(content_type="text/html", body=html))
            page.goto("https://example.org/gift/")
            stage = page.locator(".compass-stage")
            pause = page.get_by_role("button", name="Pause compass")
            pause.click()
            states = stage.evaluate("""stage => {
                const loops = stage.getAnimations({subtree: true})
                    .filter(a => a.effect.getTiming().iterations === Infinity)
                for (const animation of loops) {
                    const {delay, duration} = animation.effect.getTiming()
                    animation.currentTime = delay + duration * 2.35
                }
                return Object.fromEntries(loops.map(a => [a.animationName, a.playState]))
            }""")
            self.assertEqual(states, dict.fromkeys(
                ["drift-dial", "seek-north", "sway-tag", "lens-reflection"], "paused"))
            expect(page.locator("#field-guide")).to_be_hidden()
            page.get_by_role("button", name="Resume compass").click()
            expect(pause).to_be_visible()
            # Compare the last idle frame and first opening frame in one browser task.
            before, after = page.evaluate("""() => {
                const parts = document.querySelectorAll(".compass-needle,.compass-bezel,.parcel-tag")
                const angles = () => Array.from(parts, node => getComputedStyle(node).transform)
                const before = angles()
                document.getElementById("unwrap-gift").click()
                return [before, angles()]
            }""")
            self.assertEqual(before, after)
            expect(page.locator("#gift-screen")).to_be_hidden(timeout=9000)
            expect(page.locator("#guide-title")).to_be_visible()
            self.assertEqual(stage.evaluate("s => s.getAnimations({subtree: true}).length"), 0)
            browser.close()

    @unittest.skipUnless(importlib.util.find_spec("playwright"), "Install Playwright and Chromium")
    def test_wrapped_before_guide_media_loads(self):
        from playwright.sync_api import expect, sync_playwright

        # Inspect layout during parsing, before a late script could hide a flash.
        marker = '<div class="hero-art">'
        probe = """<script>
          window.initialView = ["gift-screen", "guide-title"].map(
            id => document.getElementById(id).getClientRects().length > 0)
        </script>"""
        page_html = build().replace(marker, probe + marker, 1)
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(reduced_motion="reduce")
            page.route("**/*", lambda route: route.fulfill(content_type="text/html", body=page_html))
            for fragment in ("", "#book=" + "A" * 43, "#sample"):
                with self.subTest(fragment=fragment):
                    # Force a new document, not a same-page hash change.
                    page.goto("about:blank")
                    page.goto("https://example.org/gift/" + fragment)
                    wrapped = fragment != "#sample"
                    self.assertEqual(page.evaluate("window.initialView"), [wrapped, not wrapped])
                    if wrapped:
                        expect(page.locator("#compass-motion")).to_be_hidden()
                        self.assertEqual(page.locator(".compass-stage").evaluate(
                            "s => s.getAnimations({subtree: true}).length"), 0)
                        page.locator("#unwrap-gift").click()
                    expect(page.locator("#guide-title")).to_be_visible()
                    self.assertEqual(page.locator("[data-download-book]").first.is_visible(),
                                     fragment.startswith("#book="))
            browser.close()

    def test_panoramic_opening_is_the_default_for_the_printed_card_and_local_desk(self):
        public_page = build()
        for page in (public_page, (SITE / "index.html").read_text()):
            body = next(attrs for tag, attrs in GiftMarkup(page).nodes if tag == "body")
            self.assertEqual(body["data-opening"], "panorama")
            self.assertEqual("data-invitation" in body, page == public_page)

    def test_local_and_public_pages_lead_with_the_same_agent_handoff(self):
        for page in ((SITE / "index.html").read_text(), build()):
            nodes = GiftMarkup(page).nodes
            hero, handoff = page.split('<section id="agent-setup"', 1)
            self.assertIn("10th edition", hero)
            self.assertIn("<em>Mountaineering: The Freedom of the Hills</em>", hero)
            self.assertIn("data-card-unlocked", handoff)
            self.assertIn("data-card-instructions", handoff)
            self.assertIn("data-download-book", hero)
            self.assertIn('name="referrer" content="no-referrer"', hero)
            self.assertNotIn("#book=", page)
            self.assertFalse(any(tag == "input" and attrs.get("type") == "file" for tag, attrs in nodes))
            self.assertIn('id="start-guide" href="#agent-setup"', hero)
            for term in ("AI harness", "RAG-based AI Agent", "retrieval-augmented generation (RAG)"):
                self.assertIn(term, hero)
            for term in ("Claude Code", "Codex", "EPUB"):
                self.assertIn(term, handoff)
            self.assertLess(hero.index("data-download-book"), hero.index('id="start-guide"'))
            prompt = next(attrs for tag, attrs in nodes if tag == "textarea" and attrs["id"] == "setup-prompt")
            self.assertIn("readonly", prompt)
            self.assertIn("https://github.com/hopetambala/ians-alpine-guide-rag-agent", handoff)
            self.assertIn("https://hopetambala.github.io/ians-alpine-guide-rag-agent/setup.md", handoff)
            self.assertIn("call guide_status", handoff)
            self.assertIn("secure tunnel", handoff)

    @unittest.skipUnless(importlib.util.find_spec("playwright"), "Install Playwright and Chromium")
    def test_client_selection_and_first_chat_on_phone_and_desktop(self):
        from playwright.sync_api import expect, sync_playwright

        html = build()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            for width in (390, 1280):
                with self.subTest(width=width):
                    page = browser.new_page(viewport={"width": width, "height": 844},
                                            reduced_motion="reduce")
                    page.route("**/*", lambda route: route.fulfill(content_type="text/html", body=html))
                    page.add_init_script("""Object.defineProperty(navigator, 'clipboard', {
                        value: {writeText: async text => { window.copied = text }}
                    })""")
                    card = "A" * 43
                    page.goto("https://example.org/gift/#book=" + card)
                    page.locator("#unwrap-gift").click()
                    page.locator("#start-guide").click()
                    expect(page.locator(".save-book")).to_be_in_viewport()
                    expect(page.get_by_role("radio", name="Claude Code")).to_be_checked()
                    for client, other, detail in (("Claude Code", "Codex", "local scope"),
                                                  ("Codex", "Claude Code", "local Codex configuration")):
                        page.get_by_role("radio", name=client).check()
                        expect(page.locator("#copy-prompt")).to_have_text("Copy setup message")
                        label = ("Claude Code setup prompt that should do everything for you"
                                 if client == "Claude Code" else "Codex setup message")
                        expect(page.locator("#setup-label")).to_have_text(label)
                        for step in (".connect-app", ".first-chat"):
                            expect(page.locator(f'{step} [data-client="{client}"]')).to_be_visible()
                            expect(page.locator(f'{step} [data-client="{other}"]')).to_be_hidden()
                        page.locator("#copy-prompt").click()
                        expect(page.locator("#copy-status")).to_contain_text(client)
                        copied = page.evaluate("window.copied")
                        self.assertEqual(copied, page.locator("#setup-prompt").input_value())
                        self.assertIn(detail, copied)
                        self.assertIn("alpine-guide MCP", copied)
                        self.assertNotIn(other, copied)
                        self.assertNotIn(card, copied)
                        self.assertTrue(page.evaluate("document.body.scrollWidth <= innerWidth"))
                    page.locator('[data-copy-from="first-prompt"]').click()
                    first = page.evaluate("window.copied")
                    self.assertLess(first.index("guide_status"), first.index("ask_guide"))
                    self.assertIn("What is a bight?", first)
                    self.assertNotIn(card, first)
                    page.close()
            browser.close()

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
        self.assertIn(SETUP, links)
        self.assertFalse(any(urlsplit(link).hostname in {"127.0.0.1", "localhost"} for link in links))
        self.assertNotIn("#lesson-cord-vocabulary", links)
        self.assertNotIn("Which part is the bight?", page)
        self.assertTrue({"unwrap-gift", "skip-gift", "replay-gift", "gift-screen", "field-guide", "preview"} <= ids)
        self.assertFalse(any(tag == "form" or tag == "script" and "src" in attrs for tag, attrs in nodes))
        picture = next(attrs["src"] for tag, attrs in nodes if tag == "img")
        self.assertTrue(picture.startswith("data:image/webp;base64,"))
        self.assertEqual(base64.b64decode(picture.split(",", 1)[1]), (SITE / "sierra.webp").read_bytes())
        video = next(attrs for tag, attrs in nodes if tag == "video")
        self.assertIn("controls", video)
        self.assertNotIn("autoplay", video)
        for attr, filename in (("poster", "contour-preview.png"), ("src", "contour-preview.mp4")):
            self.assertEqual(base64.b64decode(video[attr].split(",", 1)[1]), (SITE / filename).read_bytes())
        prompts = {attrs["data-copy-from"] for tag, attrs in nodes if tag == "button" and "data-copy-from" in attrs}
        self.assertEqual(prompts, {"setup-prompt", "first-prompt", "map-prompt", "course-prompt",
                                   "practice-prompt", "area-prompt", "next-prompt"})
        self.assertTrue(prompts <= ids)
        self.assertIn("Use Ian’s Alpine Guide to explain what a contour interval is", page)
        self.assertIn("Chapter 5, Navigation and Communication → Contour Lines", page)
        self.assertNotIn("/api/", page)
        self.assertNotIn("/sierra.webp", page)
        self.assertNotIn("Loading lessons", page)
        self.assertIn("prefers-reduced-motion", page)
