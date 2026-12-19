# alphadiff v0.4

[English](README.md) · 简体中文

**下一版该做什么？上次的判断还成立吗？** alphadiff 是给开源维护者和小团队用的编程 Agent 技能。它把同类项目的变化与本地实现放在一起，最多交付三项有证据、反证和验收条件的判断。没有新证据就不重复推荐。

[首轮真实报告](examples/sample-report.html) · [同窗口复跑](examples/repeat-report.html) · [Agent 提交的判断](examples/review.zh.json)

下载 HTML 后可离线阅读或打印。示例用 alphadiff 自己的代码对照 Spec Kit 和 repo-intel。首轮观察 44 条记录，撤回 1 项判断、修订 1 项。复跑 44 条全部相同。两轮只使用 GitHub。

## 验证报告配色

下载并打开[首轮 HTML](examples/sample-report.html)，默认使用 Optiver 风格的蓝白配色。勾选页头的“跟随仓库”可切换到深色版，alphadiff 的横幅会提供薄荷绿 `#34d399`。取消勾选即可切回。打印保留浅色。

完成一次采集后，用下面两条命令分别生成默认版和自动版，无需再次联网。

```sh
python3 scripts/build_report.py --project . --lang zh --out alphadiff-report.blue.html
python3 scripts/build_report.py --project . --lang zh --theme auto --out alphadiff-report.auto.html
```

自动模式仅检查 `--project` 目录内的常用路径，依次尝试 Web 应用清单的 `theme_color`、HTML 的 `theme-color`、CSS 品牌变量和 SVG 标志或横幅。识别十六进制颜色及逗号分隔的整数 RGB 值，忽略接近灰色的颜色。深色主色会在链接和标题上提亮。未识别时输出 `fallback to optiver` 并隐藏开关。只有位图、动态样式或非标准路径时可能回退。离线验证可运行 `python3 -m unittest tests.test_theme -v`。

## 用编程 Agent 运行

将仓库放到支持 Agent Skills 的目录，例如 `~/.agents/skills/alphadiff`。在自己的项目里说：

> 使用 alphadiff 复核我们下一版是否值得做离线模式。我们之前认为同类工具都要联网。先找能推翻它的证据，核对我们的启动代码，给出最小验证动作和验收条件。

以后运行“alphadiff update”，让 Agent 对照前次记录。已有项目无需先填立项问卷。具体流程见 [SKILL.md](SKILL.md)。

## 用命令行运行

Python 3.10+，只用标准库。无需服务或单独的模型密钥。在目标项目根目录放 `watchlist.yaml`，也可以先在此仓库试跑。

```yaml
project:
  name: "my-tool"
targets:
  - name: "Spec Kit"
    platform: "github"
    repo: "github/spec-kit"
    issues: "3478,4156"
```

```sh
python3 scripts/fetch_signals.py --project . --scan-local-only
python3 scripts/fetch_signals.py --project . --no-hn
python3 scripts/build_report.py --project . --lang zh
```

首次建立基线。命令行直接生成的是证据和变化清单。**产品判断由 Agent 或人撰写**，脚本只验证可核对的字段。请在下一次采集之前，按[示例 JSON](examples/review.zh.json)和 [SKILL.md](SKILL.md) 编写本轮判断，使用本次的 `run_id`、真实引文与代码锚点。

```sh
python3 scripts/build_report.py --project . --lang zh --review .alphadiff/draft.json
# 下一轮，按成功来源更新 watchlist.yaml 的日期
python3 scripts/fetch_signals.py --project . --no-hn --update-cursor
python3 scripts/build_report.py --project . --lang zh
python3 -m unittest discover -s tests -v
```

- 输出为 `alphadiff-report.html`。本地 `.alphadiff/runs/` 保存快照，`reviews/` 保存经过检查的判断。使用 `--run <run_id>` 重建历史报告时会重新核验当前代码锚点。保留这些文件才能跨机器复用历史。分享前检查是否包含私有项目内容。
- 每条判断至少引用一条基线、首次观察或变化的记录。脚本检查来源可用、引文原文、证据两面、置信度、仓库内唯一定位和验收项，无法验证因果关系或市场需求。反证缺失只能标为低置信度待核实，并记录检索范围。原引文所在记录变化时，`recheck` 会提示复核。
- 退出码 1 表示部分或全部来源失败，查看各来源的 `status` 和 `last_success`。失败不会推进该来源的日期。跳过 HN 和查无结果分别显示为 skipped 和 ok。首次升级从新基线开始，旧版报告可用 `--legacy` 渲染。
- `--since YYYY-MM-DD` 控制提交和 HN 的起点，默认回看 90 天。默认采样最近 25 条提交。指定 `--update-cursor` 后按页拉取，达到 10 页上限时报错并保留该来源游标。该选项按支持的格式重写 watchlist 文件。日期从 UTC 当天零点起重叠采集，由稳定 ID 去重。
- 同时检查 README、根目录依赖清单、近 12 个发布、8 条热门或近期开放 Issue、跟踪过的最多 24 个编号和手动指定的编号。讨论采样最后一页末尾最多 5 条。Gitee 另采样开放 PR。排名下降不等于关闭，首次看到不等于刚刚发布。HN 仅查最多 4 条超过 15 分的故事元数据，不能据此引用评论。
- GitHub 使用 `GITHUB_TOKEN`、`GH_TOKEN` 或本机 gh 登录，Gitee 使用 `GITEE_TOKEN`。公开接口可匿名尝试。网络需允许 `api.github.com`、`gitee.com` 和按需使用的 `hn.algolia.com`。使用私有项目时先确认允许对外查询哪些名称。
