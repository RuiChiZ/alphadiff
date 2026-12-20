# Human review in AlphaDiff 0.9

The host agent writes the material and handles natural-language feedback. The CLI enforces the order of operations in a local session. It cannot authenticate a reviewer or control an agent outside the workflow. The agent must wait for the actual human reply.

Use a distinct, persistent PROJECT directory per product and a private WORK directory outside it. The generated HTML defaults to `PROJECT/alphadiff-review-ROUND.html`. Review pages work offline. Marking them does not mutate the session. A reviewer may send ordinary chat feedback or generate a response to copy or download. Reloading the offline page loses unsent edits.

## Begin or resume

```sh
python3 "$SKILL/scripts/hitl.py" status --project "$PROJECT"
python3 "$SKILL/scripts/hitl.py" memory --project "$PROJECT"
```

`context` shows reviews and revision requests from this cycle. `render` reproduces a pending page. Each presentation accepts `--out FILE.html` and `--theme auto` for an optional detected local accent. If a revision is pending, stop until the user replies. After a completed cycle `restart` retains the approved product profile and starts with fresh local evidence. Review changes before requesting new approval.

## 1 · Present the whole product

Prepare a JSON object in WORK. See [a synthetic example](../examples/hitl/product.json) with [the corresponding Markdown](../examples/hitl/overview.md).

```sh
python3 "$SKILL/scripts/hitl.py" product --project "$PROJECT" --input "$WORK/product.json" --lang zh
```

For repository mode provide relative `path` and a matching `quote` per fact. Use only local product files up to 1 MiB. Alternatively add `--overview /path/to/overview.md` and omit each path. Use `--lang en` for English. Quote only what supports the statement. The checker matches whitespace and records the first matching line range. The original passage and path stay out of the session. The author provides a safe, specific label and summary.

All rounds need `headline`, `summary` and `question`. Item IDs are short lowercase slugs, unique within each review. Product adds the following.

- `name`, `audience`, `scope` and optional `corrections` containing human corrections for explicit confirmation. Carry forward applicable corrections. Use stable IDs across cycles.
- `facts` with id, text, label, quote, and path when reading the repo.
- `flows` with id, title, who, trigger, problem, outcome, reuse, unknown and 2–7 steps. Each step has label, detail, kind and refs to fact IDs. Kinds are `available`, `manual`, `conditional`, `placeholder`.
- `paths` with title and nodes linking the flows. Each node has a short label and a flow ID in `flow`. Cover alternative paths and points where the task ends.
- `positions` with id, title, reason, counter, signal and supporting flow IDs in `flows`. Use competing interpretations where warranted. Record counterevidence and a discriminating user behavior.

**Stop for the human.** Do not search yet.

## Respond to a single review

Use the response returned by the reviewer, or encode the actual reply using the current revision from status. This example requests changes.

```json
{"revision":"product-1-REPLACE","action":"revise","marks":{"review":"correct"},"notes":{"review":"Clients only view the cut."},"comment":"Editors approve delivery."}
```

```sh
python3 "$SKILL/scripts/hitl.py" respond --project "$PROJECT" --input "$WORK/response.json"
```

`revise` keeps the current round open. Return an updated page and wait again. `approve` advances one round, without automatically doing any work. A bare approval does not endorse unmarked positioning hypotheses or accept any individual idea. Include only choices actually made. Each row uses its own ID as the key, or the product ID for study cases.

| Round | Choices |
| --- | --- |
| Product tasks | primary, secondary, skip, correct |
| Positioning | primary, secondary, open, correct |
| Directions | focus, skip, correct |
| Studies | focus, skip, deepen, correct |
| Opportunities | accept, save, reject, deepen, correct |

A correction or deeper investigation requires a revision. At the decision stage `deepen` returns to study for a new review. Skip excludes a task, direction or case from the next round. Unmarked items remain in scope. For a change of product facts capture the correction in a revised product page, including `corrections` and updated flow descriptions, before accepting it as memory.

## 2 · Research map

Only after product approval, use the public [query format](strategy.md#queriesjson). Set each query's area to a confirmed flow ID. Search anonymously across at least two eligible flows if possible. Check that terms and optional seeds are public.

```sh
python3 "$SKILL/scripts/hitl.py" search --project "$PROJECT" --input "$WORK/queries.json"
```

Read the returned candidates. Write `map.json` with the common fields and `directions`. Each direction has id, title, flow, why, unknown and projects. Each project has repo, role (peer or adjacent) and reason. Use exact, distinct repository names from search. A commercial supplement may follow a GitHub project using name and a public HTTPS website instead of repo.

```sh
python3 "$SKILL/scripts/hitl.py" map --project "$PROJECT" --input "$WORK/map.json"
```

**Stop for direction review.**

## 3 · Deep study

After map approval select sources only for eligible projects. Use the [collection schema](strategy.md#planjson) with just `products`. Set capability to the approved flow ID. Keep the approved role and repo. A commercial supplement needs the exact approved website and first-party links on that host. Use live sources. The first project must be on GitHub. Missing or truncated sources are reported. Collect again if necessary before presenting.

```sh
python3 "$SKILL/scripts/hitl.py" collect --project "$PROJECT" --input "$WORK/plan.json"
python3 "$SKILL/scripts/hitl.py" read --project "$PROJECT" --source PRODUCT_ID/SOURCE_ID
```

Write the common fields plus `scope` and `cases`. Each case has product (ID), title, workflow, overlap, insight, limit and 2–4 facts. Use the [evidence format](strategy.md#briefjson). Inspect code and documentation yourself. The CLI checks quoted passages, linked line ranges and attribution.

```sh
python3 "$SKILL/scripts/hitl.py" study --project "$PROJECT" --input "$WORK/study.json"
```

**Stop for evidence review.**

## 4 · Decisions

After study approval write the common fields, topic and `opportunities`. Each idea has id, title, capability (flow ID), from (reviewed case IDs), existing, change, why, against, test and stop. An empty list requires `no_go` with the reason to hold.

```sh
python3 "$SKILL/scripts/hitl.py" options --project "$PROJECT" --input "$WORK/options.json"
```

**Stop for the person's choices.** Use respond to save the decision. Never interpret it as permission to implement changes.

## Storage and limits

The current session lives in `.alphadiff/hitl/session.json`. It includes the local product summary, reviewed decisions, changes and later public snapshots. Completed cycles also have an archive in `runs/` and repeat-check hashes in `index/`. Keep them private. Only the latest approved product context and explicitly selected positioning carry forward into a fresh cycle. Raw comments, old case studies and earlier recommendations are excluded. The repeat filter sees prior exports only at study and decision time, via optional repeated `--prior FILE` arguments. It can miss paraphrases. It never returns old prose.

Each page is bound to one session revision. A stale response, altered state or out-of-order operation fails. These checks prevent accidental transitions. They cannot prove reviewer identity. Previous commands remain available for explicit use of earlier versions. The host controls its own memory.
