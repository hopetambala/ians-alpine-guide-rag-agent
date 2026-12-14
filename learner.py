"""Local, explicitly saved goals, gear and self-reported study records for Ian."""
from contextlib import nullcontext
from datetime import date

GOALS = ("general", "wtc", "iag")
GEAR = ("practice-cord", "compass", "map", "pack", "clothing", "other")
TOPICS = ("navigation", "packing", "cord", "camp", "field-experience", "other")
SETTINGS = ("desk", "class", "outing")


class StaleProfile(ValueError):
    """The learner edited this profile after the caller loaded it."""


def _schema(db):
    db.execute("""CREATE TABLE IF NOT EXISTS learner_settings (
        id INTEGER PRIMARY KEY CHECK(id=1), version INTEGER NOT NULL,
        goal TEXT NOT NULL, goal_note TEXT NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS learner_equipment (
        id INTEGER PRIMARY KEY AUTOINCREMENT, category TEXT NOT NULL,
        name TEXT NOT NULL, model TEXT NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS learner_practice (
        id INTEGER PRIMARY KEY AUTOINCREMENT, practiced_on TEXT NOT NULL,
        topic TEXT NOT NULL, setting TEXT NOT NULL, note TEXT NOT NULL)""")
    db.execute("INSERT OR IGNORE INTO learner_settings VALUES (1, 0, 'general', '')")


def _exists(db):
    return db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='learner_settings'").fetchone() is not None


def get_goal(db):
    """Goal used for the course pathway. An existing installation starts with general study."""
    if _exists(db):
        row = db.execute("SELECT goal FROM learner_settings WHERE id=1").fetchone()
        if row:
            return row[0]
    return "general"


def _suggestion(goal, equipment, practice):
    categories = {item["category"] for item in equipment}
    latest = practice[0]["topic"] if practice else None
    if goal == "wtc":
        if latest == "navigation":
            return dict(lesson_id="pack-essentials", topic="packing", basis="You’re preparing for WTC and just practiced navigation.",
                        prompt="Sort a sample day-pack list by purpose. Pick one choice to discuss with your WTC group.")
        if "compass" in categories:
            return dict(lesson_id="compass-north", topic="navigation", basis="You’re preparing for WTC and have a compass.",
                        prompt="Find the direction-of-travel marking on your compass using its manual. Write one question about it for class.")
        return dict(lesson_id="map-contours", topic="navigation", basis="Your Wilderness Travel Course goal",
                    prompt="On a paper or digital map, find the contour interval in the legend. Compare two slopes on paper.")
    if "practice-cord" in categories and latest != "cord":
        return dict(lesson_id="cord-vocabulary", topic="cord", basis="You listed a practice cord in your notebook.",
                    prompt="With the cord loose on a table, identify the working end, standing end, and a bight. Sketch and label them.")
    if goal == "iag":
        return dict(lesson_id="field-experience", topic="field-experience", basis="Your International Alpine Guides goal",
                    prompt="Describe one past outing on uneven terrain. List one question about your experience to ask the guide before class.")
    if "map" in categories or "compass" in categories:
        return dict(lesson_id="map-contours", topic="navigation", basis="Your navigation equipment",
                    prompt="Find the contour interval on a map. Pick two places and describe how their contour spacing differs.")
    if latest == "cord":
        return dict(lesson_id="instructor-prep", topic="other", basis="Your latest cord vocabulary entry",
                    prompt="Think back to your cord exercise. What would you like an instructor to watch you do?")
    return dict(lesson_id="first-steps", topic="other", basis="General study",
                prompt="Choose a skill to read about and a question to take to supervised practice.")


