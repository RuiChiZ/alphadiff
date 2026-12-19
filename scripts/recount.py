"""Recompute two event counts and their denominators from bounded, tabular public examples."""
import csv
import io

if __package__:
    from .issue import document, group, prose
else:
    from issue import document, group, prose


def records(doc, required, delimiter):
    text = doc.get("text")
    if doc["kind"] != "example" or not text or doc.get("truncated") or doc.get("supplied"):
        raise ValueError("Recount requires a complete, fetched example table")
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter, strict=True,
                            quoting=csv.QUOTE_MINIMAL if delimiter == "," else csv.QUOTE_NONE)
    try:
        fields = reader.fieldnames or []
        if any(fields.count(k) != 1 for k in required):
            raise ValueError("Unknown or ambiguous table column")
        for row in reader:
            if None in row or any(row[k] is None for k in required):
                raise ValueError("Inconsistent table row")
            yield row
    except csv.Error as exc:
        raise ValueError("Malformed sample table") from exc


def recount(snapshot, pid, raw):
    cfg = raw["recount"]
    columns = ("universe", "events", "key", "period", "category", "match")
    if not isinstance(cfg, dict) or set(cfg) != {*columns, "format", "periods"}:
        raise ValueError("Invalid recount fields")
    keys = {k: prose(cfg, k, 125) for k in columns}
    sources = [keys["universe"], keys["events"]]
    base, events = [document(snapshot, pid, s) for s in sources]
    delimiter = {"csv": ",", "tsv": "\t"}.get(prose(cfg, "format", 3))
    if not delimiter:
        raise ValueError("Use a csv or tsv table")
    periods = group(cfg, "periods", 2, 2)
    if not all(isinstance(x, str) and x.strip() for x in periods) or any(
            a.startswith(b) for a, b in (periods, periods[::-1])):
        raise ValueError("Use two distinct, non-overlapping period prefixes")
    universe = {}
    for row in records(base, [keys["key"], keys["period"]], delimiter):
        key = row[keys["key"]]
        if not key.strip() or key in universe:
            raise ValueError("Each denominator record needs a unique nonempty key")
        universe[key] = row[keys["period"]]
    hits = set()
    for row in records(events, [keys["key"], keys["category"]], delimiter):
        if row[keys["category"]] == keys["match"]:
            key = row[keys["key"]]
            if key not in universe:
                raise ValueError("Matched event outside the sampling frame")
            hits.add(key)
    counts = []
    for period in periods:
        ids = {k for k, d in universe.items() if d.startswith(period)}
        if not ids:
            raise ValueError("No denominator for the selected period")
        counts.append({"period": period, "hits": len(ids & hits), "total": len(ids)})
    options = [{k: prose(opt, k, limit) for k, limit in (("label", 32), ("outcome", 175))}
               for opt in group(raw, "options", 2, 2)]
    if any(options[0][key] == options[1][key] for key in ("label", "outcome")):
        raise ValueError("Provide distinct counts and rates choices")
    return {"prompt": prose(raw, "prompt", 120), "note": prose(raw, "note", 230),
            "counts": counts, "sources": sources, "options": options}
