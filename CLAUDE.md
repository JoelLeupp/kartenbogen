# Project rules

- Code, comments, commits and file names in English.
- UI texts, README, doc/ and release notes in German, Swiss spelling (ss, never the eszett).
- Keep all UI texts in one module under ui/.
- Store lengths in millimetres as float. Convert to pixels or points only at the edges.
- core, storage, imaging, layout and export must not import Qt.
- Never modify or delete an original scan.
- Write JSON to a temporary file, then replace the target atomically.
- Run detection and export in worker threads. The window must stay responsive.
- The app makes no network requests.
- Never commit original scans or cropped cards. The only pictures of real artwork are the
  screen-size mockups in doc/entwuerfe/, approved by the owner. Tests generate their own images.
- Before each commit run: uv run ruff check . && uv run pytest
- Work on one step of doc/PLAN.md at a time. Update its status when its check passes.
- Record new decisions in doc/ENTSCHEIDUNGEN.md, in German.
- Keep commits small, one topic each.

## Phone version (mobile/)

- TypeScript with Preact, wrapped by a small Android app in Java. All texts are in mobile/src/ui/texts.ts.
- Detection, layout, marks and file formats mirror src/kartenbogen. Change both versions together.
- Do not add fields to the JSON files that only one version knows.
- Before each commit in mobile/ run: npm test && npm run build