def get_profile(db):
    """Read one consistent snapshot. A fresh profile requires no writes."""
    existing_transaction = db.in_transaction
    with (nullcontext() if existing_transaction else db):
        if not existing_transaction:
            db.execute("BEGIN")
        state = {"version": 0, "goal": "general", "goal_note": "", "equipment": [], "practice": []}
        if _exists(db):
            row = db.execute("SELECT version,goal,goal_note FROM learner_settings WHERE id=1").fetchone()
            if row:
                state.update(zip(("version", "goal", "goal_note"), row))
                state["equipment"] = [
                    dict(id=item[0], category=item[1], name=item[2], model=item[3], confirmed=True)
                    for item in db.execute("SELECT id,category,name,model FROM learner_equipment ORDER BY id")
                ]
                state["practice"] = [
                    dict(id=item[0], practiced_on=item[1], topic=item[2], setting=item[3], note=item[4],
                         record_type="self_report")
                    for item in db.execute("""SELECT id,practiced_on,topic,setting,note FROM learner_practice
                                               ORDER BY practiced_on DESC,id DESC""")
                ]
        state["suggestion"] = _suggestion(state["goal"], state["equipment"], state["practice"])
        return state


def suggest_practice(db):
    return get_profile(db)["suggestion"]


def _text(payload, name, limit, optional=False):
    value = payload.get(name, "" if optional else None)
    if not isinstance(value, str) or len(value.strip()) > limit or (not optional and not value.strip()):
        raise ValueError(f"Provide a valid {name.replace('_', ' ')} of up to {limit} characters.")
    return value.strip()


def _choice(payload, name, options):
    value = payload.get(name)
    if value not in options:
        raise ValueError(f"Select a supported {name}.")
    return value


def _edit_item(db, table, fields, values, identifier):
    if identifier is None:
        placeholders = ",".join("?" for _ in fields)
        db.execute(f"INSERT INTO {table} ({','.join(fields)}) VALUES ({placeholders})", values)
    else:
        assignments = ",".join(f"{field}=?" for field in fields)
        changed = db.execute(f"UPDATE {table} SET {assignments} WHERE id=?", (*values, identifier)).rowcount
        if changed != 1:
            raise ValueError("This entry is unavailable. Refresh the notebook.")


def update_profile(db, payload):
    """Save one explicit edit atomically, with optimistic locking across the notebook."""
    if not isinstance(payload, dict) or payload.get("consent") is not True:
        raise ValueError("Explicit consent is required to change the local notebook.")
    version = payload.get("version")
    if type(version) is not int or version < 0:
        raise ValueError("Include the notebook version.")
    identifier = payload.get("id")
    if identifier is not None and (type(identifier) is not int or identifier < 1 or identifier > 2**63-1):
        raise ValueError("Invalid entry ID.")
    action = payload.get("action")
    with db:
        db.execute("BEGIN IMMEDIATE")
        _schema(db)
        if db.execute("SELECT version FROM learner_settings WHERE id=1").fetchone()[0] != version:
            raise StaleProfile("Another window changed your notebook. Reload before saving again.")
        if action == "set_goal":
            goal = _choice(payload, "goal", GOALS)
            note = _text(payload, "goal_note", 600, optional=True)
            db.execute("UPDATE learner_settings SET goal=?,goal_note=? WHERE id=1", (goal, note))
        elif action == "upsert_equipment":
            if payload.get("confirmed") is not True:
                raise ValueError("Confirm that the equipment is in your possession.")
            values = (_choice(payload, "category", GEAR), _text(payload, "name", 100),
                      _text(payload, "model", 120, optional=True))
            _edit_item(db, "learner_equipment", ("category", "name", "model"), values, identifier)
        elif action == "upsert_practice":
            practiced_on = _text(payload, "practiced_on", 10)
            try:
                day = date.fromisoformat(practiced_on)
            except ValueError as exc:
                raise ValueError("Enter a valid practice date.") from exc
            if day.isoformat() != practiced_on:
                raise ValueError("Use a date in YYYY-MM-DD format.")
            values = (practiced_on, _choice(payload, "topic", TOPICS),
                      _choice(payload, "setting", SETTINGS), _text(payload, "note", 1200))
            _edit_item(db, "learner_practice", ("practiced_on", "topic", "setting", "note"), values, identifier)
        elif action in ("remove_equipment", "remove_practice"):
            table = "learner_equipment" if action == "remove_equipment" else "learner_practice"
            if identifier is None or db.execute(f"DELETE FROM {table} WHERE id=?", (identifier,)).rowcount != 1:
                raise ValueError("This entry is unavailable. Refresh the notebook.")
        else:
            raise ValueError("Unknown notebook action.")
        db.execute("UPDATE learner_settings SET version=version+1 WHERE id=1")
        return get_profile(db)
