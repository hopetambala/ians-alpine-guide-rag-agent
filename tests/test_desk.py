"""Exercise browser-only study behavior without a personal book or notebook."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

from curriculum import LESSONS, REVIEW
from guide import database


@unittest.skipUnless(importlib.util.find_spec("playwright") and importlib.util.find_spec("mcp"),
                     "Install Playwright, Chromium and requirements-mcp.txt for browser checks")
class DeskTest(unittest.TestCase):
    def test_gift_to_lesson_and_saved_review(self):
        from playwright.sync_api import expect, sync_playwright
        from review.study_eval import local_desk

        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "desk.sqlite3"
        with database(path) as db, db:
            db.execute("INSERT INTO corpus VALUES ('Fixture', 10, 'book', '0123456789abcdef', 0, 0)")
            db.execute("INSERT INTO publication VALUES ('epub', 'Fixture', '', 1, 2)")
            db.executemany("INSERT INTO sections(chapter,heading,locator,blocks) VALUES (?,?,?,?)",
                           [(unit["chapter"], unit["section"], unit["id"], "[]") for unit in LESSONS[:2]])

        first, second = LESSONS[:2]
        review, _, correct = REVIEW[first["id"]][2][0]
        with local_desk(path) as port, sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(viewport={"width": 390, "height": 844}, reduced_motion="reduce")
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.set_default_timeout(5000)
            page.goto(f"http://127.0.0.1:{port}/")
            page.locator("#unwrap-gift").click()
            page.locator(".site-head a[href='#desk']").click()
            expect(page.locator("#desk")).to_be_in_viewport()
            page.locator("#start-session").click()
            turn = page.locator("#answer article").last
            expect(turn.locator("legend")).to_have_text(first["question"])
            with page.expect_popup() as popup:
                turn.locator("a[href^='/read/']").click()
            expect(popup.value.locator("h1")).to_have_text(first["section"])
            expect(popup.value.locator("a")).to_have_attribute("href", "/#desk")
            popup.value.close()

            def grade(container, choice, save=False):
                container.get_by_role("radio").nth(choice).check()
                consent = container.get_by_role("checkbox")
                expect(consent).not_to_be_checked()
                if save:
                    consent.check()
                container.get_by_role("button", name="Check my answer").click()

            grade(turn, first["correct"])
            expect(turn.locator(".feedback")).to_contain_text(first["feedback"])
            expect(page.locator("#progress")).to_contain_text("0 of 10")
            desktop = browser.new_page()
            desktop.goto(f"http://127.0.0.1:{port}/#desk")
            expect(desktop.locator("#lesson legend")).to_have_text(first["question"])
            expect(desktop.locator("#desk")).to_be_in_viewport()
            grade(turn, (first["correct"] + 1) % len(first["options"]), save=True)
            expect(turn.locator(".feedback")).to_contain_text("Saved for review")
            # The older tab must reload the current review before offering another save.
            grade(desktop.locator("#lesson"), first["correct"], save=True)
            desktop.get_by_role("button", name="Open the current question").click(timeout=5000)
            expect(desktop.locator("#lesson legend")).to_have_text(review)
            expect(desktop.locator("#lesson input[type=checkbox]")).not_to_be_checked()
            panel = page.locator("#lesson")
            expect(panel.locator("legend")).to_have_text(review)
            page.locator(".site-head a[href='#path']").click()
            page.reload()
            expect(panel.locator("legend")).to_have_text(review)
            grade(panel, correct, save=True)
            expect(panel.locator(".feedback")).to_contain_text("Quiz result saved")
            expect(page.locator("#progress")).to_contain_text("1 of 10")
            panel.get_by_role("button", name="Continue studying").click()
            expect(turn.locator("legend")).to_have_text(second["question"])
            turn.locator("a[href^='#lesson-']").click()
            page.wait_for_url("**/#lesson-" + second["id"])
            page.reload()
            expect(panel.locator("h3")).to_have_text(second["title"])
            self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
            self.assertEqual(errors, [])
            browser.close()
