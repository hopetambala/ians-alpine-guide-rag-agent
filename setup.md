# Use Ian’s guide in your own chat

Scan the QR on your printed gift card from Hope, unwrap the gift, and tap **Download your book**. The download works without an email address or GitHub account. If you open the gift on a phone, transfer the EPUB to your study computer. Then open your preferred chat app and give your agent the message below. An agent that can open websites can also start from the gift’s own [public instructions](https://hopetambala.github.io/ians-alpine-guide-rag-agent/llms.txt).

```text
Help me set up Ian’s Alpine Guide from https://github.com/hopetambala/ians-alpine-guide-rag-agent. Read https://hopetambala.github.io/ians-alpine-guide-rag-agent/setup.md and follow the instructions for this chat app. Hope bought me Mountaineering: The Freedom of the Hills, 10th edition. I can download the EPUB from my printed gift card. Ask me for its local file path when you need it. Once connected, call guide_status, show me the first lesson and link its reading. Ask before saving anything about me.
```

Hope has already bought **Mountaineering: The Freedom of the Hills, 10th edition** for you. Save the downloaded EPUB in Downloads as `Freedom-of-the-Hills-10th-Edition.epub`, or keep its current filename. Give your local agent the file path. Keep your printed QR and its private link out of the chat. This standard introductory reference is the book the tutor indexes. [Publisher’s edition details](https://www.mountaineers.org/books/books/mountaineering-the-freedom-of-the-hills-10th-edition)

A local agent with terminal access can download the project, prepare it, and help register its Model Context Protocol (MCP) tools. In a hosted chat, the agent can guide you through steps that need to run on your computer. Hosted ChatGPT needs a workspace that allows custom MCP connections, the corresponding tunnel permissions and a running tunnel client before it can use the tutor. [ChatGPT connection](#chatgpt-on-the-web)

[Prepare the guide](#prepare-the-guide-once), then choose [Claude Code](#claude-code), [Claude Desktop](#claude-desktop), [Codex](#codex-cli-and-local-codex-chat), [Cursor](#cursor), or [ChatGPT](#chatgpt-on-the-web). The commands below assume macOS or Linux.

## Prepare the guide once

Open a terminal in the project folder. If this is a new computer, download the project using the [README instructions](README.md). Use Python 3.10 or newer with SQLite FTS5. The commands below install the chat adapter in a virtual environment.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-mcp.txt
.venv/bin/python alpine.py status
```

Look for the tenth-edition title and `"format": "epub"`. If that edition is already loaded, skip the import and try the question below. Otherwise, import the gifted EPUB once. The example uses the suggested Downloads filename. Substitute the actual path if you saved it elsewhere.

```sh
.venv/bin/python alpine.py ingest "$HOME/Downloads/Freedom-of-the-Hills-10th-Edition.epub"
.venv/bin/python alpine.py ask "What is a bight?"
```

The answer should cite the glossary entry. Your chat app starts the MCP adapter itself. Share this connection only with people who should have access to Ian’s local study record. Tool responses, including any requested book excerpts and notes, enter the connected chat. To open clickable readings with the figures, also run `.venv/bin/python alpine.py serve` in a second terminal. The reader opens on the computer that holds the book. [Local study desk](http://127.0.0.1:8741/)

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
command = "/absolute/path/to/ians-alpine-guide-rag-agent/.venv/bin/python"
args = ["/absolute/path/to/ians-alpine-guide-rag-agent/alpine_mcp.py"]
```

Open a new chat and ask it to call `guide_status`. A Codex session running on a different machine needs a connection to the machine holding the book. [Codex MCP documentation](https://developers.openai.com/codex/mcp/)

## Cursor

Open this project in Cursor. Add the same JSON generated in [Claude Desktop](#claude-desktop) to `.cursor/mcp.json` in the project, or use `~/.cursor/mcp.json` for your own global configuration. Keep the absolute paths local to your machine. Open Cursor’s MCP settings, enable **alpine-guide**, and try the [first conversation](#first-conversation) in Agent chat. [Cursor MCP documentation](https://cursor.com/docs/context/mcp)

## ChatGPT on the web

Web chat needs a connection back to the computer holding the book. For a workspace with custom MCP plugins and **Secure MCP Tunnel** access, use this same adapter over the tunnel. Use a workspace and plugin audience appropriate for Ian’s private, single-learner data. The connected chat receives retrieved excerpts and any progress returned by its tool calls.

1. In OpenAI Platform tunnel settings, create or select a tunnel associated with the intended ChatGPT workspace and Platform organization. Obtain the runtime key and install the official `tunnel-client` on the computer holding the book. [Tunnel setup, permissions, and download](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels)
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

Once that works, try “Compare what WTC and IAG say about bringing my own equipment. Link each provider.” To explore official conditions, ask “List the supported areas.” Choose one and ask the guide to show the issuer, time window and any missing sources. To try the notebook, ask “I own a practice cord. Show me what you would save, and wait for me to confirm.”

| Tools you should see | What they do |
| --- | --- |
| `guide_status`, `get_sources` | Identify the active collection and edition, sources for provider facts and official conditions, and review status. |
| `ask_guide`, `get_lessons` | Answer a supported question or link the evidence, and find readings, knowledge checks and reviews. |
| `check_answer` | Grade a selection. Saving completion or remembering a miss requires permission. |
| `get_course_paths` | Show WTC and IAG preparation paths, prerequisites and provider policies. |
| `get_learner`, `update_learner` | Read, add, correct or remove notebook entries when requested. The write tool requires consent and a current notebook version. |
| `suggest_desk_practice` | Pick a desk exercise using the saved goal, confirmed gear and practice notes. |
| `list_areas`, `get_advisories` | List the supported example locations and fetch official products for the chosen one. [Source coverage](docs/live-sources.md) |

## Check the connection

If the tools don’t appear, check that the configured Python executable and script are absolute paths and restart the client. If the tools work but the book is empty, import the EPUB into this checkout. A custom database can be selected by giving both the adapter and the website the same absolute `ALPINE_DB` path. If only the reading links fail, start the local study desk.

To test the adapter independently of an app, run the SDK integration test from the project folder. A successful `guide_status` call inside your chosen app verifies its own configuration.

```sh
.venv/bin/python -m unittest discover -s tests -p test_mcp.py -v
```

[Back to the project README](README.md)
