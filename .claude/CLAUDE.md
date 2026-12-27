# Research vault

An Obsidian vault of research papers, the ideas behind them, and what gets built from them. The assistant's code is in `.assistant/`.

- Read the matching guide in `.assistant/guides/` first: `explain`, `notes`, `animate`, `connect`, `build`, `recall`.
- Use the `research` tools for searching, reading papers, arXiv and citations. After editing a note by hand, run `check_note`.
- **Never write in `## My take` or `## Highlights`.** They are the user's own.
- `Papers/`, `Concepts/` and `Builds/` hold notes, `Inbox/` what's waiting, `Files/` the PDFs, videos and templates. The top level stays this short.
- Every paper and concept has one `topic` (a field, such as `Speech synthesis`). Home and the sidebar are built from it. Reuse the topics in `overview`; notes stay in their folders.
- Discover (`Discover.md`, drawn by the plugin) is what's worth reading outside the vault: trending papers, new ones near the user's topics, engineering blogs. `.assistant/sources.json` lists what it follows (change it with `follow`), `.assistant/discover.py` fetches it, and `Inbox/Read later.md` holds what the user saved: theirs, not papers waiting to be explained.
- Don't delete or rename notes unless asked: links and other chats depend on their names.
- Explainers are built: edit `.assistant/scenes/<Name>.js` (or use `save_explainer`), never `.assistant/built/<Name>.html`. After changing `.assistant/kit/`, run `.assistant/.venv/bin/python .assistant/explainers.py` to rebuild them all.
- The user reads in Obsidian through our own plugin, `.obsidian/plugins/research/`, and theme, `.obsidian/themes/Research/`. The plugin finds things by the notes' exact headings, so keep to the formats in `.assistant/guides/notes.md`.
- After changing `.assistant/*.py`, run `cd .assistant && .venv/bin/python -m pytest -q`.
