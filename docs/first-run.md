# The quickstart that cloned the wrong version

[中文](#从朋友收到链接开始) · [Source at the time](https://github.com/RuiChiZ/alphadiff/blob/6609e6cff30c92332e0fb8470ef04b47e6639121/README.zh-CN.md#L16-L18)

We followed the instructions on our preview branch from an empty directory.
The clone command fetched the default branch at `5c387ea`. Its builder
exited with code 2 on `--demo --strict`. Every check in the preview checkout
could pass while a new reader was still stuck on the first command.

The [repair brief](report.md#local-fixes) below was built against the
**pre-fix** checkout at `6609e6c`. The three matching references locate
source lines. Here is how we checked each change separately.

| Step | Before | How to check the repair |
| --- | --- | --- |
| Start from the shared link | Clone fetched an older CLI | Clone the documented branch, build the demo with `--strict` and compare with `examples/sample-report.html` |
| Describe local failures | The checker required competitor evidence | Build all three fixes without a watchlist, then change a cited line and confirm the stale input fails |
| Record a choice | The browser only offered an empty form | Open the live brief, cancel a draft, then save it and append a same-day review |

## 从朋友收到链接开始

当时我们发的是预览版链接，文档给的命令却拉取了默认分支，第一条演示命令就报错。下面是针对修复前版本的简报，行号对应 `6609e6c`。

![修复前的首次体验简报，列出安装命令、本地证据和决策录入三处问题](../assets/first-run-zh.png)

复查时，从空目录按新版说明下载安装，确认生成的 HTML 和仓库示例一致。再用同一份本地简报检查引用行，改掉引用的原文后，严格检查应该失败。最后在浏览器里选一项任务，先取消，确认没有留下记录，再保存并当天填写结果。

These are software checks. Whether a new user can complete the flow unaided
still requires observing someone try it.
