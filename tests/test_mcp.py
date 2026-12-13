"""Exercise the same SDK transport used by desktop MCP clients."""
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

from guide import DEMO, database, ingest

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(importlib.util.find_spec("mcp"), "Install requirements-mcp.txt for MCP integration")
class McpTest(unittest.IsolatedAsyncioTestCase):
    async def test_discovery_and_calls_outside_project_directory(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.sqlite3"
            with database(path) as db:
                ingest(db, ((i, str(i), page) for i, page in enumerate(DEMO, 1)), demo=True)
            params = StdioServerParameters(command=sys.executable, args=[str(ROOT / "alpine_mcp.py")],
                                           cwd=tmp, env={"ALPINE_DB": str(path)})
            async with stdio_client(params) as streams, ClientSession(*streams) as session:
                await session.initialize()
                tools = await session.list_tools()
                self.assertEqual({t.name for t in tools.tools},
                                 {"guide_status", "ask_guide", "get_lessons", "check_answer", "get_course_paths",
                                  "get_sources", "get_learner", "suggest_desk_practice", "update_learner",
                                  "list_areas", "get_advisories"})
                areas = await session.call_tool("list_areas", {})
                self.assertTrue(areas.structuredContent["areas"])
                profile = await session.call_tool("get_learner", {})
                payload = {"version":profile.structuredContent["version"], "action":"set_goal",
                           "changes":{"goal":"wtc", "consent":True}}
                self.assertTrue((await session.call_tool("update_learner", payload)).isError)
                saved = await session.call_tool("update_learner", dict(payload, consent=True))
                self.assertEqual(saved.structuredContent["goal"], "wtc")
                course = await session.call_tool("get_course_paths", {"goal":"wtc"})
                self.assertFalse(course.isError)
                self.assertFalse((await session.call_tool("get_sources", {})).isError)
                source = await session.call_tool("guide_status", {})
                self.assertEqual(source.structuredContent["kind"], "demo")
                answer = await session.call_tool("ask_guide", {"question":"How did Ian store his notebook?"})
                self.assertEqual(answer.structuredContent["sources"][0]["pdf_page"], 2)
                path_result = await session.call_tool("get_lessons", {})
                self.assertIsNone(path_result.structuredContent["recommended_lesson"])
                invalid = await session.call_tool("check_answer", {"lesson":"first-steps", "choice":0,
                    "revision":"old", "memory_version":0})
                self.assertTrue(invalid.isError)
