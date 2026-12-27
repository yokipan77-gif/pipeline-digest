"""Manual GitHub counters for maintainers. Runs only when explicitly invoked."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

REPO = "yokipan77-gif/pipeline-digest"
OLD_REPO = "yokipan77-gif/fudan_pipeline-digest"
PROJECT_ID = 1244651755
NAME = re.compile(r"[A-Za-z0-9-]+/[A-Za-z0-9_-][A-Za-z0-9_.-]*")
# Keep only known public services. Some referrers identify private sites.
SITES = {
    "github.com",
    "google",
    "google.com",
    "bing",
    "reddit.com",
    "news.ycombinator.com",
    "discuss.python.org",
    "pypi.org",
    "discord.com",
    "stackoverflow.com",
    "x.com",
    "twitter.com",
    "linkedin.com",
    "zhihu.com",
    "bilibili.com",
    "chatgpt.com",
    "huggingface.co",
}
# Filter at the CLI boundary. No issue text or account information enters the snapshot.
ISSUES = """[.[] | if has("pull_request") then "pull_requests"
    elif (.user.type == "User" and .author_association != "OWNER" and (.title | startswith("[Trial] ")))
    then "trial_reports" else "other_issues" end]"""
RELEASES = (
    "[.[] | select(.draft == false) | {tag_name, assets: [.assets[] | {id, name, download_count}]}]"
)
ISSUE_KINDS = ("trial_reports", "other_issues", "pull_requests")


def api(repo: str, suffix: str, query: str, *, pages: bool = False):
    cmd = [
        "gh",
        "api",
        "--hostname",
        "github.com",
        "--method",
        "GET",
        f"repos/{repo}{suffix}",
        "--jq",
        query,
    ]
    if pages:
        cmd.append("--paginate")
    return _read(cmd, pages)


def _read(cmd, pages=False):
    try:
        # A stalled page invalidates the whole counter. Retry the read from page one.
        for timeout in (15, 35):
            try:
                raw = subprocess.run(
                    cmd,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    check=True,
                    timeout=timeout,
                ).stdout
                break
            except subprocess.TimeoutExpired:
                continue
        else:
            return None
        if not pages:
            return json.loads(raw)
        # gh emits one compact JSON array per page when stdout is piped.
        groups = [json.loads(line) for line in raw.splitlines() if line.strip()]
        if groups and all(isinstance(group, list) for group in groups):
            return [item for group in groups for item in group]
    except (OSError, subprocess.SubprocessError, ValueError):
        pass
    return None


def number(value):
    return value if type(value) is int and value >= 0 else None


def graphql(repo, fields):
    owner, name = repo.split("/")
    query = "query($owner:String!, $name:String!){repository(owner:$owner,name:$name){" + fields + "}}"
    result = _read(
        [
            "gh",
            "api",
            "--hostname",
            "github.com",
            "graphql",
            "-f",
            f"owner={owner}",
            "-f",
            f"name={name}",
            "-f",
            f"query={query}",
        ]
    )
    if not isinstance(result, dict) or result.get("errors"):
        return {}
    return mapping(mapping(result.get("data")).get("repository"))


def mapping(value):
    return value if isinstance(value, dict) else {}


def discussion_counts(repo):
    """Fetch aggregates in at most two queries, regardless of discussion volume."""
    result = graphql(
        repo,
        """
        discussions(first:1){totalCount}
        answered:discussions(first:1,answered:true){totalCount}
        discussionCategories(first:25){nodes{id slug} pageInfo{hasNextPage}}
    """,
    )
    total = number(mapping(result.get("discussions")).get("totalCount"))
    if total is None:
        return None
    answered = number(mapping(result.get("answered")).get("totalCount"))
    counts = {
        "total": total,
        "answered": answered if answered is None or answered <= total else None,
        "categories": None,
    }
    categories = mapping(result.get("discussionCategories"))
    nodes = categories.get("nodes")
    if (
        not isinstance(nodes, list)
        or mapping(categories.get("pageInfo")).get("hasNextPage") is not False
    ):
        return counts
    fields, slugs = [], []
    for i, node in enumerate(nodes):
        key = mapping(node).get("id")
        slug = mapping(node).get("slug")
        if not isinstance(key, str) or not key or public_name(slug) == "已隐藏" or slug in slugs:
            return counts
        slugs.append(slug)
        fields.append(f"c{i}:discussions(first:1,categoryId:{json.dumps(key)}){{totalCount}}")
    if total == 0:
        counts["categories"] = dict.fromkeys(slugs, 0)
    elif fields:
        parts = graphql(repo, " ".join(fields))
        values = {
            slug: number(mapping(parts.get(f"c{i}")).get("totalCount")) for i, slug in enumerate(slugs)
        }
        if None not in values.values() and sum(values.values()) == total:
            counts["categories"] = values
    return counts


def counts(row):
    return {k: number(row.get(k)) for k in ("count", "uniques")}


def traffic(payload):
    if not isinstance(payload, dict):
        return None
    daily = {}
    days = payload.get("days")
    for item in days if isinstance(days, list) else []:
        if not isinstance(item, dict):
            continue
        try:
            day = datetime.strptime(str(item.get("timestamp")), "%Y-%m-%dT00:00:00Z").date()
        except ValueError:
            continue
        daily[day.isoformat()] = counts(item)
    return {**counts(payload), "daily_utc": dict(sorted(daily.items()))}


def weeks(row):
    """Compare only complete, consecutive buckets that agree with GitHub's total."""
    daily = row.get("daily_utc", {})
    days = list(daily)
    if len(days) != 14:
        return None
    if date.fromisoformat(days[-1]) - date.fromisoformat(days[0]) != timedelta(days=13):
        return None
    totals = [item["count"] for item in daily.values()]
    if None in totals or sum(totals) != row.get("count"):
        return None
    return f"{sum(totals[:7])} → {sum(totals[7:])}"


