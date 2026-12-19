# AlphaDiff v0.5

[English](README.md) · 简体中文

**给自己的产品找一个没想到、又值得试的点子。** AlphaDiff 是给编程 Agent 用的产品研究技能。它从用户正在做的事出发，主动找同类产品，再去其他行业找解决相似问题的做法。你可以在一份 HTML 里试几种操作、核对出处，最后选一个小实验。

[体验 AlphaDiff 给自己做的报告](examples/product-inspiration.html) · [产品背景](examples/product.json) · [构想与引文](examples/ideas.zh.json)

下载 HTML 后用现代浏览器打开。示例里，读者第三次拒绝给阅读应用加每日提醒。借鉴音乐推荐和 RSS 阅读器，你可以试着点“不喜欢提醒”“已经做过了”或“现在没空”，看看下一次研究会走向哪里。这是提议的交互原型，选择只在本页生效。

## 在现有项目里用

把这个仓库放进 Agent 的技能目录，例如 `~/.agents/skills/alphadiff`。在目标项目的工作区说一句就能开始。

> 用 AlphaDiff 帮我想想，用户做完第一次操作之后，下一次为什么还会回来？自己找同类产品，也去别的行业看看。选一个你最看好的方向，给我能点的例子和最低成本的验证办法。

无需先准备竞品名单。按 [SKILL.md](SKILL.md)，Agent 会读项目、选择可公开的通用搜索词、研究产品和撰写构想。每次最多四个构想，首屏先讲最值得试的一个。每个构想都要有跨行业出处、迁移理由、交互示例、验证方法和可能失效的条件。

下次说“用 AlphaDiff 换几个行业继续找，跳过上期讲过的做法”。保留本地 `.alphadiff/discovery/`，方便它记住读过的产品和往期构想。每次运行时主动检索，无常驻任务。

## 命令行验证

Python 3.10+，仅依赖标准库。从本仓库试跑下面的命令。默认读取目标项目的 `.alphadiff/product.json`。若没有，工具会尝试从 README 匹配已知产品类别。未匹配时，Agent 可按[示例](examples/product.json)提供 1–3 个通用搜索词。

```sh
python3 scripts/discover.py --project . --brief examples/product.json --breadth 2 --per-search 3
python3 scripts/build_report.py --project . --mode discover --lang zh --out alphadiff-report.leads.html
```

这两步生成研究线索。**构想由 Agent 或研究者撰写**。阅读上一步打印的快照，把草稿写到目标项目的 `.alphadiff/ideas.json`。新草稿使用当前 `run_id` 和本次实际读到的引文。[示例草稿](examples/ideas.zh.json)只对应当时的搜索。

```sh
python3 scripts/build_report.py --project . --lang zh --ideas .alphadiff/ideas.json
python3 scripts/build_report.py --project . --mode discover --lang zh --theme auto --out alphadiff-report.auto.html
python3 -m unittest discover -s tests -v
```

- 报告默认输出到目标项目的 `alphadiff-report.html`，可离线阅读。打开“核对原文”，点击每个示例的选项，打印时会展开所有结果。默认 Optiver 风格蓝白配色。`--theme auto` 从网站清单、HTML、CSS 或 SVG 识别项目主色，失败时回退到蓝白。
- `--breadth 2–6` 指定跨行业数量，默认 4。可用 `analogies` 指定部分或全部行业，其余按用户任务匹配。`--per-search 1–3` 指定每组最多读几份说明，默认 2。每组会复查排名最靠前的可用项目，并优先补充没读过的产品。`--expand` 会轮换自动匹配的行业，所有名额都优先给新项目。
- 自动检索 GitHub 公开仓库，每组按星数最多取 12 项，再过滤已归档、派生和部分资源列表，读取入选 README 的前 60,000 个字符。支持匿名访问、`GITHUB_TOKEN`、`GH_TOKEN` 或 gh 登录。检索会偏向热门开源项目。Agent 可通过 `--pages` 补充实际读过的商业产品官网或帮助页摘录，报告单独标明来源。
- 仅读取本地背景来选词。会发往 GitHub 的内容包括内置搜索词、`public_queries`、`analogies[].query` 和所选公开仓库的标识。运行前检查这些字段，避免包含内部信息。将目标项目的 `.alphadiff/` 加入忽略列表，分享报告前检查内容。
- 快照和构想分别存在 `.alphadiff/discovery/runs/` 与 `stories/`。用 `--run 运行编号` 离线重建。校验器核对引文、来源角色、选项差异和稳定编号。同一构想再次发布需提供新的引文。含义、需求和新颖性由研究者判断。采集退出码 1 表示有警告或没有可用材料，须核对覆盖范围。
- v0.4 的 GitHub、Gitee、Hacker News 观察与工程决策复核保留在[单独流程](docs/decision-review.md)，可显式使用 `--mode review`。未指定流程或草稿时，构建器选择最近一次采集。v0.3 数据使用 `--legacy`。

[Apache License 2.0](LICENSE)
