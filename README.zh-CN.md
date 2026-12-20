# AlphaDiff v0.9

[English](README.md) · 简体中文

**先把产品理解对，再去找值得研究的同行。** AlphaDiff 是给编程智能体用的产品研究技能。智能体主动拆解产品、寻找案例、读实现和提出建议，你在每个可能改变方向的节点把关。

把仓库放到智能体的技能目录，例如 `~/.agents/skills/alphadiff`。确认它能读到 [SKILL.md](SKILL.md) 后，在目标工作区说一句就行。

> 用 alphadiff 跑一下这个项目。

## 每轮只做一件事

| 轮次 | 交付内容 | 你可以决定 |
| --- | --- | --- |
| 01 产品理解 | 谁遇到什么问题、怎样完成工作、哪些是推断、还有什么解释 | 纠正用户、流程、完成标准和定位 |
| 02 研究地图 | 按用户任务寻找 GitHub 开源同行和相邻工具，必要时补充商业产品 | 重点看什么、排除什么 |
| 03 项目深读 | 实际操作路径、与现有能力的交集、设计代价、固定版本的证据 | 核对判断，排除案例或继续深挖 |
| 04 产品决策 | 改变哪一步、为什么值得做、反对理由、实验和放弃条件 | 采纳、否决、收藏或再研究 |

第一轮只看本地材料。每轮生成独立的离线 HTML，然后停下。可以在聊天里直接纠正，也可以在页面标记后生成回复，复制或下载后发回对话。修改后需要重新确认。脚本检查轮次和版本，宿主智能体负责确认反馈来自用户。页面不会自动发送内容。

## 离线试用第一轮

在本仓库下用虚构样例试跑。辅助脚本使用 Python 3.10 及以上版本标准库，产品理解和写作由宿主智能体完成。

```sh
PROJECT=$(mktemp -d)
python3 scripts/hitl.py product --project "$PROJECT" --input examples/hitl/product.json --overview examples/hitl/overview.md --lang en
python3 scripts/hitl.py status --project "$PROJECT"
python3 -m unittest discover -s tests
```

默认蓝白配色，`--theme auto` 可采用项目主色，识别失败回退到默认。工作文件、反馈、报告和 `.alphadiff/` 应保存在本地。下一次可以沿用确认过的产品资料和修正，未选择的定位假设不会自动变成事实。旧报告只供本地查重。宿主记忆由宿主管理。代码和说明只能证明有限的产品行为，真实需求需要另行核对。

[命令与输入格式](docs/hitl.md) · [v0.8 单轮研究](docs/strategy.md) · [v0.7 独立观察](docs/fieldwork-v07.md) · [v0.6 产品研究](docs/field-notes.md) · [v0.5 灵感](docs/inspiration.md) · [v0.4 评审](docs/decision-review.md)

[Apache 2.0 许可证](LICENSE)
