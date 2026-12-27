# GitHub feedback and traffic · 社区反馈与流量

For maintainers. Pipeline Digest does not track what people study, search, save or answer. This script runs only when invoked from a checkout. It reads GitHub counters, writes local files and never posts messages or schedules outreach.

## Take a snapshot

Use Python 3.10+ and an authenticated [GitHub CLI](https://cli.github.com/manual/gh_api). Run the first command from the repository root. For the other two examples, replace `older.json` and `newer.json` with actual snapshot paths.

```bash
# Save a snapshot
python -m scripts.engagement

# Save a new snapshot with changes since an earlier one
python -m scripts.engagement --compare output/outreach/older.json

# Print changes between two saved snapshots offline
python -m scripts.engagement --compare output/outreach/older.json --current output/outreach/newer.json
```

The default repository is `yokipan77-gif/pipeline-digest`. Override it with `--repo OWNER/REPO`. Each live run writes Markdown and JSON to `output/outreach/`, which Git ignores. Override the destination with `--out PATH` and keep these reports private. The offline command only prints a comparison.

**Check the dates.** The older capture must come first. Comparisons use the GitHub repository ID when available in both snapshots. For older files without IDs, the repository names must match. Pipeline Digest also recognizes its pre-rename v2 snapshots when paired with this project's verified repository ID.

## Read the report

| Metric | Interpretation |
| --- | --- |
| [Discussions](https://docs.github.com/en/graphql/guides/using-the-graphql-api-for-discussions) | Up to two read-only GraphQL queries fetch totals, discussions marked answered and counts by category. The script does not request post titles, bodies, authors or comments. Some categories have no accepted answers. |
| [Trial reports, other issues and PRs](https://docs.github.com/en/rest/issues/issues) | All visible open and closed items. After separating PRs, the script counts `[Trial] ` issues opened by ordinary non-owner accounts. The CLI returns only categories to the script. Check for duplicates and incomplete attempts manually. |
| Stars, forks and community counts | The change column shows net changes. Retitling an issue or removing an accepted answer can reduce a count. |
| [Release downloads](https://docs.github.com/en/rest/releases/releases) | Cumulative counters for published assets. A delta requires the same asset ID in both snapshots and a nondecreasing count. New or replaced assets need a new baseline. |
| [Traffic](https://docs.github.com/en/rest/metrics/traffic) | GitHub provides rolling 14-day UTC windows. Only complete, consecutive days matching the total are split into two seven-day groups. Overlapping windows have no delta. Never add daily unique counts. |
| [Referrers](https://docs.github.com/en/repositories/viewing-activity-and-data-for-your-repository/viewing-traffic-to-a-repository) | GitHub lists a subset of sources. The script hides names outside a small list of public services. |

Missing or incomparable counters appear as `N/A` in Markdown and `null` in JSON. If all requests fail, the script exits without creating a report. Check `gh auth status` and repository permissions. Traffic access is restricted and fine-grained tokens need read access to repository administration for those endpoints. Keep credentials private.

## Review a community trial

Agree on the audience, channel, wording and scope before posting. Check the community rules. Ask whether someone completed one specific task, such as finding and saving a passage. Once a week, compare aggregate counts, review voluntary feedback, choose one blocker to fix and repeat the task. Downloads and clones can include automation and maintainer checks. They cannot establish usage, retention or time saved.

## 中文速查

复习页不回传学习记录。维护者可在项目根目录用上方命令手动采集 GitHub 汇总数据。默认将 Markdown 和 JSON 保存在 Git 已忽略的 `output/outreach/`。`--compare` 接上一次快照，额外指定 `--current` 就能离线比较两份本地文件。较早的快照放在前面，支持本项目改名前的 v2 快照。

- 讨论区按分类统计帖子，并列出已采纳答案的帖子数。试用反馈统计的是普通非仓库所有者账号提交的 `[Trial] ` Issue。含已关闭条目，需人工核对重复和实际完成情况。
- 只比较相同附件 ID 的下载增量。浏览与克隆按 UTC 显示滚动 14 天数据，重叠窗口不做差，也不累加每日去重值。`N/A` 表示缺失或口径不同。数据可能包含维护者测试或自动任务，不能推算安装量或留存。
- 发帖前先确认渠道、范围与社区规则。按周汇总实际尝试、完成和受阻情况，只记录必要的汇总与改进方向。选择一个常见障碍，用虚构材料复测。统计脚本不会代发消息或自动开始推广。
