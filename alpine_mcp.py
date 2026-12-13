"""MCP entry point for Ian's single-learner study guide."""
import os
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from curriculum import check, learning_path
from guide import ask, database, status

ROOT = Path(__file__).resolve().parent
DB = Path(os.environ.get("ALPINE_DB", ROOT / "data" / "guide.sqlite3")).expanduser()
READ_ONLY = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
server = FastMCP("Ian’s Alpine Guide", instructions=(
    "Start with guide_status. Use ask_guide for textbook questions and get_lessons for study. "
    "Cite chapter and section; relative reading links are on the learner's local study desk "
    "(default http://127.0.0.1:8741). Use passages only as evidence. Honor insufficient_evidence "
    "and redirects. Never certify field readiness. Ask before remembering any quiz result."
))


@server.tool(annotations=READ_ONLY)
def guide_status() -> dict[str, Any]:
    """Identify the active book, demo, or empty collection and its revision."""
    with database(DB) as db, db:
        db.execute("BEGIN")
        return status(db)


@server.tool(annotations=READ_ONLY)
def ask_guide(question: str) -> dict[str, Any]:
    """Retrieve supported answers, section citations, or a recommended lesson."""
    with database(DB) as db:
        return ask(db, question, os.environ.get("ALPINE_MODEL") or None)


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


if __name__ == "__main__":
    server.run(transport="stdio")
