# Using Ian’s Alpine Guide from a personal AI agent

If Ian sent you this project to start studying, help him connect his existing chat app to the tutor. The tutor retrieves evidence from Ian’s own copy of *Mountaineering: The Freedom of the Hills*, 10th edition, a standard introductory mountaineering textbook. A connected agent can ask the tutor a question and link Ian to the exact section in his copy.

1. Read the setup instructions below. Identify the chat app and the computer that will hold the EPUB. If the project is already installed, check its configured database before importing a book.
2. If you can operate that computer, follow the instructions for the selected client. Ask Ian for the local path to his EPUB when needed. Keep the book and database on his computer. If you only have web access, show Ian the steps that require his computer and wait for him to report the result.
3. From the connected chat, call `guide_status` and verify the tenth-edition EPUB is loaded. Then call `ask_guide` with “What is a bight?”, show the reading link, and invite Ian to open his first lesson.
4. Use `get_lessons` for study, `get_course_paths` for the WTC and IAG paths, and `get_advisories` for an explicitly selected supported area. Ask before saving quiz results, gear or practice notes. Hand technical field decisions to a qualified instructor.

[Client setup](https://hopetambala.github.io/ians-alpine-guide-rag-agent/setup.md) · [Project and code](https://github.com/hopetambala/ians-alpine-guide-rag-agent) · [Open Ian’s gift](https://hopetambala.github.io/ians-alpine-guide-rag-agent/)
