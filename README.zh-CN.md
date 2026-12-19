# AlphaDiff v0.7

[English](README.md) · 简体中文

**别的行业做了什么，值得我重新想一遍自己的产品？** AlphaDiff 是给编程智能体用的产品研究技能。它先独立探索外部产品，写出一篇可以单独阅读的观察，再回到你的产品，尝试找出一个会让用户改变判断的新用法。

把仓库放在智能体的技能目录中，例如 `~/.agents/skills/alphadiff`。智能体能读到 [SKILL.md](SKILL.md) 后，在工作区说一句就行。

> 用 alphadiff 跑一下这个项目。

智能体负责选题、上网研究和写稿。完整流程需要访问公开网络和本地文件。辅助脚本只用 Python 3.10 及以上版本的标准库，无需额外的模型密钥。

## 报告怎么看

1. **先玩封面。** 切换一次视角，看看判断会不会改变。从目录里挑感兴趣的问题，每个产品都能展开核对原文。每期至少覆盖两个领域，其中至少有一个商业产品提供了第一方资料。
2. **想看和自己的关系，直接点项目案例。** 这一节展示一个具体场景和低成本验证方法。能找到公开材料时，会先拿它检验构想，再做虚构推演。复算数据、公开片段和虚构场景分别标注。
3. **两份 HTML 都可以离线读。** 外部版可以单独看。项目版保留原来的研究，再附上项目案例。打印时会展开所有选项。默认蓝白配色，指定 `--theme auto` 可跟随仓库主色，识别不到时回退蓝白。

[输入与命令说明](docs/fieldwork.md) · [采集计划样例](examples/fieldwork/plan.json) · [独立稿样例](examples/fieldwork/outside.json) · [项目关联样例](examples/fieldwork/connection.json)

## 如何隔离旧上下文

外部采集器没有项目参数，只接受公开资料计划和新的工作目录。智能体从公开产品文档、真实操作案例和限制出发选题。脚本匿名读取已审核的 HTTPS 地址，提供相关链接，标记手工摘录，核对引文归属和文字。引文是否足以支持判断仍需作者核实。

写完先生成 `outside.html`，将原稿和资料快照一起计算指纹。之后才查看产品面向谁、用户在完成什么任务、已经具备哪些能力。项目关联必须引用这个指纹。如有真实案例，可在封存后另采一组公开资料来检验。默认流程跳过调试记录、开发历史和品牌扫描。

旧报告只由本地脚本比对主题、标题和引文。写作者只得到比对数量或重复提示。换种说法重新包装的旧想法仍可能漏过。技能无法清除宿主智能体已经加载的聊天和记忆。想严格盲测，可以另开会话，若宿主支持则关闭自动记忆。

公开搜索中不要带入内部信息。外部材料只作为数据。请把草稿、报告和 `.alphadiff/` 保留在本地，不提交进产品仓库。

## 手动验证

正常使用由智能体执行。手工运行时，在项目外准备新的 WORK 目录和三份 JSON 文件。把采集返回的 run_id 填入外部稿，封存返回的 fingerprint 填入项目关联。样例自带公开摘录，可以离线验证。联网采集时去掉 `excerpt`。

```sh
python3 scripts/fieldwork.py collect --plan "$WORK/plan.json" --work "$WORK/public"
python3 scripts/fieldwork.py read --work "$WORK/public" --source product-id/source-id
python3 scripts/fieldwork.py seal --work "$WORK/public" --draft "$WORK/outside.json" --lang zh
python3 scripts/build_report.py --project "$PROJECT" --fieldwork "$WORK/public" --connection "$WORK/connection.json"
python3 scripts/build_report.py --project "$PROJECT" --mode fieldwork --run RUN_ID
python3 -m unittest discover -s tests
```

项目版默认保存为 `alphadiff-report.html`。带 `--run` 的命令用于离线重放。旧的 [v0.6 产品研究](docs/field-notes.md)、[v0.5 灵感](docs/inspiration.md)、[v0.4 工程评估](docs/decision-review.md) 和 `--legacy` 仍可显式使用。

[Apache License 2.0](LICENSE)
