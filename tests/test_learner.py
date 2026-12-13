import tempfile
import unittest
from pathlib import Path

from guide import database, ingest
from learner import StaleProfile, get_goal, get_profile, suggest_practice, update_profile


class LearnerTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "notebook.sqlite3"

    def save(self, version, action, **fields):
        with database(self.path) as db:
            return update_profile(db, {"version": version, "consent": True, "action": action, **fields})

    def test_opt_in_and_first_read_leave_empty_profile(self):
        with database(self.path) as db:
            self.assertEqual(get_goal(db), "general")
            self.assertEqual(get_profile(db)["version"], 0)
            self.assertEqual(suggest_practice(db)["lesson_id"], "first-steps")
            for consent in (None, False, 1, "yes"):
                with self.assertRaises(ValueError):
                    update_profile(db, {"version": 0, "consent": consent, "action": "set_goal", "goal": "iag"})
            self.assertEqual(db.execute("SELECT count(*) FROM sqlite_master WHERE name LIKE 'learner_%'").fetchone()[0], 0)
        with self.assertRaises(ValueError):
            self.save(0, "upsert_equipment", category="practice-cord", name="Cord")
        with database(self.path) as db:
            self.assertEqual(get_profile(db)["equipment"], [])
            self.assertEqual(get_profile(db)["version"], 0)

    def test_inventory_goal_and_practice_drive_suggestions(self):
        state = self.save(0, "upsert_equipment", confirmed=True, category="practice-cord", name="Practice cord")
        self.assertEqual(state["suggestion"]["lesson_id"], "cord-vocabulary")
        self.assertEqual(state["equipment"][0]["model"], "")
        state = self.save(1, "set_goal", goal="wtc", goal_note="Understand the map legend")
        self.assertEqual(state["suggestion"]["lesson_id"], "map-contours")
        state = self.save(2, "upsert_equipment", confirmed=True, category="compass", name="My baseplate compass")
        self.assertEqual(state["suggestion"]["lesson_id"], "compass-north")
        state = self.save(3, "upsert_practice", practiced_on="2026-12-12", topic="navigation",
                          setting="class", note="I brought a question about declination.")
        self.assertEqual(state["suggestion"]["lesson_id"], "pack-essentials")
        self.assertEqual(state["practice"][0]["record_type"], "self_report")
        with database(self.path) as db:
            ingest(db, [(1, "1", "Practice notebook")], demo=True)
            self.assertEqual(get_profile(db), state)
            self.assertEqual(db.execute("SELECT count(*) FROM study_progress").fetchone()[0], 0)

    def test_edit_delete_and_clear_goal(self):
        gear = self.save(0, "upsert_equipment", confirmed=True, category="other", name="My item")["equipment"][0]
        result = self.save(1, "upsert_equipment", id=gear["id"], confirmed=True, category="map",
                           name="Paper map", model="Local area")
        self.assertEqual([r["model"] for r in result["equipment"]], ["Local area"])
        self.assertEqual(self.save(2, "remove_equipment", id=gear["id"])["equipment"], [])
        entry = self.save(3, "upsert_practice", practiced_on="2026-12-01", topic="camp", setting="desk",
                          note="Question about sites")["practice"][0]
        self.assertEqual(self.save(4, "upsert_practice", id=entry["id"], practiced_on="2026-12-02", topic="camp",
                                   setting="outing", note="Edited")["practice"][0]["note"], "Edited")
        self.assertEqual(self.save(5, "remove_practice", id=entry["id"])["practice"], [])
        self.save(6, "set_goal", goal="iag", goal_note="Review off-trail experience")
        result = self.save(7, "set_goal", goal="general", goal_note="")
        self.assertEqual((result["goal"], result["goal_note"]), ("general", ""))

    def test_stale_second_window_and_invalid_updates(self):
        self.save(0, "set_goal", goal="iag")
        with self.assertRaises(StaleProfile):
            self.save(0, "set_goal", goal="wtc")
        for data in (
            dict(action="remove_equipment", id=500), dict(action="set_goal", goal={}),
            dict(action="upsert_equipment", name="x", category="other", confirmed="true"),
            dict(action="upsert_practice", practiced_on="2026-02-30", topic="camp", setting="outing", note="test"),
            dict(action="remove_practice", id=True), dict(action="remove_practice", id=2**80),
        ):
            with self.assertRaises(ValueError):
                self.save(1, **data)
        with database(self.path) as db:
            db.execute("BEGIN")
            self.assertEqual(get_profile(db)["version"], 1)
            self.assertEqual(get_goal(db), "iag")
            self.assertTrue(db.in_transaction)
            db.rollback()
