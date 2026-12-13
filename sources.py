"""Provenance for the guide's four knowledge layers and opt-in request diagnostics."""
import json
import os
import re
import sys
from functools import wraps
from pathlib import Path
from time import perf_counter

from course_paths import IAG, SOURCE_NAMES, WTC, WTC_FAQ, WTC_TEXT

PROVIDER_URLS = {"iag": IAG, "wtc": WTC, "wtc-faq": WTC_FAQ, "wtc-textbooks": WTC_TEXT}
PROVIDER_SCOPES = {
    "iag": ("International Alpine Guides", "Program entry requirements and instruction"),
    "wtc": ("Sierra Club Angeles Chapter WTC", "Course scope and student equipment policy"),
    "wtc-faq": ("Sierra Club Angeles Chapter WTC", "Course expectations, attendance and conditioning guidance"),
    "wtc-textbooks": ("Sierra Club Angeles Chapter WTC", "Required texts and the WTC Student Handbook"),
}

STUDY_ROOT = Path(__file__).resolve().parent
ROUTES = {"emergency", "field_technique", "readiness", "equipment", "live_reference", "course",
          "textbook", "mixed", "lesson", "practice"}
OUTCOMES = {"answered", "evidence_only", "insufficient_evidence", "empty", "lesson"}


def registry(db):
    """Describe source authority and coverage for the currently active collection."""
    # Import here so the guide can use the diagnostics decorator during its startup.
    from guide import status
    db.execute("SAVEPOINT source_registry_snapshot")
    try:
        book = status(db)
    finally:
        db.execute("RELEASE source_registry_snapshot")
    sources = []
    if book["kind"] != "empty":
        is_demo = book["kind"] == "demo"
        sources.append({
            "id": "active-collection", "layer": "knowledge", "title": book["title"],
            "authority": "Project fixture" if is_demo else book.get("publisher") or "User-supplied document",
            "edition": book.get("edition"), "revision": book["revision"], "published": book.get("published"),
            "storage": "private_index", "format": book.get("format", "demo" if is_demo else "pdf"),
            "metadata_basis": ("Imported EPUB package" if book.get("format") == "epub" else
                               "Project fixture" if is_demo else "PDF title and edition unverified"),
            "rights": "Original project sample" if is_demo else "User-supplied copy; redistribution rights unverified",
            "applicability": ("Practice queries on the demo" if is_demo else
                              "Search the imported pages" if book.get("format") == "pdf" else "Study concepts and assigned readings"),
            "citation": "EPUB chapter, section and revision-bound URL" if book.get("format") == "epub"
                        else "One-based page and source label",
        })
    for source_id, (publisher, scope) in PROVIDER_SCOPES.items():
        sources.append({
            "id": source_id, "layer": "knowledge", "authority": publisher, "title": SOURCE_NAMES[PROVIDER_URLS[source_id]],
            "url": PROVIDER_URLS[source_id], "storage": "curated_reference", "applicability": scope,
            "reviewed_on": "2026-12-12", "rights": "Linked provider page",
        })
    sources.extend([
        {"id": "lessons", "layer": "curriculum", "authority": "Project authors", "title": "Study curriculum",
         "url": "/api/lessons", "storage": "project", "applicability": "Desk exercises and knowledge checks",
         "review": "human_review_pending"},
        {"id": "learner", "layer": "personal", "authority": "Learner self-report", "title": "Ian’s study record",
         "storage": "local_opt_in", "applicability": "Personalization and review scheduling",
         "assessment": "Self-reported activity and saved knowledge checks"},
    ])
    for source_id, publisher, url, scope in [
        ("nws", "National Weather Service", "https://www.weather.gov/", "Point forecasts and official alerts"),
        ("avalanche", "Avalanche.org and regional forecast centers", "https://avalanche.org/", "Regional avalanche advisories"),
        ("esac", "Eastern Sierra Avalanche Center", "https://www.esavalanche.org/", "Local avalanche bulletins"),
        ("forest-service", "US Forest Service", "https://www.fs.usda.gov/", "Manual checks for local closures and permits"),
        ("nps", "National Park Service", "https://www.nps.gov/", "Manual checks for park access and closures"),
        ("caltrans", "Caltrans", "https://roads.dot.ca.gov/", "California highway conditions and access references"),
    ]:
        sources.append({"id": source_id, "layer": "dynamic", "authority": publisher, "title": scope, "url": url,
                        "storage": "external", "applicability": scope, "freshness": "See the individual briefing item"})
    report_exists = (STUDY_ROOT / "review/course-preparation.md").is_file()
    return {
        "sources": sources,
        "coverage_gaps": [{"topic": "Equipment suitability", "required_authority": "Exact model manufacturer instructions",
                           "status": "No manufacturer manuals imported by this application"}],
        "review": {"ai_reviewer": ".claude/agents/mountaineer-reviewer.md",
                   "ai_report": "/review" if report_exists else None,
                   "qualified_instructor": "pending", "field_assessment": "requires in-person instruction"},
        "conflicts": [{"sources": ["wtc-textbooks", "wtc-faq"], "topic": "Assigned textbook edition",
                       "preferred_for_topic": "wtc-textbooks",
                       "action": "Confirm assignments with WTC or use the student handbook."}],
    }


def diagnostic(answer, elapsed_ms):
    """A fixed-field trace. Never include questions, excerpts, goals, notes, or raw URLs."""
    revision = answer.get("corpus", {}).get("revision")
    locations = set()
    for source in answer.get("sources", []):
        match = re.fullmatch(r"/read/([a-f0-9]{16})/([1-9][0-9]{0,8})", source.get("url") or "")
        if match and match[1] == revision:
            locations.add("section-" + match[2])
        elif type(source.get("pdf_page")) is int and 0 < source["pdf_page"] <= 10**7:
            locations.add("page-" + str(source["pdf_page"]))
        elif source.get("url") in PROVIDER_URLS.values():
            locations.update(k for k, v in PROVIDER_URLS.items() if v == source["url"])
    attempts = answer.get("retrieval_attempts")
    return {"event": "study_query", "elapsed_ms": round(max(0, elapsed_ms), 2),
            "route": answer.get("route") if answer.get("route") in ROUTES else "unclassified",
            "outcome": answer.get("status") if answer.get("status") in OUTCOMES else "unknown",
            "revision": revision if isinstance(revision, str) and re.fullmatch(r"[a-f0-9]{16}", revision) else None,
            "retrieval_attempts": attempts if type(attempts) is int and 0 <= attempts <= 2 else None,
            "source_locations": sorted(locations), "claim_count": len(answer.get("claims", []))}


def traced_ask(function):
    """Emit a local JSON line on stderr only when the operator enables tracing."""
    @wraps(function)
    def call(*args, **kwargs):
        if os.environ.get("ALPINE_TRACE") != "1":
            return function(*args, **kwargs)
        start = perf_counter()
        result = function(*args, **kwargs)
        print(json.dumps(diagnostic(result, (perf_counter() - start) * 1000)), file=sys.stderr)
        return result
    return call
