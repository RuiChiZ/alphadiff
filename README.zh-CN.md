# AlphaDiff

**自己的项目哪里得马上修？竞品的新功能，哪些可以先跳过？**

[English](README.md) · [离线体验](#离线体验) · [安装技能](#在自己的项目里用) · [报告格式](docs/report.md) · [参与贡献](CONTRIBUTING.md)

AlphaDiff 让编程助手沿着用户的实际操作读**你的代码**。流程跑不通，就给出复现步骤、文件行号和验收方法。拿不准要不要跟进一个新功能，就对照竞品证据，挑一个小实验或暂缓。你可以记下决定和实际结果，下次接着判断。

[![AlphaDiff 中文简报，首屏展示一个两小时实验和两个暂缓方向](assets/brief-zh.png)](#离线体验)

## 离线体验

[下载预览版 ZIP](https://github.com/RuiChiZ/alphadiff/archive/refs/heads/refine/first-brief.zip)，或用下面的命令克隆预览分支。本页使用 [PR #1](https://github.com/RuiChiZ/alphadiff/pull/1) 中的版本，合并后可省去 `--branch refine/first-brief`。

需要 Git 和 Python 3.10 以上版本。下载后可以离线体验，无需助手、密钥或额外依赖。

```sh
git clone --branch refine/first-brief https://github.com/RuiChiZ/alphadiff.git
cd alphadiff
python scripts/serve.py --demo
```

切到中文，在建议旁点「记录决策」，检查预填内容，保存后点「填写复盘」。可以马上填一次模拟结果。演示使用临时项目，按 Ctrl+C 停止服务后清空演示记录。

只想看单文件简报，可以运行 `python scripts/build_report.py --demo --strict --open`，或者进入 [sample-report.html](examples/sample-report.html)，点 **Download raw file** 下载后用浏览器打开。复制任务不会自动执行。

### 为什么这个案例值得看

[Spec Kit #3478](https://github.com/github/spec-kit/issues/3478) 有人希望在写需求之前留出思考空间。单看这条反馈，很容易认为机会来了。但翻到[该版本的使用指南](https://github.com/github/spec-kit/blob/425e9b14305d3e19547f36b9371c849c96fe6a74/README.md#idea-assessment)，会发现它已经提供了评估想法、决定是否继续、交给下一步写需求的流程。

再看 AlphaDiff v0.3，读者想把建议交给助手，还得翻过四节、勾选卡片。于是这次先花两小时，把复制按钮放在结论旁边，再看三位开发者里有没有两位能在一分钟内把带来源的任务交给助手。这是**拟定的验收目标**，还没有实测结果。

## 在自己的项目里用

选择你的编程助手支持的一种安装方式。

```sh
# 在项目根目录安装，适用于支持 .agents/skills 的客户端
git clone --branch refine/first-brief https://github.com/RuiChiZ/alphadiff.git .agents/skills/alphadiff

# 或安装到 Claude Code 的个人技能目录
git clone --branch refine/first-brief https://github.com/RuiChiZ/alphadiff.git ~/.claude/skills/alphadiff

# 或安装到 Cursor 的个人技能目录
git clone --branch refine/first-brief https://github.com/RuiChiZ/alphadiff.git ~/.cursor/skills/alphadiff
```

若客户端只能导入默认分支，请在支持本地技能时使用解压后的预览版。在你想改进的项目里新开会话。

**已有流程跑不通**，可以直接给助手这个任务。

> 用 AlphaDiff 从空目录按 README 走一遍，从克隆到看到第一个有用的结果。把这条路径上能复现的阻碍都修掉，给出文件、行号和修改前后的验证结果。克隆后离线操作。

这条路径不用配竞品清单。助手负责复现问题，脚本核对引用的源文件行。[看看 AlphaDiff 自己在第一次运行时踩了什么坑](docs/first-run.md)。

**还在纠结产品方向**，可以这样问。

> 用 AlphaDiff 帮我看看第一次使用的体验。我只有两小时，不加新后端。先读我们的代码，找一个相关的 GitHub 或 Gitee 项目对照。给一个值得试的改动，告诉我什么先不做、看到什么结果就该停。

下次直接对助手说 **`alphadiff update`**，顺手告诉它上次实验的结果。它会对比上次成功采集的快照和决策记录。一条挂了几个月的热门 Issue 再次出现，不代表这周发生了新变化。

| 步骤 | 产物 |
| --- | --- |
| 对已知问题，助手逐项复现并验证修复 | [本地修复简报](docs/report.md#local-fixes)和修复前后的实测结果 |
| 助手先读本地仓库，确认用户、时间预算和范围 | `01_brief.md` |
| Python 采样 GitHub 或 Gitee 的发布、提交、Issue、评论、README 和依赖 | `.alphadiff/latest_signals.json` 和上次采集的差异 |
| 助手对照代码和证据，建议试一件事或暂缓 | `02_references.md`、`03_product_spec.md`、`diffs/` 和 `.alphadiff/report_data.json` |
| 脚本核对引用并排版 | `alphadiff-report.html`，支持中英文、深色模式、打印 PDF 和复制任务 |

## 决策记忆

在需要做取舍时，直接告诉助手。

> 帮我记下这个决定。先做手动同步，自动上传会消耗移动流量。如果有两次独立的编辑丢失反馈，再考虑后台同步。两周后复盘，看看三位试用者能不能在没有指导的情况下完成同步。

下一次运行 `alphadiff update` 时，助手会先查相关记录，看看当初暂缓的理由是否还成立。复盘时可以选择继续、调整、完成或停止，原始决定和预期会保留。从 AlphaDiff 目录运行，先把 `PROJECT` 换成实际项目路径，再选需要的命令。

```sh
PROJECT=/path/to/your/project
python scripts/serve.py --project "$PROJECT" --memory
python scripts/memory.py --project "$PROJECT" list --due
# 助手写好 .alphadiff/report_data.json 后，可以从简报直接记录任务
python scripts/serve.py --project "$PROJECT" --report
```

记录保存在本机项目的 `.alphadiff/decisions/`，默认不随 Git 或普通简报分享。打开页面或运行命令时检查到期情况，不会在后台发送通知。详见[命令示例、隐私和备份](docs/decision-memory.md)。

## 单独运行脚本

从 AlphaDiff 目录运行，把 `PROJECT` 换成你的项目路径。在目标项目里按[示例](watchlist.yaml)写好要对比的仓库。脚本只依赖 Python 标准库。产品判断由助手或你自己写。

```sh
PROJECT=/path/to/your/project
python scripts/fetch_signals.py --project "$PROJECT" --scan-local-only
# 核对 "$PROJECT/watchlist.yaml" 的目标后再联网
python scripts/fetch_signals.py --project "$PROJECT"
python scripts/build_report.py --project "$PROJECT" --open
```

还没有写报告数据时，最后一条命令会生成资料快照。写好后加 `--strict` 可以检查链接是否存在于快照、原话是否逐字匹配相应摘录。推论是否合理还得自己判断。详见[报告格式和采样范围](docs/report.md)。

**用于工作项目时**，请将 `.alphadiff/` 排除在版本控制之外，分享前检查 HTML。扫描本地项目不会联网，在线采集会访问配置的代码托管平台。公开仓库可尝试免密钥访问。只有显式加 `--hn` 才会把目标名称发给 Algolia 搜索 Hacker News。另请留意编程助手自身的数据设置。

[助手工作流程](SKILL.md) · [参与贡献](CONTRIBUTING.md) · [Apache-2.0](LICENSE)