def sources(rows):
    if not isinstance(rows, list) or any(not isinstance(item, dict) for item in rows):
        return None
    output = []
    for item in rows:
        site = str(item.get("referrer", "")).lower()
        output.append({"site": site if site in SITES else "其他（已隐藏）", **counts(item)})
    return output


def public_name(value):
    if (
        isinstance(value, str)
        and re.fullmatch(r"[\w.+-]{1,128}", value)
        and not re.search(r"(?:gh[pousr]_|github_pat_|sk-)[\w-]{20,}", value)
    ):
        return value
    return "已隐藏"


def downloads(rows):
    if not isinstance(rows, list) or any(
        not isinstance(release, dict)
        or not isinstance(release.get("assets"), list)
        or any(not isinstance(asset, dict) for asset in release["assets"])
        for release in rows
    ):
        return None
    return [
        {
            "tag": public_name(release.get("tag_name")),
            "asset": public_name(asset.get("name")),
            "id": number(asset.get("id")),
            "downloads": number(asset.get("download_count")),
        }
        for release in rows
        for asset in release["assets"]
    ]


def collect(repo):
    stats = mapping(api(repo, "", "{id,has_discussions,stargazers_count,forks_count}"))
    issues = api(repo, "/issues?state=all&per_page=100", ISSUES, pages=True)
    assets = api(repo, "/releases?per_page=100", RELEASES, pages=True)
    data = {
        "repository": repo,
        "repository_id": number(stats.get("id")),
        "discussions": discussion_counts(repo) if stats.get("has_discussions") is True else None,
        "stars": number(stats.get("stargazers_count")),
        "forks": number(stats.get("forks_count")),
        "issues": None,
        "assets": downloads(assets),
        "top_referrers": sources(
            api(repo, "/traffic/popular/referrers", "[.[] | {referrer,count,uniques}]")
        ),
    }
    if isinstance(issues, list) and all(k in ISSUE_KINDS for k in issues):
        data["issues"] = {k: issues.count(k) for k in ISSUE_KINDS}
    for kind in ("views", "clones"):
        data[kind] = traffic(api(repo, f"/traffic/{kind}", "{count,uniques,days:." + kind + "}"))
    return data


def show(n):
    return "N/A · 不可用" if n is None else str(n)


