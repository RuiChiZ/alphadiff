<div align="center">

![alphadiff — 面向 AI 编程代理的 Git 原生立项与竞品雷达 Skill](assets/banner.svg)

# alphadiff

**面向 AI 编程代理的 Git 原生立项调研与竞品雷达 Skill —— 内置中英双语交互工作台，原生兼容 GitHub + Gitee。**

*Markdown 用来给 Git 做版本控制，真正的产品决策应该在交互式工作台里完成。*

<p>
  <a href="README.md">English</a> · <strong>简体中文</strong>
</p>

<p>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache--2.0-34D399?style=for-the-badge" alt="License: Apache-2.0"></a>
  <a href="SKILL.md"><img src="https://img.shields.io/badge/Agent_Skill-SKILL.md-38BDF8?style=for-the-badge" alt="Agent Skill Spec"></a>
  <img src="https://img.shields.io/badge/双平台-GitHub_%2B_Gitee-F43F5E?style=for-the-badge" alt="GitHub and Gitee Support">
  <img src="https://img.shields.io/badge/交互界面-双模工作台_(EN%2F中文)-A78BFA?style=for-the-badge" alt="Dual-Mode Interactive UI">
  <img src="https://img.shields.io/badge/零依赖-Python_Stdlib-64748B?style=for-the-badge" alt="Zero Dependencies">
</p>

<p>
  <a href="#为什么需要-alphadiff">核心对比</a> ·
  <a href="#双模交互工作台支持中英切换">交互工作台</a> ·
  <a href="#github--gitee-双平台信号引擎">GitHub + Gitee 引擎</a> ·
  <a href="#工作流架构">架构图</a> ·
  <a href="#30-秒快速上手">快速上手</a> ·
  <a href="#roadmap">路线图</a>
</p>

</div>

---

## 为什么需要 `alphadiff`？

让 AI 在聊天框里吐出 800 行纯 Markdown 调研报告根本没法高效做决策；更糟的是，大多数 Agent 在搞清楚你的边界之前就会满网搜 SEO 软文、编造竞品功能。

| 常规 AI 调研提示词 | `alphadiff` v0.2 |
| :--- | :--- |
| 聊天框里刷屏纯 Markdown 文本墙 | **双模交互工作台（支持 EN / 中文一键切换）** —— 可视化立项 Gate 表单、三栏 Spec 看板、GitHub/Gitee 雷达流，一键点选 **`Copy` / `Counter` / `Ignore`** |
| 只懂 GitHub（或靠搜索瞎猜） | **GitHub + Gitee 原生双源引擎** —— 零依赖 Python 脚本直连 **GitHub REST API** 与 **Gitee OpenAPI v5**，精准拉取 commits、依赖文件变化、高活 Issues/PRs、Releases 与 HN 讨论 |
| 没锁定范围就乱搜官网营销页 | **Gate-First 强收敛** —— 最多 4 个高杠杆问题；确认并写入 `01_brief.md` 前**严禁搜索** |
| 拍脑袋堆砌无来源需求清单 | **出处锁定 Spec** —— 强制分为 **`Must-Have`** / **`Differentiators`** / **`Anti-Patterns`** 三栏，每条必附可验证链接 |
| 立项完即过期，复盘全是重复噪音 | **Git 式语义 Diff** —— `alphadiff update` 只抓 `last_checked` 之后的增量，过滤 lint/chore 噪音，输出 `diffs/diff_YYYYMMDD.md` |

---

## 双模交互工作台（支持中英切换）

`alphadiff` 保留 Markdown & YAML 作为 **Git 原生存储源**，同时提供零依赖双模前端工作台（`templates/ui_app.html`），顶部内置 **EN / 中文** 实时切换器：

| 运行模式 | 启动方式 | 核心体验 |
| :--- | :--- | :--- |
| **Live 双向回写模式** *（推荐）* | `python scripts/serve.py --project ./flagship`（自动打开 `http://127.0.0.1:4173`） | 表单直接锁定写入 `01_brief.md` · 页面增删 **GitHub / Gitee** 仓库 · 点击 **↻ 同步 GitHub & Gitee** 实时拉取信号 · 点击 **`+ Copy` / `~ Counter` / `- Ignore`** 直接写回 `diffs/` 和 `03_product_spec.md`，零复制粘贴 |
| **Static 离线静态模式** *（免起服务）* | `python scripts/build_ui.py --project ./flagship` → 直接打开 `alphadiff-ui.html` | 浏览器或 WorkBuddy 预览直接打开完整 4 标签页看板（筛选、搜索、Spec 看板、Diff 时间轴）· 离线点选决策后一键 **📋 复制决策给 Agent** |

### 4 大核心视图
1. **`01 · 立项收敛 Gate`** —— Phase 1 交互表单与 Gate 锁定开关（读写 `01_brief.md`）。
2. **`02 · 竞品雷达与分诊`** —— KPI 概览、**GitHub** & **Gitee** 监控卡片、按平台/信号类型筛选、一键 `Copy / Counter / Ignore` 决策并自动晋升 Spec。
3. **`03 · 产品 Spec 看板`** —— 三栏看板（**Must-Have 必做基线** · **Differentiators 差异化** · **Anti-Patterns 反模式**），支持检索、点击核验出处和快捷新增。
4. **`04 · 周期语义 Diff`** —— 切换历次 `diffs/diff_YYYYMMDD.md` 报告，按动作建议筛选复盘。

---

## GitHub + Gitee 双平台信号引擎

国内研发团队和全球开源生态经常同时横跨 **Gitee** 与 **GitHub**。`scripts/fetch_signals.py` 纯 Python 标准库原生双兼容：

