# Research a product with v0.8

The host agent reads context, selects sources, checks meaning and writes the brief. The scripts verify selected excerpts, search public GitHub, fetch documents, validate attribution, check repeats and build the report. They use Python 3.10+ and the standard library.

## Run

Set SKILL to this checkout, PROJECT to the target and WORK to a fresh private directory **outside** PROJECT. Write the JSON files described below as you reach each step.

```sh
python3 "$SKILL/scripts/strategy.py" inspect --project "$PROJECT"
python3 "$SKILL/scripts/strategy.py" start --work "$WORK/research" --profile "$WORK/profile.json" --project "$PROJECT"
python3 "$SKILL/scripts/strategy.py" search --work "$WORK/research" --queries "$WORK/queries.json"
python3 "$SKILL/scripts/strategy.py" collect --work "$WORK/research" --plan "$WORK/plan.json"
python3 "$SKILL/scripts/strategy.py" read --work "$WORK/research" --source first/logic
python3 "$SKILL/scripts/build_report.py" --project "$PROJECT" --strategy "$WORK/research" --brief "$WORK/brief.json" --lang zh
```

Use `--lang en` for English. The publisher creates `alphadiff-report.html` and the local archive `.alphadiff/strategy/`. Supply additional HTML or JSON exports via repeated `--prior FILE` only at publication. To replay offline use `build_report.py --project "$PROJECT" --mode strategy` with an optional `--run RUN_ID`. Default theme is Optiver blue and white. Add `--theme auto` for a local brand scan and a color toggle when detected.

## profile.json

Map all important workflows, then choose some to investigate. Include who uses the product, where they start, the outcome, and what you could not establish. The sample below illustrates the format for a hypothetical media workspace.

```json
{
  "name": "Studio",
  "audience": "Editors and clients",
  "purpose": "Editors collect comments on a cut and decide which version to deliver.",
  "basis": "Navigation and two active workflows",
  "unknowns": "Guest access was not verified.",
  "areas": [
    {"name":"Review","task":"Comment on a particular frame","path":"ui/player.tsx","quote":"Add comment at playhead"},
    {"name":"Delivery","task":"Share a selected cut","path":"ui/share.tsx","quote":"Share this version"}
  ]
}
```

For repository evidence use relative paths inside PROJECT and exact quotes from current, user-facing files up to 1 MiB. The script checks normalized whitespace. It discards paths and quotes from the saved profile. Keep the input file private. The output includes all other profile text.

For a Markdown overview replace the **start** command's `--project "$PROJECT"` with `--overview /path/to/product.md`. Omit `path` in each area and quote the Markdown. For limited hypotheses use `--partial` and omit both path and quote. In both cases publish into a private output directory as PROJECT. These modes display their limitations in the report.

## queries.json

```json
{"queries":[{"area":"Review","query":"video frame annotation"},{"area":"Delivery","query":"video version client approval"}]}
```

Use up to ten distinct public searches across at least two mapped areas when possible. Optional `include` is a list of up to ten additional public GitHub owner/repo names. Review these terms yourself for privacy. Only queries and public repository identifiers go to GitHub. The helper rejects some obvious private terms but cannot recognize all sensitive information. Each search requests up to 25 results. Inspect `search.json` and check candidates yourself. The shortlist excludes forks, archived, disabled, private and unrecognized licenses. This is a conservative filter, not a legal assessment.

## plan.json

Create a `products` array of 2–12 objects. Use distinct IDs (lowercase letters, digits and hyphens). Replace the illustrative repository, paths and line references below with real results. Each GitHub project needs both an implementation and a separate product document.

```json
{
  "id":"first", "name":"Example", "repo":"owner/repo", "field":"Video review",
  "role":"peer", "capability":"Review", "why":"Both help a second person locate the exact frame.",
  "sources":[
    {"id":"guide","title":"User guide","kind":"readme","path":"README.md"},
    {"id":"logic","title":"Store the marker","kind":"implementation","path":"src/player.ts","lines":"L22-L35"}
  ]
}
```

Use `peer` for the same user task, `adjacent` for a close task and `cross` for an optional distant comparison. A majority must be distinct GitHub peers or adjacent projects, spanning at least two mapped capabilities when available. Lead with an open-source peer. These checks apply to both the shortlist and published cases. A commercial supplement replaces repo with `"commercial":true` and uses public HTTPS source URLs in place of paths. See [source kinds](field-notes.md). Commercial cases require first-party evidence. The collector fetches public material anonymously. Never pass private URLs.

Inspect the exact revision and the selected code. Check the source status printed by collect. Failed or truncated reads limit what can be cited. Use `read` with each product/source ID. If key evidence is unavailable start again in a fresh directory. Respect GitHub's anonymous rate limits.

## brief.json

Use the printed `run_id` and provide all of the following.

- `topic` (100 characters), `headline` (78), `lead` (230) and `scope` (380). Explain the discovery immediately. State what was inspected and the limits of any comparison.
- `cases` (2–5) each with `product` ID, `title`, `facts` (2–4), `insight` and `limit`. A fact has `text` and an `evidence` list of 1–3 objects like `{"source":"first/logic","quote":"exact passage here"}`. Quotes must match the snapshot and any specified line range. Use 10–340 characters. Cite both code and documentation for each GitHub case.
- `opportunities` (1–3) each with `title`, `capability` (an area name), `from` (featured IDs including a GitHub peer and a case covering the area), `change`, `test` and `stop`. Describe the specific change, observable result and reason to drop it.
- Optional `demo` with `kind` set to `illustration`, `prompt`, `context` and 2–3 `options`. Each option has `label`, `title`, `body` and `outcome`. For a real public example use `kind` set to `record` with `evidence` on the demo and every option. Include a separate `records` list in the collection plan with id, name and public URL sources. An optional `band` object has mid, margin and unit, and requires a numeric value per option.

Quotes establish textual correspondence. Check meaning, product attribution, dates and arithmetic by hand. Local fingerprints detect edits and some repeated material. They cannot detect every paraphrase or remove memory from the host agent.
