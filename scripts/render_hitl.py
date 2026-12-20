"""Portable review sheets. Responses leave the browser only when the reviewer shares them."""
from html import escape as e
from pathlib import Path
from string import Template

if __package__:
    from .render_issue import source_link
    from .report_theme import readable
else:
    from render_issue import source_link
    from report_theme import readable

TEMPLATE = Path(__file__).resolve().parents[1] / "templates/hitl.html"


def render(state, brand=None):
    zh = state["lang"] == "zh"

    def t(a, b):
        return a if zh else b

    stage = state["stage"]
    page = state["pending"]["page"]
    product = page if stage == "product" else state["memory"]["product"]
    phases = {"product":t("产品理解","Product"), "map":t("研究地图","Map"),
              "study":t("项目深读","Evidence"), "options":t("产品决策","Decisions")}
    flow_names = {row["id"]: row["title"] for row in product["flows"]}
    labels = {"primary":t("核心","Primary"), "secondary":t("辅助","Secondary"),
              "open":t("暂不确定","Unsure"), "skip":t("暂不研究","Exclude"),
              "focus":t("重点看","Prioritize"), "deepen":t("继续深挖","Investigate"),
              "correct":t("需要修正","Correct"), "save":t("收藏","Save"),
              "reject":t("否决","Reject"), "accept":t("采纳","Accept")}
    flags = {"available":"", "manual":t("手动衔接","Manual"),
             "conditional":t("有条件","Conditional"), "placeholder":t("仅入口","Placeholder")}
    attrs = 'target="_blank" rel="noopener noreferrer"'

    def review(key, choices):
        opts = ''.join(f'<option value="{k}">{labels[k]}</option>' for k in choices)
        return f"""<div class="review" data-item="{e(key)}"><label>{t("你的判断","Your view")}
        <select><option value="">{t('未标记','Unmarked')}</option>{opts}</select></label>
        <input aria-label="{t('补充说明','Note')} {e(key)}" maxlength="500"
        placeholder="{t('可选，写下误解或遗漏','Optional correction or detail')}"></div>"""

    def note(label, text, cls=""):
        return f'<p class="line {cls}"><b>{label}</b><span>{e(text)}</span></p>'

    def heading(title, subtitle=""):
        return f'<div class="section"><h2>{title}</h2><span>{subtitle}</span></div>'

    def proof(refs):
        rows = []
        for key in refs:
            f = product["facts"][key]
            rows.append(f'<li>{e(f["text"])} <small>{e(f["label"])} · L{f["lines"]}</small></li>')
        markers = ", ".join("L" + product["facts"][k]["lines"] for k in refs)
        return (f'<small class="print-refs">{t("依据","Evidence")} · {markers}</small>'
                f'<details class="proof"><summary>{t("核对依据","Check evidence")} ({len(rows)})</summary>'
                f'<ul>{"".join(rows)}</ul></details>')

    def journey(n, item):
        nodes, steps, refs = [], [], {}
        for st in item["steps"]:
            kind = st["kind"]
            flag = f'<em>{flags[kind]}</em>' if flags[kind] else ""
            nodes.append(f'<span class="{kind}">{e(st["label"])}</span>')
            steps.append(f'<li><b>{e(st["label"])}{flag}</b> {e(st["detail"])}</li>')
            refs.update(dict.fromkeys(st["refs"]))
        return f"""<article id="flow-{item['id']}" class="journey">
          <details class="route" {"open" if n == 1 else ""}>
            <summary><span class="routeTitle"><i>{n:02}</i><strong>{e(item["title"])}</strong>
            <span class="actor">{e(item["who"])}</span></span>
            <span class="chain">{''.join(nodes)}</span></summary>
            <div class="content">
              <div><h4>{t("用户遇到的事 · 推断","Situation · Inferred")}</h4>
              <p>{e(item['trigger'])}</p><p>{e(item['problem'])}</p>
              <h4>{t("完成标志 · 待核对","Done when · To verify")}</h4><p>{e(item["outcome"])}</p></div>
              <div><h4>{t("材料中的实际路径","Documented steps")}</h4>
              <ol>{''.join(steps)}</ol>{proof(refs)}</div>
            </div>
            <div class="boundary">{note(t("下次能复用","Reused"),item["reuse"])}
            {note(t("尚不清楚","Unknown"),item["unknown"],"unknown")}</div>
            {review(item["id"], ("primary", "secondary", "skip", "correct"))}
          </details></article>"""

    def lens(item):
        links = " · ".join(f'<a href="#flow-{k}">{e(flow_names[k])}</a>' for k in item["flows"])
        return f"""<article class="lens"><h3>{e(item["title"])}</h3>
        {note(t("支持它的线索","Support"),item["reason"])}
        {note(t("为什么存疑","Doubt"),item["counter"])}
        {note(t("怎样判断","Signal"),item["signal"])}
        <div class="links">{links}</div>{review(item["id"], ("primary","secondary","open","correct"))}</article>"""

    def direction(row):
        projects = []
        for p in row["projects"]:
            if "website" in p:
                projects.append(f'<li><a href="{source_link(p["website"])}" {attrs}>{e(p["name"])} ↗</a>'
                                f' <small>{t("商业补充","Commercial")}</small><p>{e(p["reason"])}</p></li>')
                continue
            repo = e(p["repo"])
            meta = state["search"]["candidates"][p["repo"]]
            role = t("同行","Peer") if p["role"] == "peer" else t("相邻","Adjacent")
            projects.append(f'<li><a href="https://github.com/{repo}" {attrs}>{repo} ↗</a>'
                            f' <small>{role} · {e(meta["license"])}</small><p>{e(p["reason"])}</p></li>')
        return f"""<article class="block"><small>{e(flow_names[row["flow"]])}</small>
        <h3>{e(row["title"])}</h3><p>{e(row["why"])}</p><ul>{''.join(projects)}</ul>
        {note(t("还要查明","To establish"),row["unknown"])}
        {review(row["id"], ("focus", "skip", "correct"))}</article>"""

    def reference(pid):
        snapshot = state["snapshot"]
        meta = snapshot["selection"][pid]
        prod = snapshot["products"][pid]
        if "repo" not in meta:
            return f'<a href="{source_link(prod["website"])}" {attrs}>{e(prod["name"])} ↗</a>'
        return (f'<a href="https://github.com/{e(meta["repo"])}/tree/{meta["sha"]}" {attrs}>'
                f'{e(meta["repo"])} · {meta["sha"][:7]} ↗</a>')

    def case(row):
        pid, facts = row["product"], []
        snap = state["snapshot"]
        for fact in row["facts"]:
            passages = []
            for ref in fact["evidence"]:
                doc = snap["sources"][ref["source"]]
                passages.append(f'<blockquote>{e(ref["quote"])}<br><a href="{source_link(doc["url"])}"'
                                f' {attrs}>{e(doc["title"])} ↗</a></blockquote>')
            facts.append(f'<details class="proof"><summary>{e(fact["text"])}</summary>{"".join(passages)}</details>')
        return f"""<article class="block">{reference(pid)}<h3 data-title>{e(row["title"])}</h3>
        <p>{e(row["workflow"])}</p>{''.join(facts)}{note(t("已有交集","Overlap"),row["overlap"])}
        {note(t("值得留意","Discovery"),row["insight"])}{note(t("局限与代价","Trade-off"),row["limit"])}
        {review(pid, ("focus","skip","deepen","correct"))}</article>"""

    def option(row):
        related = " · ".join(reference(k) for k in row["from"])
        titles = (("existing",t("当前做法","Today")), ("change",t("改变哪一步","Change")),
                  ("why",t("用户价值","Value")), ("against",t("不做的理由","Downside")),
                  ("test",t("小实验","Test")), ("stop",t("放弃条件","Stop if")))
        body = "".join(note(v, row[k]) for k,v in titles)
        return f"""<article class="block"><small>{e(flow_names[row['capability']])}</small>
        <h3 data-title>{e(row["title"])}</h3>{body}<div class="links">{related}</div>
        {review(row["id"], ("accept","save","reject","deepen","correct"))}</article>"""

    if stage == "product":
        basis = t("据产品说明整理，未直接核对源码","Supplied overview · No repository inspection")
        if product["mode"] == "repository":
            basis = t(f'核对了 {page["file_count"]} 份项目文件', f'{page["file_count"]} project files checked')
        body = heading(t("这些任务怎样连起来","How the tasks connect"),
                       t("点击步骤，查看具体流程","Select a step to see the workflow"))
        body += '<div class="paths">'
        for path in page["paths"]:
            nodes = "".join(f'<a href="#flow-{s["flow"]}">{e(s["label"])}</a>' for s in path["nodes"])
            body += f'<div class="path"><b>{e(path["title"])}</b><div>{nodes}</div></div>'
        body += '</div>'
        body += heading(t("逐条核对用户任务","Check each task"),
                       t("点开任意一行，核对依据或纠正","Open a row for evidence and corrections"))
        body += '<div class="journeys">' + ''.join(journey(n,f) for n,f in enumerate(page["flows"],1)) + '</div>'
        body += heading(t("哪种价值更重要？","Which value matters most?"),
                        t("以下是定位假设，可以先不选","Hypotheses · Optional"))
        body += '<div class="lenses">' + ''.join(lens(p) for p in page["positions"]) + '</div>'
        if page["corrections"]:
            body += heading(t("依据你的反馈修正","Corrections for review"))
            body += '<ul>' + ''.join(f'<li>{e(s)}</li>' for s in page["corrections"]) + '</ul>'
        old = state["memory"]
        if old:
            before = {f["id"]:f for f in old["product"]["flows"]}
            after = {f["id"]:f for f in page["flows"]}
            changed = [v["title"] for k,v in after.items() if before.get(k) != v]
            removed = [v["title"] for k,v in before.items() if k not in after]
            body += heading(t("与上次确认版对照","Since approval"))
            body += note(t("新增或调整","New or changed"), " / ".join(changed) or "—")
            body += note(t("不再列出","Removed"), " / ".join(removed) or "—")
    elif stage == "map":
        result = state["search"]
        basis = t("GitHub 初筛 · 尚未深读","GitHub shortlist · Preliminary")
        if any(p["partial"] for p in result["probes"]):
            basis += t(" · 部分结果不完整"," · Incomplete search results")
        body = ''.join(direction(row) for row in page["directions"])
    elif stage == "study":
        basis = t("按提交核对的文档与实现","Pinned documents and implementation")
        if any(d.get("error") or d.get("truncated") for d in state["snapshot"]["sources"].values()):
            basis += t(" · 部分来源不完整"," · Some sources incomplete")
        body = ''.join(case(row) for row in page["cases"])
    else:
        basis = t("待验证的产品取舍","Choices to test")
        body = ''.join(option(row) for row in page["opportunities"])
        if "no_go" in page:
            body += note(t("建议暂缓","Hold"),page["no_go"])
    if "scope" in page:
        body += f'<aside class="scope">{note(t("范围与限制","Scope"),page["scope"])}</aside>'
    nav = ''.join(f'<li class="{"here" if k == stage else ""}">{i:02} {v}</li>'
                  for i,(k,v) in enumerate(phases.items(),1))
    palette = ""
    if brand:
        palette = ("@media screen{:root{--ink:#f2f7ff;--dim:#bfd1eb;--bg:#0b2547;--line:#3d5677;"
                   "--soft:#143358;color-scheme:dark;--blue:" + readable(brand.color, "#143358") +
                   ";--brand:" + brand.color + "}.chain span:is(.manual,.conditional,.placeholder){color:#ffc366}}")
    return Template(TEMPLATE.read_text(encoding="utf-8")).substitute(
        language=state["lang"], stage=stage, phase=phases[stage], nav=nav,
        number=ROUNDS_INDEX[stage], name=e(product["name"]), palette=palette,
        headline=e(page["headline"]), summary=e(page["summary"]), question=e(page["question"]),
        basis=basis, body=body, revision=e(state["pending"]["revision"]),
        waiting=t("待你确认","Awaiting review"), prompt=t("最需要你判断","Your call"),
        audience=e(page["audience"]) if stage == "product" else e(product["name"]),
        go=t("写反馈","Respond"), all=t("展开全部","Expand all"), fold=t("收起全部","Collapse all"),
        feedback=t("这轮，听你的判断","Review this round"),
        help=t("可以直接在对话里回复。也可在此标记，再把生成的回复发回对话。此页离线运行，不会自动提交。",
               "Reply in chat, or mark this page and return the generated response. Nothing is submitted automatically."),
        hint=t("哪些地方需要改？也可以补一个真实场景。","Corrections or an example from real work"),
        again=t("请先修订本轮","Request revision"), confirm=t("确认本轮","Approve round"),
        make=t("生成回复","Prepare response"), copy=t("复制回复","Copy response"),
        save=t("下载回复","Save response"), ready=t("已复制","Copied"), choose=t("请先选择如何处理本轮。","Choose a response."),
        revise=t("有待修正或深挖的内容，请先选修订。","Resolve corrections or requests to investigate first."),
        explain=t("请写下需要修订的内容。","Describe the changes."), none=t("请至少保留一项，或选择修订。","Keep a task or request revision."),
        footer=t("确认仅覆盖本轮。未选择的定位仍保留为假设。","Approval covers this round only. Unselected hypotheses stay open."))


ROUNDS_INDEX = {"product":1, "map":2, "study":3, "options":4}
