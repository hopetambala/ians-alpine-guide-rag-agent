# Use Ian’s guide in your own chat

Pick the app you already use. Each one calls the same tutor, searches the same local copy of the book, and can pick up the same saved lesson. The connection uses the Model Context Protocol (MCP).

**Start here:** [Prepare the guide](#prepare-the-guide-once). Then choose [Claude Code](#claude-code), [Claude Desktop](#claude-desktop), [Codex](#codex-cli-and-local-codex-chat), [Cursor](#cursor), or [ChatGPT](#chatgpt-on-the-web). The commands below assume macOS or Linux.

## Prepare the guide once

Open a terminal in the project folder. Use Python 3.10+ with SQLite FTS5. These commands install the MCP adapter into this project's virtual environment.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-mcp.txt
.venv/bin/python alpine.py status
```

Look for the tenth-edition title and `"format": "epub"`. On a new computer, import your own book once. The command accepts a zipped EPUB or an unpacked EPUB folder.

```sh
.venv/bin/python alpine.py ingest "/path/to/your/book.epub"
.venv/bin/python alpine.py ask "What is a bight?"
```

The answer should cite the glossary entry. Your chat app will start the MCP adapter itself. To open clickable readings with the figures, also run `.venv/bin/python alpine.py serve` in a second terminal. The reader opens on the computer that holds the book. [Local study desk](http://127.0.0.1:8741/)

## Claude Code

Run these from the project folder. The local scope makes the connection available to you in this project.

```sh
claude mcp add --transport stdio --scope local alpine-guide -- "$PWD/.venv/bin/python" "$PWD/alpine_mcp.py"
claude mcp get alpine-guide
```

Open Claude Code in this folder and check `/mcp` for **alpine-guide**. Then try the [first conversation](#first-conversation). [Claude Code MCP documentation](https://code.claude.com/docs/en/mcp)

## Claude Desktop

Open **Settings → Developer → Edit Config**. Generate the JSON below on the computer holding the book. Merge the `alpine-guide` entry into the file’s `mcpServers` object, keeping your existing servers. Quit and reopen Claude Desktop.

```sh
.venv/bin/python - <<'PY'
import json
from pathlib import Path
root = Path.cwd()
server = {"command": str(root / ".venv/bin/python"), "args": [str(root / "alpine_mcp.py")]}
print(json.dumps({"mcpServers": {"alpine-guide": server}}, indent=2))
PY
```

Look for **alpine-guide** in the chat’s tools menu. [Local server setup in Claude Desktop](https://modelcontextprotocol.io/docs/develop/connect-local-servers)

## Codex CLI and local Codex chat

Run these from the project folder, then start a new Codex session.

```sh
codex mcp add alpine-guide -- "$PWD/.venv/bin/python" "$PWD/alpine_mcp.py"
codex mcp list
```

For a local Codex client with an MCP configuration editor, you can also add this entry to your Codex `config.toml`. Substitute the absolute project path in both lines. Choose either the command above or the manual entry.

```toml
[mcp_servers.alpine-guide]
command = "/absolute/path/to/ians-alpine-guide/.venv/bin/python"
args = ["/absolute/path/to/ians-alpine-guide/alpine_mcp.py"]
```

Open a new chat and ask it to call `guide_status`. A Codex session running on a different machine needs a connection to the machine holding the book. [Codex MCP documentation](https://developers.openai.com/codex/mcp/)

## Cursor

Open this project in Cursor. Add the same JSON generated in [Claude Desktop](#claude-desktop) to `.cursor/mcp.json` in the project, or use `~/.cursor/mcp.json` for your own global configuration. Keep the absolute paths local to your machine. Open Cursor’s MCP settings, enable **alpine-guide**, and try the [first conversation](#first-conversation) in Agent chat. [Cursor MCP documentation](https://cursor.com/docs/context/mcp)

## ChatGPT on the web

Web chat needs a connection back to the computer holding the book. For a workspace with custom MCP plugins and **Secure MCP Tunnel** access, use this same adapter over the tunnel. Use a workspace and plugin audience appropriate for Ian’s private, single-learner data. The connected chat receives retrieved excerpts and any progress returned by its tool calls.

1. In OpenAI Platform tunnel settings, create or select a tunnel associated with the intended ChatGPT workspace. Obtain the runtime key and install the official `tunnel-client` on the computer holding the book. [Tunnel setup, permissions, and download](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels)
2. Make the runtime key available to that terminal as `CONTROL_PLANE_API_KEY`. From the project folder, replace `YOUR_TUNNEL_ID` and run the commands below. Leave the last command running while using the plugin.
3. In ChatGPT’s plugin settings, choose **Add custom MCP server → Tunnel**, select the same tunnel, and create the plugin. Enable it in a new chat and ask it to call `guide_status`. If tunnel creation or custom plugins are unavailable, your workspace administrator controls access. [ChatGPT connection instructions](https://developers.openai.com/api/docs/guides/custom-mcp-server)

```sh
tunnel-client init --sample sample_mcp_stdio_local --profile alpine-guide \
  --tunnel-id YOUR_TUNNEL_ID \
  --mcp-command "\"$PWD/.venv/bin/python\" \"$PWD/alpine_mcp.py\""
tunnel-client doctor --profile alpine-guide --explain
tunnel-client run --profile alpine-guide
```

## First conversation

> Use the alpine-guide tools. Check which book is loaded, then tell me what I should study next. Link the reading, ask me one question, and wait for my answer. Ask before saving my result or remembering anything I missed.

| Tool you should see | What it does |
|---|---|
| `guide_status` | Identifies the active book and revision. |
| `ask_guide` | Returns a cited answer, relevant passages, a lesson, or a reason to redirect. |
| `get_lessons` | Finds the next lesson or saved concept review and its reading. |
| `check_answer` | Grades the selected answer. Saving a result and remembering a miss are opt-in. |

If the tools don’t appear, check that the configured Python executable and script are absolute paths and restart the client. If the tools work but the book is empty, import the EPUB into this checkout. A custom database can be selected by giving both the adapter and the website the same absolute `ALPINE_DB` path. If only the reading links fail, start the local study desk.

To test the connection independently of an app, run the SDK integration test from the project folder:

```sh
.venv/bin/python -m unittest discover -s tests -p test_mcp.py -v
```

[Back to the project README](README.md)
