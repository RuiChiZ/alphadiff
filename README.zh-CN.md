# AlphaDiff v0.6

[English](README.md) · 简体中文

**用一句话，给正在做的产品找一个新视角。** AlphaDiff 是给编程 Agent 用的产品研究技能。它会在你的工作区理解用户正在做的事，研究商业产品的具体操作，去别的行业寻找类似问题，最后交付一份可以离线阅读的产品观察。

[下载示例 HTML](examples/field-notes.html) · [研究计划](examples/research-plan.json) · [完整稿件](examples/issue.json)

示例用一个虚构的日记应用演示阅读方式。翻开首页，试着在“刻意做过的链接”和“偶然提到的词”之间切换。同一个项目的开始日期，可能因此提前两个月。

## 在自己的项目里运行

将本仓库放进 Agent 的技能目录，例如 `~/.agents/skills/alphadiff`。确认 Agent 能读取 [SKILL.md](SKILL.md)，在目标项目里说一句话就够了。

> 用 AlphaDiff 跑一下这个项目。

默认工作流由 Agent 选择问题、搜索公开产品、核实资料和撰写报告。无需预填竞品名单。Agent 应有联网搜索和本地读写权限。脚本使用 Python 3.10+ 标准库，不需要另配模型密钥。

## 打开报告怎么读

1. **本期发现**。首屏直接回答一个问题。点另一种情境，看同一个选择为何会得到不同的结果。
2. **产品目录**。按自己关心的问题跳读。看界面原图或具体案例，点“核对原文”查证。厂商入口供继续探索。
3. **放在一起看**。看不同产品如何处理同一个难题。这里只归纳已读样本。
4. **项目启发**。用最后一个例子判断这对自己的用户有没有价值。全篇只提一个小实验。

交互示例使用虚构数据。界面图、公开样例和编辑推断分别标注。本地 HTML 无需加载第三方资源。打印时会并列显示各选项。默认蓝白配色，`--theme auto` 识别项目主色，失败时回退到蓝白。

## 工具如何协作

Agent 通过可用的网页搜索工具寻找厂商帮助中心、产品官网、发布说明和实例。脚本匿名读取选中的 HTTPS 链接，按本地关键词推荐同站延伸阅读，允许保存厂商 PNG 原图。支持 HTML、Markdown、JSON、PyPI 发布者说明。需登录或依赖网页脚本时，可以附上亲自核实的短摘录，报告会标明摘录来源。研究没有固定行业列表。商业同行需要产品方资料，跨行业样本也必须有可核对的内容。

从此仓库运行下列命令，`PROJECT` 指向目标项目。正常使用时由 Agent 完成这些步骤。

```sh
python3 scripts/research.py --project "$PROJECT"
python3 scripts/research.py --project "$PROJECT" --read product-id/source-id
python3 scripts/build_report.py --project "$PROJECT" --lang zh --issue "$PROJECT/.alphadiff/issue.json"
python3 scripts/build_report.py --project "$PROJECT" --mode research --lang zh --run RUN_ID
python3 -m unittest discover -s tests
```

- 采集使用目标项目下的 `.alphadiff/research-plan.json`。样例含手工摘录，方便离线验证。真实检索通常省略 `excerpt`，脚本才会访问该 URL。返回码 1 表示来源有缺口，检查快照后再判断。
- 研究者依据本次快照写出 `.alphadiff/issue.json`。构建器核对本轮编号、引文所属产品、原文匹配、跨产品对照和历史重复。它无法自动判断一段话是否足以证明结论，也无法确认厂商的宣传效果。
- 报告默认在目标项目的 `alphadiff-report.html`。快照与已校验稿件分别存放在 `.alphadiff/research/runs/` 和 `issues/`。下次调用时会参考历史，无后台定时任务。只发送经审阅的公开 URL 和通用搜索词，确保目标项目忽略本地研究数据，分享前检查敏感信息。
- 旧版仍支持 [v0.5 构想报告](docs/inspiration.md)、[v0.4 工程复核](docs/decision-review.md) 和 `--legacy`。省略模式与草稿时按最新一次采集选择，不会把旧结论套在新材料上。

[Apache License 2.0](LICENSE)
