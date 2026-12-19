"""Render a portable product research issue. No third-party scripts or image requests."""
from __future__ import annotations

import base64
import re
from html import escape as esc
from pathlib import Path
from string import Template

if __package__:
    from .report_theme import readable
    from .research import png, public_url
else:
    from report_theme import readable
    from research import png, public_url

TEMPLATE = Path(__file__).resolve().parent.parent / "templates/issue.html"


def source_link(url):
    # Link to the corresponding human-readable view of publisher material when possible.
    package = re.fullmatch(r"https://pypi\.org/pypi/([\w.-]+)/([\w.-]+)/json", url)
    raw = re.fullmatch(r"https://raw\.githubusercontent\.com/([^/]+/[^/]+)/(.+)", url)
    if package:
        url = f"https://pypi.org/project/{package[1]}/{package[2]}/"
    elif raw:
        url = f"https://github.com/{raw[1]}/blob/{raw[2]}"
    return esc(public_url(url))


def render(snapshot, issue, lang, brand=None, theme="optiver"):
    def t(zh, en):
        return zh if lang == "zh" else en

    docs, products = snapshot["sources"], snapshot["products"]
    independent = snapshot.get("schema_version") == "0.7"
    project = esc(snapshot.get("project", t("外部观察", "Field notes")))
    cases = issue["cases"]
    nums = {c["product"]: i for i, c in enumerate(cases, 1)}
    labels = dict(help=t("帮助文档", "Help"), product=t("产品页", "Product page"),
                  release=t("更新说明", "Release"), reference=t("技术文档", "Reference"),
                  example=t("原始样例", "Example"), feedback=t("用户反馈", "Feedback"),
                  readme="README", screenshot=t("产品原图", "Source image"))
    link_attrs = 'target="_blank" rel="noopener noreferrer"'

    def source(doc):
        name = esc(doc.get("title", "")) or labels[doc["kind"]]
        supplied = t(" · 手工摘录", " · Supplied") if doc.get("supplied") else ""
        return (f'<a href="{source_link(doc["url"])}" {link_attrs}>'
                f'{name}{supplied} ↗</a>')

    def bars(data, show_rates):
        rows = []
        largest = max(item["hits"] for item in data) or 1
        for item in data:
            hits, total = item["hits"], item["total"]
            scale = (hits / total if show_rates else hits / largest) * 100
            value = f'<em>{hits} / {total}</em>{scale:.1f}%' if show_rates else str(hits)
            rows.append(f'<div class="chart-row"><span>{esc(item["period"])}</span><strong>{value}</strong>'
                        f'<div class="track"><i style="width:{scale:.3f}%"></i></div></div>')
        return "".join(rows)

    def demo(d, name):
        controls, results = [], []
        for i, op in enumerate(d["options"]):
            controls.append(f'<label><input type="radio" name="{name}" value="{i}"'
                            f'{" checked" if i == 0 else ""}><span>{esc(op["label"])}</span></label>')
            content = (bars(d["counts"], i == 1) if "counts" in d else
                       f'<h3>{esc(op["title"])}</h3><p>{esc(op["body"])}</p>')
            results.append(f'<div class="answer"><small>{esc(op["label"])}</small>'
                           f'{content}'
                           f'<p class="verdict">{esc(op["outcome"])}</p></div>')
        origin = t("公开样本 · 复算", "Public data · Recalculated") if "counts" in d else t("虚构情境", "Fictional example")
        if name == "sample":
            origin = t("公开记录 · 节选", "Public records · Excerpts")
        return f"""<section class="demo">
          <div class="demo-label"><b>{t("动手试试", "Try it")}</b>
          <span>{origin}</span></div>
          <fieldset><legend>{esc(d["prompt"])}</legend>
          <div class="choices">{''.join(controls)}</div></fieldset>
          <div class="results" aria-live="polite">{''.join(results)}</div>
        </section>"""

    def fact(item):
        quotes = "".join(f'<blockquote>{esc(c["quote"])}<br>{source(docs[c["source"]])}</blockquote>'
                         for c in item["evidence"])
        return (f'<li><p>{esc(item["text"])}</p><details><summary>'
                f'{t("核对原文", "Read evidence")}</summary>{quotes}</details></li>')

    def exhibit(c):
        if "image" in c:
            doc = docs[c["image"]]
            data = png(base64.b64decode(doc["png"], validate=True))
            graphic = (f'<a class="zoom" href="{source_link(doc["url"])}" {link_attrs}>'
                       f'<img alt="{esc(c["title"])}" src="data:image/png;base64,{data}">'
                       f'<span>{t("放大看图", "Enlarge")} ⤢</span></a>')
            footer = source(doc)
        else:
            graphic = "<dl>" + "".join(f'<div><dt>{esc(r["label"])}</dt><dd>{esc(r["value"])}</dd></div>'
                                       for r in c["rows"]) + "</dl>"
            footer = ""
        return (f'<figure><h3>{esc(c["title"])}</h3>{graphic}'
                f'<figcaption>{esc(c["caption"])} {footer}</figcaption></figure>')

    def chapter(card, n):
        p = products[card["product"]]
        role = esc(p["field"]) if independent else (
            t("同类产品", "Peer") if p["role"] == "peer" else t("跨行业", "Other field"))
        lesson = t("再想一步", "Implication") if independent else t("值得借鉴", "What to borrow")
        proof = ""
        if n == 1 and "counts" in issue["cover"]:
            links = "".join(source(docs[key]) for key in issue["cover"]["sources"])
            proof = f'<div class="proof">{esc(issue["cover"]["note"])}<br>{links}</div>'
        website = (f'<a class="vendor" href="{esc(public_url(p["website"]))}" {link_attrs}>'
                   f'{t("官方入口","Visit product")} ↗</a>' if p.get("website") else "")
        next_link = (f'<a href="#read-{n+1}">{t("接着读", "Next")} · '
                     f'{esc(products[cases[n]["product"]]["name"])} ↓</a>' if n < len(cases)
                     else f'<a href="#compare">{t("把它们放在一起看", "Compare the products")} ↓</a>')
        refs = dict.fromkeys(e["source"] for item in card["facts"] for e in item["evidence"])
        # Printed issues retain clickable links even with the transcripts closed.
        paper = " · ".join(source(docs[key]) for key in refs)
        return f"""<article id="read-{n}" data-group="stories">
          <div class="rubric"><b>{n:02} / {len(cases):02}</b> {role} <span>·</span> {esc(p["name"])}{website}</div>
          <h2>{esc(card["title"])}</h2><p class="intro">{esc(card["intro"])}</p>
          <div class="spread"><ol>{''.join(fact(item) for item in card["facts"])}</ol>
          {exhibit(card["exhibit"])}</div>{proof}
          <div class="lesson"><b>{lesson}</b><p>{esc(card["insight"])}</p></div>
          <div class="paper">{paper}</div>
          <div class="turn"><a href="#stories">↑ {t("目录", "Contents")}</a>{next_link}</div>
        </article>"""

    def comparison(p):
        refs = "".join(f'<a href="#read-{nums[key]}">{esc(products[key]["name"])} ↑</a>'
                       for key in p["products"])
        return f'<section><h3>{esc(p["title"])}</h3><p>{esc(p["text"])}</p><div>{refs}</div></section>'

    toc = "".join(f'<a href="#read-{n}"><span>{n:02}</span><b>{esc(products[c["product"]]["name"])}</b>'
                  f'<span class="toc-title">{esc(c["title"])}</span><span>↓</span></a>'
                  for n, c in enumerate(cases, 1))
    missed = [f'{esc(k)} · {esc(v["error"])}' for k, v in docs.items() if "error" in v]
    partial = (t("部分来源不可用", "Partial coverage") + f' ({len(missed)})') if missed else ""
    coverage = (t("本期范围与来源", "Scope and sources") + (f" · {partial}" if partial else ""))
    origin = t("产品介绍来自公开资料，未登录实测。观点为编辑解读，交互示例均为虚构。",
               "Based on public documentation without hands-on verification. Interpretations are editorial. Demos are fictional.")
    if independent:
        origin = t("依据公开材料，未登录实测。图表复算与虚构示例分别标注，解读仅限所列样本。",
                   "Public sources, no hands-on verification. Illustrations and calculations are labeled separately.")
    index = []
    for pid in nums:
        sources = [source(v) for v in docs.values() if v["product"] == pid and "error" not in v]
        index.append(f'<li>{esc(products[pid]["name"])} · {" · ".join(sources)}</li>')
    method = (f'<details class="sources"><summary>{coverage}</summary><p>{esc(issue["scope"])}</p>'
              f'<p>{origin}</p><ul>{"".join(index)}</ul>{"<br>".join(missed)}</details>')
    toggle = palette = ""
    if brand:
        palette = f"--link:{readable(brand.color, '#27354d')};--accent:{brand.color};"
        toggle = (f'<label><input id="repo-theme" type="checkbox"{" checked" if theme == "auto" else ""}>'
                  f' {t("跟随仓库","Match project")}</label>')
    app = issue.get("application")
    action = (t(f"{project} 怎么用", f"For {project}") if len(project) < 9 else t("项目启发", "Takeaway"))
    skip = t(f"直接看{project}案例", f"Skip to {project}")
    last_section = ""
    if app:
        basis = ""
        if independent:
            links = "".join(f'<a href="#read-{nums[pid]}">{esc(products[pid]["name"])} ↑</a>'
                            for pid in app["from"])
            basis = (f'<div class="basis"><strong>{t("借用了什么", "Influences")}</strong> &nbsp;{links}'
                     f'<p>{esc(app["limit"])}</p><p>{esc(app["basis"])}</p></div>')
        layout = Template(TEMPLATE.with_name("application.html").read_text(encoding="utf-8"))
        anchor = 'id="apply"'
        if "sample" in app:
            sample = app["sample"]
            refs = []
            for item in sample["demo"]["options"]:
                quotes = "".join(f'<blockquote>{esc(ref["quote"])}<br>{source(sample["sources"][ref["source"]])}'
                                 f'</blockquote>' for ref in item["evidence"])
                refs.append(f'<details><summary>{esc(item["label"])} · {t("核对原文", "Read evidence")}</summary>'
                            f'{quotes}</details>')
            ids = dict.fromkeys(ref["source"] for item in sample["demo"]["options"] for ref in item["evidence"])
            paper = " · ".join(source(sample["sources"][key]) for key in ids)
            proof = (f'<div class="basis"><p>{esc(sample["limit"])}</p>{"".join(refs)}'
                     f'<div class="paper">{paper}</div></div>')
            last_section = layout.substitute(
                anchor=anchor, action=action, proposal=t("公开材料试读", "Worked example"),
                app_title=esc(sample["title"]), fit=esc(sample["intro"]),
                experiment=t("读完再想一步", "What changes"), trial=esc(sample["finding"]),
                application=demo(sample["demo"], "sample"), basis=proof)
            anchor = 'id="try" data-group="apply"'
        last_section += layout.substitute(
            anchor=anchor, action=action, proposal=t("构想 · 还未验证", "Proposal · Untested"), app_title=esc(app["title"]),
            fit=esc(app["fit"]), experiment=t("先试一件小事", "A small test"), trial=esc(app["trial"]),
            application=demo(app["demo"], "app"), basis=basis)
    return Template(TEMPLATE.read_text(encoding="utf-8")).substitute(
        lang=lang, project=project, headline=esc(issue["headline"]), lead=esc(issue["lead"]),
        date=esc(snapshot["date"]), palette=palette, toggle=toggle, issue=t("产品观察", "Product field notes"),
        top=t("本期发现", "Lead"), directory=t("产品目录", "Products"),
        compare=t("放在一起看", "Compare"), version="v0.7" if independent else "v0.6",
        app_nav=f'<a href="#apply">{action}</a>' if app else "",
        skip_link=(f'<a href="#apply">{skip} ↘</a>' if app else f'<a href="#stories">{t("挑一篇读", "Browse")} ↘</a>'),
        next_link=f'<a href="#apply">{action} ↓</a>' if app else "",
        start=t("从第一篇读起", "Read the first story"),
        cover=demo(issue["cover"], "cover"), toc=toc, count=len(cases),
        path=t("顺着读，或选一个问题", "Read in order or pick a question"),
        chapters="".join(chapter(c, i) for i, c in enumerate(cases, 1)),
        interpretation=t("编辑观察 · 仅限本期样本", "Editorial observations · This sample only"),
        comparisons="".join(comparison(p) for p in issue["patterns"]),
        last_section=last_section, method=method, close=t("关闭", "Close"),
        print_scope=f'<h3>{coverage}</h3><p>{esc(issue["scope"])}</p><p>{origin}</p>{"<br>".join(missed)}',
        back=t("回到开头", "Back to top"))
