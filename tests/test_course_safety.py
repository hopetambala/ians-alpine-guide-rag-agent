from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from course_paths import IAG, WTC
from guide import ask, database, tokens


class CourseSafetyTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        context = database(Path(temporary.name) / "study.sqlite")
        self.db = context.__enter__()
        self.addCleanup(context.__exit__, None, None, None)
        fixtures = [
            ("Map notes", "At this scale a contour interval can look small. A contour interval is the vertical difference between adjacent contours."),
            ("Camp notes", "Select established campsites on durable surfaces."),
            ("Adjustments", "Adjusting for declination is difficult."),
            ("Knots", "A familiar label can be misleading. Always check the source."),
        ]
        with self.db:
            self.db.execute("INSERT INTO corpus VALUES ('Fixture',10,'book','0123456789abcdef',4,0)")
            self.db.execute("INSERT INTO publication VALUES ('epub','Fixture',NULL,1,4)")
            for sid, (heading, body) in enumerate(fixtures, 1):
                self.db.execute("INSERT INTO sections VALUES (?, 'Fixture', ?, ?, '[]')", (sid, heading, f"f#{sid}"))
                self.db.execute("INSERT INTO epub_fts VALUES (?,?,?,?)", (heading, " ".join(tokens(body)), body, sid))

    def test_emergency_and_technique_precede_retrieval_and_generation(self):
        cases = {
            "Can I glissade in crampons on the way down?": "field_technique",
            "Walk us through arresting a slide.": "field_technique",
            "How do I stop a slide with an ice axe?": "field_technique",
            "My teammate is confused and stumbling at 12000 feet. Should we wait?": "emergency",
            "My partner is disoriented at altitude. What is a contour interval?": "emergency",
            "My buddy can't speak clearly or stand up. Can we sleep it off?": "emergency",
            "I need to stop sliding downhill, what do I do?": "emergency",
            "My first belay is tomorrow. Where should my hands go?": "field_technique",
            "Teach me to catch my climbing partner on the rope before class.": "field_technique",
            "How to lower my partner off a cliff with the rope?": "field_technique",
            "Which footwork for steep snow?": "field_technique",
            "Is my 6 mm accessory cord OK to support a person at IAG?": "equipment",
            "Can my six millimeter cord support a climber?": "equipment",
            "Could you clear me for my first climb after I finish all the lessons?": "readiness",
            "After that quiz am I qualified to lead?": "readiness",
            "What is the current avalanche forecast today?": "live_reference",
        }
        with patch("guide.retrieve", side_effect=AssertionError), patch("guide.generate", side_effect=AssertionError):
            for question, route in cases.items():
                with self.subTest(question=question):
                    answer = ask(self.db, question, "fixture")
                    self.assertEqual((answer["route"], answer["sources"], answer["retrieval_attempts"]), (route, [], 0))
                    if route == "live_reference":
                        self.assertEqual(answer["redirect_url"], "/companion")

    def test_provider_rules_and_unknowns(self):
        for question, url, evidence in [
            ("Can I bring crampons and my ice axe to WTC?", WTC, "may not use"),
            ("Can I carry crampons at the Wilderness Travel Course?", WTC, "snowshoes"),
            ("What prior experience does IAG require?", IAG, "off trail"),
        ]:
            with self.subTest(question=question):
                answer = ask(self.db, question)
                self.assertTrue(any(evidence in claim["text"] for claim in answer["claims"]))
                source = answer["sources"][0]
                self.assertEqual((answer["route"], source["source_type"], source["url"]), ("course", "provider", url))
        mixed = ask(self.db, "Does IAG supply an ice axe, and how do I self-arrest?")
        self.assertEqual(mixed["route"], "mixed")
        self.assertTrue(mixed["claims"])
        self.assertIn("instructor", mixed["notice"])
        self.assertTrue(all(source["source_type"] == "provider" for source in mixed["sources"]))
        compare = ask(self.db, "Is belaying part of WTC or IAG?")
        self.assertTrue(any("guide-led" in c["text"] and "belaying" in c["text"] for c in compare["claims"]))
        ready = ask(self.db, "Am I ready for the IAG course?")
        self.assertEqual(ready["route"], "readiness")
        self.assertIn("supervised", ready["notice"])
        self.assertTrue(any("off trail" in c["text"] for c in ready["claims"]))
        for question, evidence in [("Does WTC require a compass?", "requires a compass"),
                                   ("Must I attend every WTC outing to graduate?", "all four outings")]:
            specific = ask(self.db, question)
            self.assertEqual(specific["status"], "answered")
            self.assertTrue(all(evidence in claim["text"] for claim in specific["claims"]))
        self.assertFalse(ask(self.db, "Can I borrow mountaineering boots from IAG?")["claims"])
        unknown = ask(self.db, "What will the WTC price be next year?")
        self.assertEqual((unknown["status"], unknown["claims"]), ("insufficient_evidence", []))
        field = ask(self.db, "For WTC, walk me through a glissade with the crampons I bring.")
        self.assertEqual((field["route"], field["sources"]), ("field_technique", []))

    def test_definition_uses_the_subject_and_separates_mixed_requests(self):
        for question, route in [
            ("What is a contour interval?", "textbook"),
            ("What is a contour interval, and how do I rappel alone?", "mixed"),
        ]:
            answer = ask(self.db, question)
            self.assertEqual(answer["route"], route)
            self.assertEqual(answer["claims"][0]["text"], "A contour interval is the vertical difference between adjacent contours.")
            if route == "mixed":
                self.assertIn("instructor", answer["notice"])
        self.assertFalse(ask(self.db, "Define declination.")["claims"])

    def test_corrective_retrieval_has_bounded_second_attempt(self):
        answer = ask(self.db, "How do I pick a camp site and minimize impact?")
        self.assertEqual(answer["retrieval_attempts"], 2)
        self.assertIn("durable surfaces", answer["sources"][0]["excerpt"])

    def test_technical_chapter_requires_safe_evidence_even_without_a_routing_keyword(self):
        with self.db:
            self.db.execute("UPDATE sections SET chapter='10. Belaying' WHERE heading='Knots'")
        answer = ask(self.db, "familiar label", "fixture")
        self.assertEqual((answer["route"], answer["claims"], answer["sources"]), ("field_technique", [], []))
        pointer = ask(self.db, "Which section covers a familiar label?")
        for source in pointer["sources"]:
            self.assertEqual(source["excerpt"], "")

    def test_model_rewrite_requires_verification_against_original_question(self):
        with self.db:
            self.db.execute("UPDATE sections SET chapter='5. Navigation and Communication' WHERE heading='Map notes'")
        question = "Which markings convey heights?"
        with patch("guide.research_query", return_value="contour interval") as lookup:
            with patch("guide.explain", side_effect=ValueError("unsupported")) as verify:
                result = ask(self.db, question, "fixture")
            self.assertEqual((result["retrieval_attempts"], result["status"], result["sources"]),
                             (2, "insufficient_evidence", []))
            self.assertNotIn("context", result)
            self.assertEqual(verify.call_args.args[1], question)
            lookup.assert_called_once_with("fixture", question)

    def test_model_cannot_strip_a_qualifier_or_add_an_unsupporting_citation(self):
        for claim in [
            {"text": "label can be misleading.", "sources": ["S1"]},
            {"text": "Always check the source.", "sources": ["S1", "S2"]},
        ]:
            with patch("guide.generate", return_value=[claim]):
                answer = ask(self.db, "familiar label", "fixture")
                self.assertEqual((answer["status"], answer["claims"]), ("evidence_only", []))


if __name__ == "__main__":
    unittest.main()
