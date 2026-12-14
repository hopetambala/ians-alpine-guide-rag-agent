import os
import sqlite3
import tempfile
import unittest
from pathlib import Path

from course_paths import PATHS, SOURCE_NAMES, WTC, course_overview, edges_for
from curriculum import LESSONS, REVIEW, check, learning_path
from guide import ask, database, status
from learner import GEAR, update_profile


class CoursePathTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "guide.sqlite3"
        manager = database(self.path)
        self.db = manager.__enter__()
        self.addCleanup(manager.__exit__, None, None, None)
        self.rev = "0123456789abcdef"
        with self.db:
            self.db.execute("INSERT INTO corpus VALUES ('Fixture', 10, 'book', ?, 0, 0)", (self.rev,))
            self.db.execute("INSERT INTO publication VALUES ('epub', 'Fixture', '', 0, 0)")
            self.db.executemany("INSERT INTO sections(chapter,heading,locator,blocks) VALUES (?,?,?,?)",
                                [(lesson["chapter"], lesson["section"], lesson["id"], "[]") for lesson in LESSONS])
        self.corpus = status(self.db)

    def test_tracks_are_topological_and_all_facts_have_primary_sources(self):
        overview = course_overview(self.db, self.corpus)
        for course in overview["courses"]:
            seen = set()
            for lesson in course["lessons"]:
                self.assertTrue(set(lesson["prerequisites"]) <= seen)
                self.assertNotIn(lesson["id"], seen)
                self.assertIn(course["id"], lesson["relations"]["applies_to"])
                self.assertEqual(lesson["relations"]["assesses_concept"], [REVIEW[lesson["id"]][0]])
                self.assertTrue(set(lesson["relations"].get("study_material", [])) <= set(GEAR))
                self.assertTrue(lesson["reading"].startswith("/read/" + self.rev + "/"))
                seen.add(lesson["id"])
            self.assertEqual(seen, set(PATHS[course["id"]]))
            for facts in course["facts"].values():
                for item in facts:
                    self.assertEqual(item["source"], SOURCE_NAMES[item["url"]])
                    self.assertIn(item["url"].split("/")[2], {"wildernesstravelcourse.org", "www.internationalalpineguides.com"})
        self.assertEqual(len({lesson["id"] for lesson in LESSONS}), len(LESSONS))
        self.assertGreater(len(edges_for(self.db)["wtc-snow"]), 1)
        self.assertNotIn("cord-vocabulary", PATHS["wtc"])
        self.assertNotIn("iag-snow", PATHS["wtc"])
        self.assertNotIn("wtc-snow", PATHS["iag"])

    def test_saved_goal_changes_recommendation_and_shared_progress_survives(self):
        with self.db:
            self.db.execute("INSERT INTO study_progress VALUES (?, 'first-steps')", (self.rev,))
        for version, (goal, expected) in enumerate([("wtc", "map-contours"), ("iag", "field-experience")]):
            update_profile(self.db, dict(consent=True, action="set_goal", version=version, goal=goal))
            self.assertEqual(course_overview(self.db, self.corpus)["goal"], goal)
            path = learning_path(self.db, self.corpus)
            self.assertEqual(path["recommended_lesson"], expected)
            self.assertTrue(next(lesson for lesson in path["lessons"] if lesson["id"] == "first-steps")["completed"])
            self.assertEqual(ask(self.db, "What's my next lesson?")["lesson"]["id"], expected)
        with database(self.path) as reopened:
            self.assertEqual(learning_path(reopened, self.corpus)["goal"], "iag")
            self.assertEqual(edges_for(self.db), edges_for(reopened))

    def test_new_knowledge_checks_and_explicit_followup_for_missed_answer(self):
        for lesson in LESSONS:
            variants = REVIEW[lesson["id"]][2]
            self.assertEqual(len({lesson["question"], *(q for q, _, _ in variants)}), 3)
            for _, options, correct in variants:
                self.assertIn(correct, range(len(options)))
        payload = dict(lesson="compass-north", revision=self.rev, choice=0, save=True, remember_miss=True, memory_version=0)
        graded = check(self.db, payload)
        self.assertFalse(graded["correct"])
        self.assertEqual(learning_path(self.db, self.corpus, "wtc")["recommended_lesson"], "compass-north")
        self.assertEqual(learning_path(self.db, self.corpus, "general")["recommended_lesson"], "compass-north")
        followup = graded["lesson"]["review"]["question_id"]
        correct = REVIEW["compass-north"][2][0][2]
        self.assertTrue(check(self.db, dict(payload, choice=correct, question_id=followup, memory_version=1))["correct"])
        self.assertEqual(learning_path(self.db, self.corpus, "wtc")["recommended_lesson"], "first-steps")

    def test_wtc_field_and_classroom_prep_have_cited_checks_and_followups(self):
        expectations = {
            "water-treatment": ("WATER TREATMENT", "meal-plan"),
            "emergency-shelter": ("7. Shelter", "camp-plan"),
            "first-aid-prep": ("4. First Aid", "pack-essentials"),
        }
        lessons = {item["id"]: item for item in learning_path(self.db, self.corpus, "wtc")["lessons"]}
        self.assertEqual((len(lessons), len(PATHS["wtc"]), len(PATHS["iag"])), (15, 13, 11))
        for key, (section, prerequisite) in expectations.items():
            lesson = lessons[key]
            self.assertEqual(lesson["section"], section)
            self.assertEqual(lesson["prerequisites"], [prerequisite])
            self.assertEqual(lesson["relations"]["field_followup"], ["instructor"])
            self.assertEqual(lesson["sources"][0]["url"], WTC)
            self.assertEqual(lesson["relations"]["applies_to"], ["wtc"])
            for answer in range(len(lesson["options"])):
                result = check(self.db, dict(revision=self.rev, lesson=key, choice=answer))
                if result["correct"]:
                    self.assertTrue(result["feedback"])
                    break
            else:
                self.fail("No passing option for " + key)

    def test_missing_readings_are_not_suggested_and_goal_validation(self):
        with self.db:
            self.db.execute("DELETE FROM sections")
        self.assertIsNone(learning_path(self.db, self.corpus, "wtc")["recommended_lesson"])
        self.assertTrue(all(not lesson["reading"] for lesson in learning_path(self.db, self.corpus)["lessons"]))
        with self.assertRaises(ValueError):
            course_overview(self.db, self.corpus, "unknown")


class LocalBookDiscussionTest(unittest.TestCase):
    def test_shelter_discussion_opens_its_assigned_section_first(self):
        default = Path(__file__).resolve().parents[1] / "data" / "guide.sqlite3"
        path = Path(os.environ.get("ALPINE_TEST_BOOK_DB", default))
        if not path.is_file():
            self.skipTest("Requires a locally imported tenth-edition EPUB")
        db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='publication'").fetchone():
            self.skipTest("Requires a locally imported tenth-edition EPUB")
        if status(db).get("format") != "epub":
            self.skipTest("Requires a locally imported tenth-edition EPUB")
        lesson = next(item for item in LESSONS if item["id"] == "emergency-shelter")
        first = ask(db, lesson["prompt"])["sources"][0]
        self.assertEqual((first["chapter"], first["section"]), (lesson["chapter"], lesson["section"]))


if __name__ == "__main__":
    unittest.main()
