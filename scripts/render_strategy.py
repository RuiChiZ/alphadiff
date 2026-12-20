"""A portable decision-first brief. HTML controls work offline, including without scripting."""
from __future__ import annotations

import base64
from html import escape as esc
from pathlib import Path
from string import Template

if __package__:
    from .render_issue import source_link
    from .report_theme import readable
    from .research import png, public_url
else:
    from render_issue import source_link
    from report_theme import readable
    from research import png, public_url

TEMPLATE = Path(__file__).resolve().parent.parent / "templates/strategy.html"


def display(number):
    return format(number.normalize(), "f")


def plot(demo, option, t):
    band = demo["band"]
    mid, margin, unit = band["mid"], band["margin"], esc(band["unit"])
    value = option["value"]
    low, high = mid - margin, mid + margin
    values = [low, high] + [op["value"] for op in demo["options"]]
    bottom, top = min(values), max(values)
    span = top - bottom

    def position(x):
        return f"{4 + 92 * (x-bottom)/span:.4f}%"

    result = (t("低于区间", "Below range") if value < low else t("高于区间", "Above range")
              if value > high else t("落在区间内", "In range"))
    ref = f'{display(low)}{unit} – {display(high)}{unit}'
    return f"""<div class="measure"><b>{display(value)}{unit}</b><span>{result}</span></div>
    <div class="scale" aria-hidden="true"><i style="left:{position(low)};width:{92*(high-low)/span:.4f}%"></i>
    <b style="left:{position(value)}"></b></div>
    <div class="axis"><span>{display(bottom)}{unit}</span><span>{t('参考区间','Range')} {ref}</span></div>"""


