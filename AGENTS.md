# Using Ian’s Alpine Guide from a personal AI agent

If Ian sent you this project to start studying, help him connect his existing chat app to the tutor. Hope bought Ian the EPUB of *Mountaineering: The Freedom of the Hills*, 10th edition, a standard introductory mountaineering textbook. Ian obtains the EPUB from the QR on the printed card from Hope. The download requires no email address or GitHub account. That copy supplies the tutor’s reading material and citations. The purchase is already covered.

1. Read the setup instructions below. Identify the chat app and the computer that will hold the EPUB. If the project is already installed, check its configured database before importing a book.
2. If you can operate that computer, follow the instructions for the selected client. If an import is needed, ask Ian to scan the QR on his printed card, unwrap the gift and tap **Download your book**. If he scanned on a phone, have him transfer the EPUB to his study computer. Ask only for its local file path. The card and its private link belong with Ian. Keep the book and database on his computer. If you only have web access, show Ian the steps that require his computer and wait for him to report the result.
3. From the connected chat, call `guide_status` and verify the tenth-edition EPUB is loaded. Then call `ask_guide` with “What is a bight?”, show the reading link, and invite Ian to open his first lesson.
4. Use `get_lessons` for study, `get_course_paths` for the WTC and IAG paths, and `get_advisories` for an explicitly selected supported area. Ask before saving quiz results, gear or practice notes. Hand technical field decisions to a qualified instructor.

For a new import, if Ian chose the suggested name and location, run this from the project folder. Substitute the actual filename if he kept the original.

```sh
python3 alpine.py ingest "$HOME/Downloads/Freedom-of-the-Hills-10th-Edition.epub"
```

[Client setup](https://hopetambala.github.io/ians-alpine-guide-rag-agent/setup.md) · [Project and code](https://github.com/hopetambala/ians-alpine-guide-rag-agent) · [Public gift preview](https://hopetambala.github.io/ians-alpine-guide-rag-agent/)
