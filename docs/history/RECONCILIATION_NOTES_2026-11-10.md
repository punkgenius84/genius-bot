# Waynes World After Dark — Reconciled Build Notes

## Build basis

This package uses the November 10, 2026 Full Recovery Build as its primary source because it contains the most recent `bot.py`, 324-topic `genius_data.json`, academy guide catalog, tutorial builder, curated resources, asset files, and the newest regression suite.

The November 8 University Academy build was used as a reference for project support files. The missing `.env.example` and `SOURCE_REVIEW_REGISTER.md` were restored from that build because the November 10 README refers to `.env.example` as the configuration reference.

## Deliberately retained command simplification

The streamlined five-command interface is intentional and retained:

- `/genius`
- `/academy`
- `/genius-search`
- `/genius-reload`
- `/genius-gaps`

The older standalone `/learn`, `/tutorial`, `/resources`, `/genius-categories`, and `/genius-list` commands are not restored. Their learning and navigation functionality is provided through the Academy interface and its interactive controls where supported.

## Image validation and local assets

`bot.py` accepts exactly one image location per image record:

- an HTTPS `url`, with HTTPS attribution in `source`; or
- a project-relative `attachment` path.

The pizza guide uses the local attachment:

`assets/images/pizza-reference-guide.png`

The image file is included in this package. The validator checks that the resolved attachment stays inside the project folder and that the file exists. This avoids inventing or relying on a fabricated hosted URL.

## Validation performed for this package

- `python -m pytest -q`: 153 passed.
- `python -m py_compile bot.py preflight.py check_resources.py build_academy_guides.py`: passed.
- `preflight.py`: knowledge base (324 topics), curated resources (74 records), and Academy guides (30 categories) passed. Discord token, guild ID, and the `discord.py` / `sentence-transformers` dependencies were unavailable in the build environment, so those setup checks correctly reported warnings.

No live Discord login, command sync, or message posting was performed.

## Setup reminder

Copy `.env.example` to `.env`, enter the bot token and guild ID locally, install `requirements.txt`, and run `preflight.py` before starting the bot. Never share or commit `.env`.
