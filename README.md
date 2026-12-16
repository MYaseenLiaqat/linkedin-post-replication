# LinkedIn Post Replication Studio

A simple web app that takes a LinkedIn post you like, studies how it is written, and writes a new post in that exact same style using your own files or notes.

## What It Does

- **Copies the Style, Not the Content:** Paste a LinkedIn link or text, and the tool figures out the hook, tone, and structure so your new post reads just as well.
- **Uses Your Own Data:** Upload `.csv` or `.exr` files (plus any quick notes) so the generated post is built around your real numbers and facts.
- **Stays Reliable:** Automatically retries and switches models in the background if an API slows down or hits an error.
- **Clean Side-by-Side Workspace:** View your uploaded data on one side, tweak the voice or hook on the other, and copy the finished post in one click.

## How the Files Work

```text
├── parser.py      # Reads and cleans text from LinkedIn links, CSVs, and .exr files
├── agent.py       # Studies the post style and writes the new draft
├── server.py      # Connects the backend logic to the web page
├── index.html     # The web interface you interact with
└── .env           # Stores your private API key (kept off GitHub)