def stamp(snapshot):
    value = snapshot.get("captured_utc")
    repo = snapshot.get("repository")
    repo_id = snapshot.get("repository_id")
    if not isinstance(value, str) or not isinstance(repo, str) or not NAME.fullmatch(repo):
        raise ValueError
    if repo_id is not None and not number(repo_id):
        raise ValueError
    result = datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)
    if result.utcoffset() != timedelta(0):
        raise ValueError
    return result


def load_snapshot(path):
    data = mapping(json.loads(path.read_text(encoding="utf-8")))
    stamp(data)
    return data


def asset_counts(snapshot):
    rows = snapshot.get("assets")
    result = {}
    for item in rows if isinstance(rows, list) else []:
        row = mapping(item)
        key = number(row.get("id"))
        if key:
            # Duplicate IDs are ambiguous, even if the filenames happen to match.
            result[key] = number(row.get("downloads")) if key not in result else None
    return result


COUNTERS = {
    "stars": "Stars",
    "forks": "Forks",
    "trial_reports": "Trial reports · 试用反馈",
    "other_issues": "Other issues · 其他问题",
    "pull_requests": "Pull requests",
    "total": "Discussions · 讨论",
    "answered": "Marked answered · 已采纳答案",
}


def community(data):
    return {
        "stars": number(data.get("stars")),
        "forks": number(data.get("forks")),
        **{k: number(mapping(data.get("issues")).get(k)) for k in ISSUE_KINDS},
        **{k: number(mapping(data.get("discussions")).get(k)) for k in ("total", "answered")},
    }


def compare(previous, current):
    start, end = stamp(previous), stamp(current)
    old_id, new_id = previous.get("repository_id"), current.get("repository_id")
    if old_id and new_id:
        same = old_id == new_id
    else:
        # v2 snapshots predate repository IDs. Restrict the rename bridge to this project.
        before, after = previous["repository"].lower(), current["repository"].lower()
        same = before == after or (
            before == OLD_REPO and after == REPO and new_id == PROJECT_ID and not old_id
        )
    if not same or end <= start:
        raise ValueError
    old, new = community(previous), community(current)
    deltas = {k: new[k] - old[k] if None not in (new[k], old[k]) else None for k in COUNTERS}
    baseline = asset_counts(previous)
    downloads = {}
    for key, value in asset_counts(current).items():
        before = baseline.get(key)
        downloads[str(key)] = (
            value - before if before is not None and value is not None and value >= before else None
        )
    return {
        "from_utc": start.isoformat(),
        "to_utc": end.isoformat(),
        "net": deltas,
        "downloads": downloads,
    }


def counters_report(data, comparison=None):
    """Render only validated public names and counts, even for user-selected local files."""
    lines = ["## Community · 社区反馈", ""]
    if comparison:
        lines += [f"{comparison['from_utc']} → {comparison['to_utc']}", ""]
    suffix = " Change · 净变化 |" if comparison else ""
    rule = " ---: |" if comparison else ""
    lines += ["| Counter · 指标 | Current · 现有 |" + suffix, "| --- | ---: |" + rule]
    for key, value in community(data).items():
        line = f"| {COUNTERS[key]} | {show(value)} |"
        if comparison:
            delta = comparison["net"][key]
            line += f" {delta:+} |" if delta is not None else f" {show(None)} |"
        lines.append(line)
    lines += ["", "## Release downloads · 各版本附件累计下载", ""]
    assets = data.get("assets")
    if assets and isinstance(assets, list):
        lines += [
            "| Release · 版本 | Asset · 附件 | ID | Downloads · 累计下载 |" + suffix,
            "| --- | --- | ---: | ---: |" + rule,
        ]
        for item in assets:
            row = mapping(item)
            key = number(row.get("id"))
            line = (
                f"| `{public_name(row.get('tag'))}` | `{public_name(row.get('asset'))}`"
                f" | {show(key)} | {show(number(row.get('downloads')))} |"
            )
            if comparison:
                line += f" {show(comparison['downloads'].get(str(key)))} |"
            lines.append(line)
    else:
        lines.append("No assets · 暂无已发布附件" if assets == [] else show(None))
    lines += [
        "",
        "N/A indicates missing or incomparable data. 不可用表示缺少数据或口径不一致。",
        "Traffic windows can overlap. 流量窗口可能重叠，不计算流量差值。",
        "",
    ]
    return lines


