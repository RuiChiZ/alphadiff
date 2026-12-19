"""Static, script-free decision brief. Source text is always escaped."""
from collections import Counter
from html import escape
from pathlib import Path
from string import Template

if __package__:
    from .review import safe_url
    from .report_theme import readable
else:
    from review import safe_url
    from report_theme import readable

TEMPLATE = Path(__file__).resolve().parent.parent / "templates/review.html"


def link(url, label):
    try:
        safe_url(url)
    except ValueError:
        return escape(label)
    return f'<a href="{escape(url)}" rel="noreferrer">{escape(label)} ↗</a>'


def render(data, report, lang, brand=None, theme="optiver"):
    def tr(zh, en):
        return zh if lang == "zh" else en

    words = {
        "keep": tr("保留", "Keep"), "revise": tr("修订", "Revise"),
        "drop": tr("撤回", "Drop"), "investigate": tr("待核实", "Investigate"),
        "high": tr("高", "High"), "medium": tr("中", "Medium"), "low": tr("低", "Low"),
        "baseline": tr("基线", "Baseline"), "new": tr("首次观察", "First seen"),
        "changed": tr("有变化", "Changed"), "unchanged": tr("已去重", "Unchanged"),
        "failed": tr("采集失败", "Failed"), "skipped": tr("未启用", "Skipped"),
        "ok": tr("成功", "OK"),
    }

    def side(label, items, gap=""):
        output = f'<section><h3>{label}</h3>{escape(gap)}'
        for ref in items:
            source = ref["id"] + (" · @" + ref["author"] if ref["author"] else "")
            output += (f'<p>{escape(ref["reason"])}</p><q>{escape(ref["quote"])}</q>'
                       f'<small>{link(ref["url"], source)}</small>')
        return output + "</section>"

    def card(d):
        local = "".join(f'<p><code>{escape(x["path"])}:{x["line"]}</code> {escape(x["finding"])}</p>'
                        for x in d["local"])
        checks = "".join(f'<li>{escape(x)}</li>' for x in d["acceptance"])
        return f"""
        <article>
          <div class="row"><span class="tag {d['verdict']}">{words[d['verdict']]}</span>
          <span class="meta">{escape(d['id'])} · {tr('置信度','Confidence')} {words[d['confidence']]}</span></div>
          <h2>{escape(d['title'])}</h2>
          <p class="muted">{tr('原判断','Prior belief')} · {escape(d['prior'])}</p>
          <p>{escape(d['rationale'])}</p>
          <div class="evidence">
            {side(tr('支持本次判断','For this decision'), d['support'])}
            {side(tr('反方证据','Counterevidence'), d['counter'], d.get('search_gap',''))}
          </div>
          <h3>{tr('本地依据','Local evidence')}</h3>{local}
          <section class="todo"><h3>{tr('下一步','Next step')}</h3><p>{escape(d['action'])}</p>
          <h3>{tr('验收条件','Acceptance checks')}</h3><ol>{checks}</ol></section>
          <div class="muted">{tr('仍待验证','Open question')} · {escape(d['unknown'])}</div>
        </article>"""

    def describe(ev):
        details = []
        for field, (a, b) in ev["changes"].items():
            if field in ("body", "content", "discussion"):
                details.append(field)
            else:
                details.append(f"{field} {a} → {b}")
        title = ev["title"] + (" · " + ", ".join(details) if details else "")
        return f'<li>{words[ev["type"]]} · {link(ev["url"], title)}</li>'

    s = data["summary"]
    cards = report["decisions"]
    if cards:
        counts = Counter(d["verdict"] for d in cards)
        headline = " · ".join(tr(f"{words[v]} {n} 项", f"{words[v]} {n}") for v, n in counts.items())
    elif s["failed"]:
        headline = tr("数据不完整，先核实失败来源", "Incomplete coverage. Check failed sources.")
    elif data.get("recheck"):
        headline = tr("旧判断引用的证据变了，建议复核", "Previously cited evidence changed")
    elif s["baseline"] or s["new"] or s["changed"]:
        headline = tr("证据已采集，尚无本轮判断", "Evidence collected. No decisions submitted.")
    else:
        headline = tr("已检查的范围内没有新变化", "No changes in the observed sample")
    stats = "".join(f'<span><b>{s[k]}</b>{words[k]}</span>'
                    for k in ("baseline", "new", "changed", "unchanged", "failed"))
    logs = []
    notice = []
    for flag in data.get("recheck", []):
        if any(d["id"] == flag["decision"] for d in cards):
            continue
        status = (tr("仍能找到原文", "Quote still present") if flag["quote_present"]
                  else tr("当前摘录中未找到原文", "Quote absent from this sample"))
        notice.append(f'<p class="warn">{tr("待复核","Recheck")} · {escape(flag["title"])}'
                      f' · {link(flag["url"], flag["source"])} · {status}</p>')
    if s["skipped"]:
        notice.append("<small>" + tr(f"本轮未查询 Hacker News（{s['skipped']} 个目标）",
                                     f"Hacker News skipped for {s['skipped']} target(s)") + "</small>")
    for target in data["targets"]:
        for key in (target["key"], target["hn_key"]):
            src = data["sources"][key]
            label = f'{escape(key)} · {words[src["status"]]}'
            if src["status"] == "failed":
                last = src.get("last_success", "—")
                notice.append(f'<p class="warn">{label} · {escape(src["error"])} · '
                              f'{tr("上次成功","Last success")} {escape(last)}</p>')
            elif src["status"] == "ok":
                if key == target["key"]:
                    for limit in target["limits"]:
                        notice.append(f'<p class="warn">{escape(key)} · {escape(limit)}</p>')
                items = "".join(describe(ev) for ev in src["events"])
                logs.append(f'<details class="log"><summary>{label} · {src["observed"]} '
                            f'{tr("条记录","observations")} · {src["unchanged"]} '
                            f'{words["unchanged"]}</summary><ol>{items}</ol></details>')
    note = tr("按样本复核。脚本校验引文与代码位置，判断由人或 Agent 提交。",
              "Sampled data. Quotes and locations checked by script. Judgments by a human or agent.")
    follow = theme == "auto" and brand is not None
    toggle = palette = ""
    if brand:
        checked = " checked" if follow else ""
        toggle = (f'<label class="theme" title="{escape(brand.source)} · {brand.color}">'
                  f'<input id="repo-theme" type="checkbox"{checked}>'
                  f'{tr("跟随仓库", "Match project")}</label>')
        palette = f"--brand:{brand.color};--bright:{readable(brand.color, '#26334b')};"
    return Template(TEMPLATE.read_text(encoding="utf-8")).substitute(
        initial="repo" if follow else "optiver", palette=palette, toggle=toggle,
        lang=lang, project=escape(data["project"]), date=escape(data["fetched_at"][:16].replace("T", " ")),
        headline=headline, stats=stats, notice="".join(notice), cards="".join(map(card, cards)),
        logs="".join(logs), note=note, run=escape(data["run_id"]))