def render(run, story, lang, brand=None):
    def t(zh, en):
        return zh if lang == "zh" else en

    docs, products = run["sources"], run["products"]
    profile = run["profile"]
    project = esc(profile["name"])
    roles = {"peer": t("同行", "Peer"), "adjacent": t("相邻", "Adjacent"), "cross": t("跨行业", "Other field")}
    nums = {case["product"]: n for n, case in enumerate(story["cases"], 1)}
    attrs = 'target="_blank" rel="noopener noreferrer"'

    def link(key):
        doc = docs[key]
        label = esc(doc.get("title", key))
        if doc.get("supplied"):
            label += t(" · 手工摘录", " · Supplied")
        return f'<a href="{source_link(doc["url"])}" {attrs}>{label} ↗</a>'

    def proof(refs, title):
        quotes = "".join(f'<blockquote>{esc(r["quote"])}<br>{link(r["source"])}</blockquote>' for r in refs)
        return f'<details><summary>{title}</summary>{quotes}</details>'

    def paper(refs):
        return '<div class="paper">' + " · ".join(link(k) for k in dict.fromkeys(r["source"] for r in refs)) + '</div>'

    demo = story.get("demo")
    feature = ""
    if demo:
        controls, answers = [], []
        refs = list(demo.get("evidence", []))
        for i, op in enumerate(demo["options"]):
            label = esc(op["label"])
            controls.append(f'<label><input type="radio" name="view" value="{i}"{" checked" if not i else ""}>'
                            f'<span>{label}</span></label>')
            graphic = plot(demo, op, t) if "band" in demo else ""
            answers.append(f'<div class="answer"><small>{label}</small>{graphic}<h3>{esc(op["title"])}</h3>'
                           f'<p>{esc(op["body"])}</p><p class="verdict">{esc(op["outcome"])}</p></div>')
            refs.extend(op.get("evidence", []))
        origin = t("公开案例", "Public record") if refs else t("虚构示例", "Fictional scenario")
        demo_refs = proof(refs, t("核对案例原文", "Check the record")) + paper(refs) if refs else ""
        feature = f"""<div class="feature">
          <div class="lab"><div class="eyebrow">{origin}<span>{t('切换选项看变化','Switch views')}</span></div>
          <fieldset><legend>{esc(demo["prompt"])}</legend>
          <p class="context">{esc(demo["context"])}</p><div class="tabs">{''.join(controls)}</div></fieldset>
          <div class="answers" aria-live="polite">{''.join(answers)}</div></div>{demo_refs}</div>"""

    cards, directory = [], []
    for case in story["cases"]:
        pid = case["product"]
        product, match = products[pid], run["selection"][pid]
        website = product.get("website")
        name = esc(product["name"])
        if website:
            name = f'<a href="{esc(public_url(website))}" {attrs}>{name} ↗</a>'
        meta = t("商业产品", "Commercial")
        if match.get("repo"):
            repo = esc(match["repo"])
            rev = esc(match["sha"])
            name = f'<a href="https://github.com/{repo}" {attrs}>{esc(product["name"])} ↗</a>'
            meta = (f'<a href="https://github.com/{repo}/tree/{rev}" {attrs}>'
                    f'GitHub · {rev[:7]} ↗</a><br>{esc(match["license"])}')
        directory.append(f'<a href="#case-{nums[pid]}"><span><b>{esc(product["name"])}</b>'
                         f'<small>{roles[match["role"]]} · {esc(match["capability"])}</small></span>'
                         f'<strong>{esc(case["title"])}</strong><span aria-hidden="true">↘</span></a>')
        facts = "".join(f'<p>{esc(f["text"])}</p>' for f in case["facts"])
        refs = [ref for fact in case["facts"] for ref in fact["evidence"]]
        graphic = ""
        if case.get("image"):
            image = docs[case["image"]]
            data = png(base64.b64decode(image["png"], validate=True))
            graphic = (f'<figure><a href="{source_link(image["url"])}" {attrs}>'
                       f'<img alt="{esc(case["caption"])}" src="data:image/png;base64,{data}"></a>'
                       f'<figcaption>{esc(case["caption"])} · {link(case["image"])}</figcaption></figure>')
        cards.append(f"""<article id="case-{nums[pid]}">
         <div class="who"><small>{nums[pid]:02} / {roles[match["role"]]}</small><h3>{name}</h3>
         <p>{esc(product["field"])}</p><div class="repo">{meta}</div></div>
         <div class="story"><h3 data-title>{esc(case["title"])}</h3>{facts}{graphic}
         {proof(refs,t("查阅产品原文","Read the evidence"))}{paper(refs)}</div>
         <aside><small>{esc(match["capability"])}</small><p>{esc(match["why"])}</p>
         <p class="read">{esc(case["insight"])}</p>
         <p class="limit">{esc(case["limit"])}</p></aside></article>""")

    ideas = []
    for i, item in enumerate(story["opportunities"], 1):
        related = "".join(f'<a href="#case-{nums[k]}">{esc(products[k]["name"])} ↑</a>' for k in item["from"])
        record = ""
        if "example" in item:
            refs = item["evidence"]
            record = (f'<div class="example"><small>{t("公开案例","Public record")}</small>'
                      f'<p>{esc(item["example"])}</p>{proof(refs,t("核对原文","Check source"))}{paper(refs)}</div>')
        ideas.append(f"""<div class="idea"><div class="proposal">
        <small>{i:02} / {esc(item["capability"])}</small>
        <h3 data-title>{esc(item["title"])}</h3><p>{esc(item["change"])}</p>
        {record}<div class="influences">{related}</div></div>
        <aside><small>{t("先做个小实验","Try this first")}</small><p>{esc(item["test"])}</p>
        <small>{t("什么时候放弃","When to stop")}</small><p>{esc(item["stop"])}</p></aside></div>""")

    missed = [esc(key) for key, d in docs.items() if "error" in d]
    partial = t("未接入目标仓库 · 仅供初筛", "Partial context · No target repository")
    status = partial if not profile["verified_files"] else t(
        f'已核对 {profile["verified_files"]} 份项目文件', f'{profile["verified_files"]} project files checked')
    if profile.get("mode") == "overview":
        status = t("依据产品说明 · 未直接核对仓库", "Based on a product overview · No repository access")
    elif profile["verified_files"] == 1 or len(profile["areas"]) == 1:
        status += t(" · 局部视角", " · Limited coverage")
    areas = "".join(f'<li><b>{esc(k)}</b> · {esc(v)}</li>' for k,v in profile["areas"].items())
    scope_title = t("本次调研的假设", "Working assumptions") if not profile["verified_files"] else t(
        "对产品的理解", "Product context")
    warning = (t("部分来源不可用 · ", "Partial coverage · ") + ", ".join(missed)) if missed else ""
    if any(p.get("partial") for p in run["probes"]):
        warning += t(" GitHub 搜索结果不完整。", " GitHub search returned partial results.")
    palette = toggle = ""
    if brand:
        toggle = (f'<label class="toggle"><input type="checkbox" id="repo-theme" checked>'
                  f' {t("跟随仓库", "Project theme")}</label>')
        palette = f'--blue:{readable(brand.color, "#132748")};--accent:{brand.color};'
    return Template(TEMPLATE.read_text(encoding="utf-8")).substitute(
        lang=lang, project=project, date=esc(run["date"]), palette=palette, toggle=toggle,
        headline=esc(story["headline"]), lead=esc(story["lead"]), feature=feature,
        overview=t("本期发现", "Discovery"), caption=t("GitHub 开源调研", "Open-source discovery"),
        directory="".join(directory), status=status, areas=areas, unknowns=esc(profile["unknowns"]),
        insights=t("项目对照", "Projects"), opportunities=t("产品构想", "Ideas"), context=t("研究范围", "Scope"),
        go=t("直接看构想", "Explore ideas"), browse=t("从第一个项目读起", "Read the first project"),
        cases="".join(cards), ideas="".join(ideas), products_heading=t("哪些做法值得借鉴？", "What can we learn?"),
        ideas_heading=(t(f"{project} 可以试什么？", f"What could {project} try?") if profile["verified_files"]
                       else t("如果场景成立，可以怎么试？", "Ideas if the assumptions hold")),
        untested=t("产品构想 · 尚未验证", "Proposals · Untested"),
        product_info=scope_title, audience=esc(profile["audience"]),
        job=esc(profile["purpose"]), basis=esc(profile["basis"]), scope=esc(story["scope"]), warning=warning,
        index_title=t("按问题选择项目", "Browse by question"),
        count=t(f"{len(cards)} 个项目",f"{len(cards)} projects"), back=t("回到开头", "Back to top"))