```yaml
targets:
  - name: "global-benchmark"
    platform: "github"                      # 调用 GitHub REST API v3
    repo: "org-a/competitor-a"
    url: "https://github.com/org-a/competitor-a"
    last_checked: "2026-11-15"

  - name: "domestic-benchmark"
    platform: "gitee"                       # 调用 Gitee OpenAPI v5
    repo: "org-b/competitor-b"
    url: "https://gitee.com/org-b/competitor-b"
    last_checked: "2026-11-15"
```

- **自动识别平台**：即使省略 `platform`，包含 `gitee.com` 的链接也会自动路由至 Gitee OpenAPI v5。
- **抓取的高信噪比工程信号**：
  - `last_checked` 之后的有效 commits（内置噪音过滤：自动剔除 `chore:` / `ci:` / `docs:` / `lint:` / merge / 依赖小版本 bump）
  - 核心依赖清单变动（`package.json`、`pyproject.toml`、`Cargo.toml`、`go.mod`、`requirements.txt`、`pom.xml`）
  - 高讨论度 Open Issues 与 Pull Requests
  - 版本 Releases 与更新摘要
  - Hacker News 社区讨论（Algolia API）
- **Token 配置（公开仓库可不配；私有仓库或高频抓取按需设置）**：
  ```powershell
  # GitHub（若本机已登录 gh CLI 会自动复用）
  $env:GITHUB_TOKEN="ghp_..."

  # Gitee 私人令牌
  $env:GITEE_TOKEN="你的_Gitee_Token"
  ```

---

## 工作流架构

```mermaid
flowchart LR
    subgraph A["Mode A · 0-to-1 立项调研"]
        direction TB
        P1["Phase 1: 强收敛 Gate\n交互表单或 ≤4 问题\n（确认前严禁搜索）"] --> B["01_brief.md\n（已锁定）"]
        B --> P2["Phase 2: 双平台信号猎取\nscripts/fetch_signals.py\nGitHub API + Gitee API v5 + HN"]
        P2 --> R["02_references.md\n+ watchlist.yaml"]
        R --> P3["Phase 3: 产品点提炼\nMust-Have · Differentiators · Anti-Patterns"]
        P3 --> S["03_product_spec.md"]
    end

    subgraph UI["双模交互工作台（EN / 中文）"]
        direction TB
        LIVE["serve.py (localhost:4173)\n实时同步与点击直接回写"]
        STAT["build_ui.py → alphadiff-ui.html\n离线预览与一键复制指令"]
    end

    subgraph BMode["Mode B · alphadiff update"]
        direction TB
        U["增量拉取\n仅抓 last_checked 之后变化"] --> F["噪音过滤\n剔除 chore / lint / merge"]
        F --> OUT["diffs/diff_YYYYMMDD.md\nCopy · Counter · Ignore"]
        OUT --> CUR["自动推进 watchlist.yaml\n的 last_checked 游标"]
    end

    S --> UI
    B -.-> U
    R -.-> U
    OUT --> UI
    LIVE -.->|"一键分诊与 Gate 锁定"| S
```

---

## 30 秒快速上手

### 1. 导入 Skill 到你的 AI 编程工具

#### WorkBuddy
1. 打开 **WorkBuddy** → **Skills** → **从 GitHub 导入**（或你的 Gitee 镜像地址）。
2. 粘贴 `https://github.com/ZyxxyzLeo/alphadiff` 并确认导入。

#### Claude Code / Cursor / Antigravity
```bash
# Claude Code（全局生效）
git clone https://github.com/ZyxxyzLeo/alphadiff.git ~/.claude/skills/alphadiff

# Cursor（全局生效）
git clone https://github.com/ZyxxyzLeo/alphadiff.git ~/.cursor/skills/alphadiff

# Antigravity / 通用 Agent Skills 目录
git clone https://github.com/ZyxxyzLeo/alphadiff.git .agents/skills/alphadiff
```

### 2. 在你的目标项目目录（例如 `flagship/`）里使用

```powershell
# 方式 1：启动 Live 交互工作台（自动打开浏览器，支持中英切换、双平台同步与直接回写）
python /path/to/alphadiff/scripts/serve.py --project ./flagship

# 方式 2：抓取双平台信号并生成离线单文件 HTML 看板
python /path/to/alphadiff/scripts/fetch_signals.py --project ./flagship
python /path/to/alphadiff/scripts/build_ui.py --project ./flagship
```

或者直接在 WorkBuddy / Claude Code / Cursor 里对话触发：

```text
# 首次 0-to-1 立项
用 alphadiff 帮我做 flagship 项目的 0-to-1 立项调研，并打开交互工作台。

# 每周竞品增量 Diff
alphadiff update
```

---

## Roadmap

- [x] Gate-First 0-to-1 立项（`Mode A`）与周期增量语义 Diff（`Mode B`）
- [x] **GitHub + Gitee 原生双源抓取引擎**（零依赖 Python 标准库）
- [x] **双模交互工作台**（Live 本地双向回写 + 离线静态 HTML + **EN / 中文**切换）
- [ ] GitLab / 自建 Gitea 适配器
- [ ] GitHub Actions & Gitee Go 定时每周自动提 Diff PR 模板
- [ ] 社区精选 `watchlist.yaml` 行业预设包（AI Agents / DevTools / Local-First）

---

## 开源协议

本项目基于 [Apache License 2.0](LICENSE) 开源。

<div align="center">
  <br />
  <sub>如果 <code>alphadiff</code> 帮你告别了 Markdown 文本墙、少走了立项弯路，欢迎顺手点一个 ⭐。</sub>
</div>
