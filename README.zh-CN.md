<div align="center">

![alphadiff — 面向 AI 编程代理的 PM 级立项调研与深度竞品情报 Skill](assets/banner.svg)

# alphadiff

**面向 AI 编程代理的 PM 级立项调研与深度代码 X 光 Skill —— GitHub + Gitee 双平台、反废话硬约束、免起服务的出版物级单文件 HTML 情报简报。**

*Markdown 留给 Git 做版本控制，真正的产品评审需要一份 PM 愿意打开、愿意转发的深度简报。*

<p>
  <a href="README.md">English</a> · <strong>简体中文</strong>
</p>

<p>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache--2.0-34D399?style=for-the-badge" alt="License: Apache-2.0"></a>
  <a href="SKILL.md"><img src="https://img.shields.io/badge/Agent_Skill-SKILL.md-38BDF8?style=for-the-badge" alt="Agent Skill Spec"></a>
  <img src="https://img.shields.io/badge/双平台-GitHub_%2B_Gitee-F43F5E?style=for-the-badge" alt="GitHub and Gitee Support">
  <img src="https://img.shields.io/badge/交付物-出版物级_HTML_简报_(EN%2F中文)-A78BFA?style=for-the-badge" alt="Editorial HTML Report">
  <img src="https://img.shields.io/badge/零依赖-Python_Stdlib-64748B?style=for-the-badge" alt="Zero Dependencies">
</p>

<p>
  <a href="#为什么需要-alphadiff-v03">为什么是 v0.3</a> ·
  <a href="#出版物级-html-简报零服务直接打开">HTML 简报体验</a> ·
  <a href="#深度仓库-x-光github--gitee-双平台">深度 X 光引擎</a> ·
  <a href="#工作流架构">架构图</a> ·
  <a href="#30-秒快速上手">快速上手</a> ·
  <a href="#roadmap">路线图</a>
</p>

</div>

---

## 为什么需要 `alphadiff` v0.3？

普通 AI 竞品调研有两大硬伤：**内容像“正确的废话”**，以及**交付是一坨没人看得下去的 Markdown 文本墙（或简陋的黑底后台表）**。

| 常规 AI 调研提示词 | `alphadiff` v0.3 |
| :--- | :--- |
| 脱离你们自己的代码现状，在真空里瞎分析竞品 | **先扫本项目现状** —— 先读你自己的项目（`README`、目录树、真实依赖），让每条结论都精准锚定“我们当前到底差在哪” |
| 只看官网营销页或一行 commit 标题 | **深度仓库 X 光（GitHub + Gitee 双支持）** —— 直接扒竞品的 **README 原文、顶层目录树、真实依赖清单、高赞 Issue 正文与评论区原话、Release 全文与 HN 讨论** |
| 满篇空洞套话（“优化用户体验 / 提升性能 / 完善生态”） | **反废话硬规矩** —— 强制输出具体能力对打矩阵、原汁原味的**用户吐槽原话墙**、以及带优先级（`P0–P2`）和工作量（`S/M/L`）的 **`Copy / Counter / Avoid`** 行动卡 |
| 甩 800 行纯 Markdown，或者还得手动起本地服务才能看 | **出版物级单文件 HTML 简报（`alphadiff-report.html`）** —— 默认暖白纸感浅色阅读排版（支持亮/暗切换 + **EN/中文**切换）、干净引用徽章、可勾选迭代清单、支持 **一键打印/导出 PDF** |

---

## 出版物级 HTML 简报（零服务，直接打开）

Agent 跑完 0-to-1 立项或每周 `alphadiff update` 后，直接编译并弹出单文件 **`alphadiff-report.html`**（无需起服务、无需 `npm install`、不再把结论藏进 Tab）：

1. **01 · 30 秒执行摘要** —— 一句话敢下判断的核心结论 + 3 张战略卡（**最大切入机会** / **最大竞争威胁** / **头号避坑警告**）。
2. **02 · 能力对打矩阵（本项目 vs 竞品）** —— 具体产品能力逐项实测对比（`领先 / 齐平 / 部分支持 / 缺失 / 竞品重灾区`），支持一键筛选 **“仅看差距与竞品痛点”**。
3. **03 · 真实用户原话痛点墙（Voice of Customer）** —— 直接摘录 GitHub/Gitee 高赞 Issue 评论区与 HN 原话（带 👍 点赞数、干净的 `Issue #142 ↗` 引用徽章、以及“对我们的启示”）。
4. **04 · 架构与技术栈 X 光拆解** —— 直接从真实依赖清单（`package.json`、`pyproject.toml`、`go.mod`、`Cargo.toml`、`pom.xml`）提取技术栈标签，拆解近 90 天工程押注与架构短板。
5. **05 · 可执行迭代决策清单（`Copy` · `Counter` · `Avoid`）** —— 直接勾选要纳入本迭代的决策，底部点击 **📋 复制本迭代指令给 Agent** 一键丢回 WorkBuddy / Claude Code / Cursor 执行。
6. **开会即投屏、随时可转发** —— 内置 **EN / 中文** 实时切换、**☀️ / 🌙** 亮暗主题、以及专为打印优化的 `@media print` 样式（`🖨 导出 PDF`）。

