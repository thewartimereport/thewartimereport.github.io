# Content format

All published text lives here; `tools/build.py` turns it into HTML. Never edit generated HTML by hand.

## timeline/YYYY-MM.json
A JSON list, oldest first:
`{"date":"2026-07-08","title":"Ceasefire collapses","summary":"One to three sentences.","category":"military|diplomacy|shipping|economy|politics|humanitarian","major":true,"sources":[{"publisher":"Reuters","url":"https://..."}]}`

`major` is reserved for events a reader must know (about 3-6 a month).

## articles/<slug>.md and reports/day-<N>.md
Front matter between `---` lines, one `key: value` per line, then Markdown.

Keys: `title`, `description` (max 160 characters), `date` (YYYY-MM-DD), `updated` (optional), `kind`
(`chapter`, `analysis`, `explainer`, `investigation` or `report`), and `day` for reports.
Chapters also need `month: YYYY-MM`.

Supported Markdown: `##`, `###`, paragraphs, `-` lists, `1.` lists, `>` quotes, tables, `**bold**`, `*italic*`,
`[text](url)`. No H1 (the title is used), no raw HTML, no images.

## Sourcing rules
- Every factual paragraph and list item carries at least one inline link to the page that supports it.
- Only link pages that were opened and that support the sentence. Link the specific article, never a homepage.
- Prefer wire services, major outlets, official data and primary documents. Wikipedia is for finding sources; it may
  be cited only when nothing better can be opened.
- Attribute claims by a belligerent ("the IRGC said"). If sources conflict, give both figures.
- If it cannot be sourced, leave it out.
- Day 1 is 2026-02-28. Day N = that date + (N-1).
