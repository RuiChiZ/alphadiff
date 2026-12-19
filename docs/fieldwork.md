# Fieldwork files

Use UTF-8 JSON. Start with [SKILL.md](../SKILL.md). The researcher chooses the subject, assesses sources and writes the issue. The helpers gather, validate, compare and render. Everything after collection runs offline.

## Plan

Supply `products` and optional `terms` (up to 20 strings, ranked locally against links). No target fields. Product and source IDs use lowercase ASCII letters, digits and hyphens.

- For each product include `id`, `name`, `field` (industry), `commercial` (boolean), optional official `website` and a list of `sources`. Maximum 16 products and 36 documents.
- Each source has `id`, descriptive `title`, public canonical HTTPS `url` without credentials or query strings, and `kind`. Reserve `help`, `product`, `reference` and `release` for first-party sources. Other kinds are `example`, `feedback`, `readme` and `screenshot` (a public PNG you have inspected and can include).
- Omit `excerpt` for live collection. A verbatim excerpt you independently verified on the exact public page is acceptable when fetching is impractical. It will be labeled and the request skipped. Never supply private or invented excerpts.

Review URLs before collecting. Inspect the printed run ID and any suggested pages. They are leads only. Exit 1 means incomplete collection. Inspect `sources.json` for errors or truncation. Add better sources in a fresh collection if needed. Read relevant text with `fieldwork.py read`. Do not cite failed documents.

## Outside draft

Include only the following fields. Text lengths are in characters.

| Field | Content |
|---|---|
| run_id | Exact collection ID |
| topic | Stable short description of the underlying question, without date or edition number |
| headline, lead | One question (90), then the discovery and why it matters (250) |
| scope | Provenance, unverified claims, limitations and sample boundaries (360) |
| cover | Interactive example described below |
| cases | 2–5 illustrated stories from distinct products in at least two fields |
| patterns | 1–3 comparisons with title, text and products (at least two different featured product IDs) |

Each case has `product` (ID), `title` (a question), `intro` (who uses it and how), `facts`, `exhibit` and `insight` (your interpretation). Each of 2–4 facts has `text` and 1–3 `evidence` items. Use `source` in the form `product-id/source-id` and an exact contiguous `quote` (10–340 characters, whitespace normalized). Cite first-party documentation for every featured commercial product. Check that the passages justify the entire statement. Matching text alone cannot establish this.

An exhibit has `title`, `caption` and either `image` (screenshot source ID) or 2–4 `rows` with `label` and `value`. Identify illustrations, calculations and publisher images. Tell readers what to notice. Explain one disagreement or limitation across the examples. Reserve market trend claims for independent dated evidence.

### Interactive choices

For a fictional cover or the later application demo use a `prompt` and 2–3 `options`. Each option has `label` (36), `title` (84), `body` (210) and `outcome` (180). Give the reader an observable choice and show its consequences.

An optional calculated cover uses `prompt`, `note` (method and limits), two `options` with just label and outcome (count first, rate second), and a `recount` object. Supply two complete, fetched `example` tables from the first featured product. `universe` and `events` are source IDs including the product prefix. `format` is csv or tsv. `key` names a shared column unique in the universe. `period` is the universe date column. `periods` holds two non-overlapping date prefixes. `category` is an event column and `match` its exact value. The chart counts distinct matched keys against all keys per period. Verify that these denominators are meaningful and cross-check the prose.

## Connection

After sealing, supply exactly `fingerprint` (printed by seal), `profile` and `application`.

- Profile fields are `name`, `audience`, `job`, `capability` and `basis`. Keep each under 200 characters and the name under 65. Only the name and basis are displayed. Use basis to tell readers how you know these facts, what is assumed and what needs verification. Avoid internal paths or sensitive information.
- Application fields are `from` (at least two different featured product IDs), `title` (110), `fit` (300, decision tied to the existing capability), `demo` (fictional choices above), `trial` (260, cheap test and failure condition), and `limit` (250, where the analogy fails).

### Optional worked case

After sealing, test the proposed interpretation on separate public records where possible. Use only public, generic material unrelated to internal data. Collect with a new public plan in a separate directory.

```sh
python3 "$SKILL/scripts/fieldwork.py" collect --plan "$WORK/test-plan.json" --work "$WORK/test"
```

Add a fourth top-level field `sample` to the connection and pass `--sample-sources "$WORK/test/sources.json"` when publishing. The sample has its own later `run_id`, `title` (110), `intro` (270), `finding` (250), `limit` (300), and `demo`. Each demo option must also have 1–3 `evidence` entries with source and exact quote from that later collection. Represent real records faithfully. Explain any counterexample or ambiguity. The separate fictional application still illustrates how the proposed product would work.

## Repeat checks and replay

The publisher checks the existing default HTML, local v0.5 stories, v0.6 issues, v0.7 fingerprint indexes and optional `--prior FILE` exports. It compares normalized topic IDs, near-identical headings and reused quotes. It returns a count or rejection without showing historical prose. Exact topic matches, substantial heading overlap (exact for 5–9 characters, four-character sets with Jaccard ≥ 0.72 for titles of length ≥ 10), or reuse of half the distinct passages trigger a veto. This heuristic can miss conceptual repeats and flag similar wording.

Keep `.alphadiff/fieldwork/` private. Its runs contain the sealed research and the connection for offline replay. Its index holds only hashes. The fingerprint detects accidental edits, without authenticating the author. To replay use `python3 scripts/build_report.py --project "$PROJECT" --mode fieldwork` with optional `--run RUN_ID`. Language is fixed at seal time. Use a fresh collection for a new issue.