---

## 深度仓库 X 光（GitHub + Gitee 双平台）

`scripts/fetch_signals.py` 100% 基于 Python 3 标准库（零第三方依赖），原生一等支持 **GitHub REST API v3** 与 **Gitee OpenAPI v5**：

```yaml
targets:
  - name: "global-benchmark"
    platform: "github"                      # GitHub REST API v3
    repo: "org-a/competitor-a"
    url: "https://github.com/org-a/competitor-a"
    last_checked: "2026-11-15"

  - name: "domestic-benchmark"
    platform: "gitee"                       # Gitee OpenAPI v5
    repo: "org-b/competitor-b"
    url: "https://gitee.com/org-b/competitor-b"
    last_checked: "2026-11-15"
```

- **自动识别平台**：含 `gitee.com` 的地址自动路由至 Gitee OpenAPI v5。
- **可选 Token 配置**（公开仓库免配即可拉取；私有仓库或高频拉取按需设置）：
  ```powershell
  $env:GITHUB_TOKEN="ghp_..."     # 若本机已登录 gh CLI 会自动复用
  $env:GITEE_TOKEN="你的_Gitee_Token"
  ```

---

## 工作流架构

```mermaid
flowchart LR
    subgraph P1["Phase 1 · 结合现状的收敛 Gate（离线）"]
        L["先扫本项目现状\n(--scan-local-only)"] --> G["≤ 4 个高杠杆选择题\n锁定 01_brief.md"]
    end

    subgraph P2["Phase 2 · 深度仓库 X 光"]
        X["scripts/fetch_signals.py\nGitHub API + Gitee API v5 + HN"] --> E["README · 目录树 · 真实依赖\nIssue 正文与热门评论 · Release 全文"]
    end

    subgraph P3["Phase 3 · 反废话提炼与简报交付"]
        S["Git 原生底稿\n02_references · 03_product_spec · diffs/"] --> R["scripts/build_report.py --open\nalphadiff-report.html（免起服务）"]
    end

    G --> X
    E --> S
```

---

## 30 秒快速上手

### 1. 导入 Skill 到你的 AI 编程代理

#### WorkBuddy
1. 打开 **WorkBuddy** → **Skills** → **从 GitHub 导入**（或你的 Gitee 镜像）。
2. 粘贴 `https://github.com/RuiChiZ/alphadiff` 并确认导入。

#### Claude Code / Cursor / Antigravity
```bash
# Claude Code
git clone https://github.com/RuiChiZ/alphadiff.git ~/.claude/skills/alphadiff

# Cursor
git clone https://github.com/RuiChiZ/alphadiff.git ~/.cursor/skills/alphadiff

# Antigravity / 通用 Agent Skills 目录
git clone https://github.com/RuiChiZ/alphadiff.git .agents/skills/alphadiff
```

### 2. 在目标项目目录（如 `flagship/`）直接触发

```text
# Mode A — 0-to-1 立项与深度竞品情报简报
使用 alphadiff skill 帮我做 flagship 的立项与竞品深度分析，产出可评审的 HTML 简报。

# Mode B — 每周增量语义 Diff
alphadiff update
```

### 3. 命令行直接调用（可选）

```powershell
# 离线扫描本项目现状
python /path/to/alphadiff/scripts/fetch_signals.py --project ./flagship --scan-local-only

# 拉取 watchlist.yaml 中的 GitHub + Gitee 深度 X 光数据
python /path/to/alphadiff/scripts/fetch_signals.py --project ./flagship

# 编译并自动在浏览器打开出版物级单文件简报
python /path/to/alphadiff/scripts/build_report.py --project ./flagship --open
```

---

## Roadmap

- [x] 先扫本项目现状的 Phase 1 Gate 与周期 `alphadiff update`
- [x] **GitHub + Gitee 深度仓库 X 光**（README、目录树、真实依赖、Issue 正文/评论、Release 全文、HN）
- [x] **反废话硬规矩** + **出版物级单文件 HTML 简报**（暖白纸感浅色排版、暗色切换、EN/中文切换、PDF 导出、勾选复制迭代指令）
- [ ] GitLab 与自建 Gitea 适配器
- [ ] GitHub Actions & Gitee Go 每周自动提简报 PR 模板

---

## 开源协议

基于 [Apache License 2.0](LICENSE) 开源。