def report(data):
    lines = [
        f"# GitHub · `{data['repository']}`",
        "",
        f"Captured · 采集时间 {data['captured_utc']} (UTC)",
        "",
        *counters_report(data, data.get("comparison")),
        "Counts include closed items. `[Trial]` counts feedback issues from non-owner user accounts.",
        "含已关闭条目。试用反馈按标题前缀统计，限非仓库所有者的普通账号。",
        "",
        "### Discussion categories · 讨论分类",
        "",
    ]
    categories = mapping(data["discussions"]).get("categories")
    if categories:
        lines.extend(f"- `{key}` · {value}" for key, value in sorted(categories.items()))
    else:
        lines.append("No categories · 暂无分类" if categories == {} else show(None))
    lines += [
        "",
        "## Last 14 days · 近 14 天",
        "",
        "| Metric · 指标 | Total · 总次数 | Unique · 去重 | Weeks · 前后 7 天 | UTC dates · 返回日期 |",
        "| --- | ---: | ---: | ---: | --- |",
    ]
    for kind, title in (("views", "Views · 浏览"), ("clones", "Clones · 完整克隆")):
        row = data[kind] or {}
        dates = list(row.get("daily_utc", {}))
        period = f"{dates[0]} → {dates[-1]} ({len(dates)})" if dates else show(None)
        lines.append(
            f"| {title} | {show(row.get('count'))} | {show(row.get('uniques'))} | {show(weeks(row))} | {period} |"
        )
    lines += [
        "",
        "Do not add daily unique counts. 勿累加每日去重数。",
        "",
        "### Top referrers · 主要来源",
        "",
    ]
    for row in data["top_referrers"] or []:
        lines.append(f"- {row['site']} · Views {show(row['count'])} · Unique {show(row['uniques'])}")
    if not data["top_referrers"]:
        lines.append(
            "No visible referrers · 暂无可见来源" if data["top_referrers"] == [] else show(None)
        )
    lines += ["", "Downloads and clones may include automation. 下载与克隆次数不能推算安装量或留存。"]
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=REPO)
    parser.add_argument("--out", type=Path, default=Path("output/outreach"))
    parser.add_argument(
        "--compare", type=Path, metavar="OLDER.json", help="Compare with an earlier snapshot"
    )
    parser.add_argument(
        "--current",
        type=Path,
        metavar="NEWER.json",
        help="Read a second local snapshot instead of contacting GitHub",
    )
    args = parser.parse_args(argv)
    if not NAME.fullmatch(args.repo):
        parser.error("Expected OWNER/REPO")
    if args.current and not args.compare:
        parser.error("--current requires --compare")
    try:
        baseline = load_snapshot(args.compare) if args.compare else None
        if args.current:
            current = load_snapshot(args.current)
            print("\n".join(counters_report(current, compare(baseline, current))))
            return
        data = collect(args.repo)
        if all(v is None for k, v in data.items() if k not in ("repository", "repository_id")):
            parser.error("GitHub unavailable. Check gh auth status, network access and permissions.")
        now = datetime.now(timezone.utc)
        data["captured_utc"] = now.isoformat()
        if baseline:
            data["comparison"] = compare(baseline, data)
    except (ValueError, OSError):
        parser.error(
            "Use valid snapshots from the same repository, older first. 请按时间顺序提供同一仓库的有效快照。"
        )
    stem = now.strftime("engagement-%Y%m%dT%H%M%S%fZ")
    args.out.mkdir(parents=True, exist_ok=True)
    for ext, content in (
        ("md", report(data)),
        ("json", json.dumps(data, ensure_ascii=False, indent=2) + "\n"),
    ):
        filename = f"{stem}.{ext}"
        with (args.out / filename).open("x", encoding="utf-8") as file:
            file.write(content)
        print(filename)


if __name__ == "__main__":
    main()
