"""A self-contained product discovery issue with small, script-free experience previews."""
from __future__ import annotations

from html import escape as esc
from pathlib import Path
from string import Template

if __package__:
    from .report_theme import readable
    from .review import safe_url
else:
    from report_theme import readable
    from review import safe_url

TEMPLATE = Path(__file__).resolve().parent.parent / "templates/inspiration.html"


def render(snapshot, story, lang, brand=None, theme="optiver"):
    def tr(zh, en):
        return zh if lang == "zh" else en

    def source(c):
        url = esc(safe_url(c["url"]))
        origin = tr("提供的网页摘录", "Supplied excerpt") if c["supplied"] else "README"
        return f"""<div class="source">
          <a href="{url}" target="_blank" rel="noreferrer">{esc(c["product"])} ↗</a>
          <p>{esc(c["observation"])}</p>
          <details><summary>{tr("核对原文","View excerpt")} · {origin}</summary>
          <blockquote>{esc(c["quote"])}</blockquote></details></div>"""

    def preview(demo, i):
        controls = []
        outputs = []
        for index, opt in enumerate(demo["options"]):
            ident = f"choice-{i}-{index}"
            controls.append(f'<label><input id="{ident}" name="demo-{i}" type="radio" '
                            f'{"checked" if not index else ""}><span>{esc(opt["label"])}</span></label>')
            outputs.append(f'<div class="answer a{index}"><b>{esc(opt["label"])}</b>'
                           f'<p>{esc(opt["result"])}</p></div>')
        return f"""<div class="demo">
          <div class="demo-top"><strong>{esc(snapshot["project"])}</strong>
          <small>{tr("交互示意 · 虚构案例", "Interactive example · Fictional")}</small></div>
          <p class="scene">{esc(demo["scene"])}</p>
          <fieldset><legend>{esc(demo["prompt"])}</legend>
          <div class="choices">{''.join(controls)}</div></fieldset>
          <div class="outputs" aria-live="polite">{''.join(outputs)}</div>
        </div>"""

    def idea(c, i):
        return f"""<article id="idea-{i}">
          <div class="eyebrow">{i:02} / {tr("先试这一项","Try this first") if i == 1 else tr("另一个方向","Also worth exploring")}</div>
          <h2>{esc(c["title"])}</h2><p class="lead">{esc(c["moment"])}</p>
          <div class="duo">
            <section><h3>{tr("从哪里借来的","Borrowed from")}</h3>
            {''.join(source(x) for x in c["origins"])}
            <h3>{tr("换到这里","How this translates")}</h3>
            <p>{esc(c["transfer"])}</p></section>
            {preview(c["demo"], i)}
          </div>
          <div class="lesson"><strong>{tr("为什么适合","Why it fits")}</strong><p>{esc(c["fit"])}</p></div>
          <div class="lesson"><strong>{tr("先怎么试","First experiment")}</strong><p>{esc(c["experiment"])}</p></div>
          <div class="lesson"><strong>{tr("别照搬什么","Where it breaks")}</strong><p>{esc(c["risk"])}</p></div>
        </article>"""

    def discovery_list():
        groups = []
        for probe in snapshot["probes"]:
            records = []
            for key in probe["selected"]:
                p = snapshot["products"][key]
                if p["state"] == "unchanged":
                    continue
                records.append(f'<p><a href="{esc(safe_url(p["url"]))}" rel="noreferrer">'
                               f'{esc(p["repo"])} ↗</a> {esc(p["description"])}</p>')
            if records:
                question = probe.get("question", {}).get(lang) or probe["query"]
                groups.append(f'<section class="field"><h3>{esc(question)}</h3>{"".join(records)}</section>')
        for p in snapshot["products"].values():
            if p.get("supplied") and p["state"] != "unchanged":
                groups.append(f'<p><a href="{esc(safe_url(p["url"]))}">{esc(p["repo"])} ↗</a></p>')
        return "".join(groups)

    products = snapshot["products"]
    count = len({c["repo"].lower() for q in snapshot["probes"] for c in q["candidates"]})
    sampled = sum(not p.get("supplied") for p in products.values())
    supplied = len(products) - sampled
    problems = [f'{esc(p["query"])} · {esc(w)}' for p in snapshot["probes"] for w in p["warnings"]]
    warnings = ""
    if problems:
        warnings = (f'<details class="warning"><summary>{tr("部分来源未能读取","Partial coverage")}'
                    f' ({len(problems)})</summary>{"<br>".join(problems)}</details>')
    if story:
        headline, why, focus, scope = (esc(story[k]) for k in ("headline", "why", "focus", "scope"))
        toc = "".join(f'<a href="#idea-{n}"><span>{n:02}</span><b>{esc(d["title"])}</b> ↘</a>'
                      for n, d in enumerate(story["ideas"], 1))
        navigation = f'<nav>{toc}</nav>'
        peers = ""
        if story["peers"]:
            peers = (f'<section class="peers"><h3>{tr("同行已经在做什么","What peers already offer")}</h3><div class="alternatives">'
                     + "".join(source(c) for c in story["peers"]) + "</div></section>")
        if story.get("pattern"):
            peers += f'<p class="pattern">{esc(story["pattern"])}</p>'
        body = "".join(idea(c, i) for i, c in enumerate(story["ideas"], 1))
        focus = f'<aside><strong>{tr("这次的取舍","Our bet")}</strong><p>{focus}</p></aside>'
    else:
        navigation = peers = focus = ""
        body = discovery_list()
        if body:
            headline = tr("有哪些做法值得借来试试？", "What could we borrow?")
        elif problems or not products:
            headline = tr("可用样本不足", "Insufficient coverage")
        else:
            headline = tr("已读样本没有新变化", "No changes in the sample")
        why = tr("以下是研究线索。尚未提交经过筛选的产品构想。", "Research leads only. No curated concepts submitted.")
        scope = ""
    toggle = palette = ""
    if brand:
        palette = f"--accent:{brand.color};--link:{readable(brand.color, '#26334b')};"
        checked = " checked" if theme == "auto" else ""
        toggle = (f'<label><input type="checkbox" id="repo-theme"{checked}> '
                  f'{tr("跟随仓库","Match project")}</label>')
    coverage = tr(f"检索到 {count} 个不同的公开仓库，读取 {sampled} 份项目说明",
                  f"{count} distinct GitHub results, {sampled} project descriptions read")
    if supplied:
        coverage += tr(f"，另有 {supplied} 份提供的网页摘录", f", {supplied} supplied page excerpts")
    method = tr("外部做法来自产品自述，未实测。下文构想与试验均为建议，示意数据为虚构。",
                "Product claims come from their authors, without hands-on verification. Concepts and trials are proposals. Demo data is fictional.")
    return Template(TEMPLATE.read_text(encoding="utf-8")).substitute(
        lang=lang, headline=headline, why=why, project=esc(snapshot["project"]),
        date=esc(snapshot["date"]), toggle=toggle, palette=palette, navigation=navigation,
        peers=peers, focus=focus, body=body, warnings=warnings, scope=scope, method=method,
        coverage=coverage, label=tr("产品灵感","Product discovery"),
        run=esc(snapshot["run_id"]))
