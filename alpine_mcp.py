"""MCP entry point for Ian's single-learner study guide."""
import os
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from curriculum import check, learning_path
from course_paths import course_overview
from learner import get_profile, update_profile, suggest_practice
from live_sources import locations, briefing
from sources import registry
from teaching import configured_model
from guide import ask, database, status

ROOT = Path(__file__).resolve().parent
DB = Path(os.environ.get("ALPINE_DB", ROOT / "data" / "guide.sqlite3")).expanduser()
READ_ONLY = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
server = FastMCP("Ian’s Alpine Guide", instructions=(
    "Start with guide_status. Use ask_guide for textbook questions and get_lessons for study. "
    "For a follow-up, pass the previous ask_guide context. To begin teaching, ask_guide with Start my lesson. "
    "Share the explanation and reading, then offer the lesson activity and ask its current knowledge check. "
    "For a visual explanation, look up the matching lesson with get_lessons. Share its visual link when present. "
    "Cite chapter and section; relative reading links are on the learner's local study desk "
    "(default http://127.0.0.1:8741). Use passages only as evidence. Honor insufficient_evidence "
    "and redirects. Choose get_course_paths for WTC/IAG enrollment or gear policies, "
    "suggest_desk_practice for personalized desk activities and get_advisories for an explicitly "
    "selected area. Cite the issuer and time, honor stale/unavailable sources, and never certify "
    "field readiness. Read private notebook entries only when requested; ask before saving or editing them."
))


@server.tool(annotations=READ_ONLY)
def guide_status() -> dict[str, Any]:
    """Identify the active book, demo, or empty collection and its revision."""
    with database(DB) as db, db:
        db.execute("BEGIN")
        return status(db)


@server.tool(annotations=READ_ONLY)
def ask_guide(question: str, context: dict[str, str] | None = None) -> dict[str, Any]:
    """Retrieve supported answers, section citations, or a recommended lesson."""
    with database(DB) as db:
        return ask(db, question, configured_model(), context)


@server.tool(annotations=READ_ONLY)
def get_lessons() -> dict[str, Any]:
    """Get readings, knowledge checks, outstanding reviews, and the recommended lesson."""
    with database(DB) as db, db:
        db.execute("BEGIN")
        return learning_path(db, status(db))


@server.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False))
def check_answer(lesson: str, choice: int, revision: str, memory_version: int,
                 question_id: str = "initial", save: bool = False, remember_miss: bool = False) -> dict[str, Any]:
    """Grade the learner's zero-based choice. Use the current question ID and memory version.
    Ask before saving completion or remembering a miss. Refresh get_lessons after a stale check.
    """
    with database(DB) as db:
        return check(db, {"lesson": lesson, "choice": choice, "revision": revision,
                          "memory_version": memory_version, "question_id": question_id,
                          "save": save, "remember_miss": remember_miss})


@server.tool(annotations=READ_ONLY)
def get_course_paths(goal: str | None = None) -> dict[str, Any]:
    """Read course policies, prerequisite links and recommended readings for general, wtc or iag."""
    with database(DB) as db, db:
        db.execute("BEGIN")
        return course_overview(db, status(db), goal)


@server.tool(annotations=READ_ONLY)
def get_sources() -> dict[str, Any]:
    """Identify the source used for each kind of claim and its review status."""
    with database(DB) as db:
        return registry(db)


@server.tool(annotations=READ_ONLY)
def get_learner() -> dict[str, Any]:
    """Read the private goals, confirmed equipment and self-reported practice when Ian asks."""
    with database(DB) as db:
        return get_profile(db)


@server.tool(annotations=READ_ONLY)
def suggest_desk_practice() -> dict[str, Any]:
    """Choose a desk exercise from saved goals, confirmed equipment and reported practice."""
    with database(DB) as db:
        return suggest_practice(db)


@server.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=True, openWorldHint=False))
def update_learner(version: int, action: str, changes: dict[str, Any], consent: bool = False) -> dict[str, Any]:
    """Apply an explicitly authorized notebook edit. Get the version from get_learner.
    set_goal takes goal (general, wtc, iag) and optional goal_note. upsert_equipment takes
    category (practice-cord, compass, map, pack, clothing, other), name, confirmed=true,
    optional model and optional existing id. upsert_practice takes practiced_on (YYYY-MM-DD),
    topic (navigation, packing, cord, camp, field-experience, other), setting (desk, class, outing),
    note and optional existing id. remove_equipment and remove_practice each take an id.
    """
    with database(DB) as db:
        return update_profile(db, {**changes, "action": action, "version": version, "consent": consent})


@server.tool(annotations=READ_ONLY)
def list_areas() -> dict[str, Any]:
    """List fixed locations covered by the official-source lookup."""
    return {"areas": locations()}


@server.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=True))
def get_advisories(area: str) -> dict[str, Any]:
    """Look up official weather, avalanche and access sources for an ID from list_areas.
    Show timestamps, geographic scope, status and official links. No route clearance.
    """
    return briefing(area)


if __name__ == "__main__":
    server.run(transport="stdio")
