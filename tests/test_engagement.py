"""No GitHub credentials, network, or real reports."""

import json
import subprocess

import pytest

from scripts import engagement as stats


def test_snapshot_keeps_only_aggregates(monkeypatch, tmp_path):
    def run(cmd, **opts):
        assert cmd[:6] == ["gh", "api", "--hostname", "github.com", "--method", "GET"]
        assert cmd[7] == "--jq" and opts["check"]
        assert opts["stderr"] == subprocess.DEVNULL
        path = cmd[6].removeprefix("repos/" + stats.REPO)
        if path.startswith("/issues?"):
            assert "--paginate" in cmd and "state=all" in path and "[Trial] " in cmd[8]
            # Two pages of categories, never issue bodies or account details.
            raw = '["trial_reports","pull_requests"]\n["other_issues","other_issues"]\n'
        elif path.startswith("/releases?"):
            assert "--paginate" in cmd and "draft == false" in cmd[8]
            raw = "\n".join(
                json.dumps(
                    [
                        {
                            "tag_name": f"v{i}",
                            "assets": [
                                {
                                    "id": i,
                                    "name": "demo.html",
                                    "download_count": i - 1,
                                    "body": "PRIVATE",
                                }
                            ],
                        }
                    ]
                )
                for i in (1, 2)
            )
        elif path.endswith("referrers"):
            raw = '[{"referrer":"github.com","count":2},{"referrer":"PRIVATE/path?query","count":1}]'
        elif path.endswith("views"):
            raw = '{"count":2,"uniques":1,"days":[{"timestamp":"2026-01-01T00:00:00Z","count":2}]}'
        elif path.endswith("clones"):
            raise subprocess.CalledProcessError(1, cmd, stderr="PRIVATE")
        else:
            assert path == ""
            raw = '{"stargazers_count":1,"forks_count":0,"owner":"PRIVATE"}'
        return subprocess.CompletedProcess(cmd, 0, raw.encode())

    monkeypatch.setattr(stats.subprocess, "run", run)
    stats.main(["--out", str(tmp_path)])
    (path,) = tmp_path.glob("engagement-*.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    md = path.with_suffix(".md").read_text(encoding="utf-8")
    assert data["issues"] == {"trial_reports": 1, "other_issues": 2, "pull_requests": 1}
    assert [row["downloads"] for row in data["assets"]] == [0, 1]
    assert data["forks"] == 0 and data["clones"] is None
    assert data["views"]["uniques"] == 1
    assert "不可用" in md and "github.com" in md
    assert "PRIVATE" not in md + json.dumps(data)


def test_weeks_require_complete_window():
    days = [{"timestamp": f"2026-01-{i:02d}T00:00:00Z", "count": i, "uniques": 1} for i in range(1, 15)]

    def compare(n):
        return stats.weeks(stats.traffic({"count": n, "days": days}))

    assert compare(105) == "28 → 77"
    assert compare(104) is None
    days[0]["timestamp"] = "2025-12-31T00:00:00Z"
    assert compare(105) is None
    days.pop()
    assert compare(91) is None


@pytest.mark.parametrize("raw", [b"", b"{", b"[]\nnot another page", b"null"])
def test_incomplete_pages_are_unavailable(monkeypatch, raw):
    monkeypatch.setattr(
        stats.subprocess, "run", lambda *args, **kwargs: subprocess.CompletedProcess([], 0, raw)
    )
    assert stats.api("owner/project", "/issues", stats.ISSUES, pages=True) is None


def test_timeout_retries_all_pages_without_partial_counts(monkeypatch):
    timeouts = []

    def run(cmd, **opts):
        timeouts.append(opts["timeout"])
        if len(timeouts) == 1:
            raise subprocess.TimeoutExpired(cmd, opts["timeout"], output=b'["not counted"]')
        return subprocess.CompletedProcess(cmd, 0, b'["trial_reports"]')

    monkeypatch.setattr(stats.subprocess, "run", run)
    assert stats.api("owner/project", "/issues", stats.ISSUES, pages=True) == ["trial_reports"]
    assert len(timeouts) == 2


def test_cli_missing_and_invalid_target(monkeypatch, tmp_path, capsys):
    def missing(*args, **kwargs):
        raise FileNotFoundError("PRIVATE")

    monkeypatch.setattr(stats.subprocess, "run", missing)
    with pytest.raises(SystemExit):
        stats.main(["--out", str(tmp_path)])
    assert "PRIVATE" not in capsys.readouterr().err
    monkeypatch.setattr(stats, "collect", lambda repo: pytest.fail("invalid repo reached API"))
    with pytest.raises(SystemExit):
        stats.main(["--repo", "../issues?foo", "--out", str(tmp_path)])
    assert not list(tmp_path.iterdir())


def test_missing_counters_and_unsafe_names():
    assert stats.counts({"count": -1, "uniques": True}) == {"count": None, "uniques": None}
    assert stats.downloads([{}]) is None
    assert stats.public_name("user/files") == "已隐藏"
    assert stats.public_name("ghp_" + "x" * 30) == "已隐藏"
    assert stats.public_name("sample.html") == "sample.html"


def test_discussions_use_aggregate_queries(monkeypatch):
    calls = []

    def run(cmd, **opts):
        assert cmd[:5] == ["gh", "api", "--hostname", "github.com", "graphql"]
        query = cmd[-1]
        assert query.startswith("query=query(")
        assert not any(key in query for key in ("mutation", "body", "author", "title", "login"))
        calls.append(query)
        if len(calls) == 1:
            repository = {
                "discussions": {"totalCount": 4},
                "answered": {"totalCount": 1},
                "discussionCategories": {
                    "nodes": [{"slug": "q-a", "id": "SECRET_1"}, {"slug": "ideas", "id": "SECRET_2"}],
                    "pageInfo": {"hasNextPage": False},
                },
            }
        else:
            assert len(calls) == 2 and query.count("categoryId:") == 2
            repository = {"c0": {"totalCount": 3}, "c1": {"totalCount": 1}}
        return subprocess.CompletedProcess(
            cmd, 0, json.dumps({"data": {"repository": repository}}).encode()
        )

    monkeypatch.setattr(stats.subprocess, "run", run)
    assert stats.discussion_counts(stats.REPO) == {
        "total": 4,
        "answered": 1,
        "categories": {"q-a": 3, "ideas": 1},
    }
    assert len(calls) == 2


def test_partial_or_unsupported_discussion_counts(monkeypatch):
    result = {
        "discussions": {"totalCount": 1},
        "discussionCategories": {
            "nodes": [{"id": "1", "slug": "general"}],
            "pageInfo": {"hasNextPage": False},
        },
    }
    monkeypatch.setattr(stats, "graphql", lambda repo, fields: result)
    assert stats.discussion_counts(stats.REPO) == {"total": 1, "answered": None, "categories": None}
    result["discussions"]["totalCount"] = 0
    assert stats.discussion_counts(stats.REPO)["categories"] == {"general": 0}
    result["discussionCategories"]["pageInfo"]["hasNextPage"] = True
    assert stats.discussion_counts(stats.REPO)["categories"] is None
    result.clear()
    assert stats.discussion_counts(stats.REPO) is None


def sample(day, **extras):
    return {
        "repository": stats.REPO,
        "repository_id": stats.PROJECT_ID,
        "captured_utc": f"2020-01-{day:02d}T00:00:00Z",
        **extras,
    }


def test_compare_older_project_snapshot_without_id_and_counter_resets():
    previous = sample(
        1,
        repository=stats.OLD_REPO,
        stars=4,
        issues={"trial_reports": 0},
        views={"count": 60},
        assets=[
            {"id": 1, "downloads": 15},
            {"id": 2, "downloads": 7},
            {"id": 3, "downloads": 4},
            {"id": 3, "downloads": 6},
        ],
    )
    previous.pop("repository_id")
    current = sample(
        2,
        stars=3,
        issues={"trial_reports": 3},
        discussions={"total": 7, "answered": 2},
        views={"count": 75},
        assets=[
            {"id": 1, "downloads": 20},
            {"id": 2, "downloads": 3},
            {"id": 3, "downloads": 8},
            {"id": 4, "downloads": 10},
        ],
    )
    result = stats.compare(previous, current)
    assert result["net"]["stars"] == -1 and result["net"]["trial_reports"] == 3
    assert result["net"]["total"] is None and result["net"]["answered"] is None
    assert result["downloads"] == {"1": 5, "2": None, "3": None, "4": None}
    assert "views" not in result["net"] and "clones" not in result["net"]


def test_compare_two_snapshots_without_network(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(
        stats, "collect", lambda repo: pytest.fail("offline comparison requested network")
    )
    before, after = tmp_path / "before.json", tmp_path / "after.json"
    before.write_text(json.dumps(sample(1, discussions={"total": 2, "answered": 1})))
    after.write_text(json.dumps(sample(2, discussions={"total": 5, "answered": 2})))
    stats.main(["--compare", str(before), "--current", str(after)])
    text = capsys.readouterr().out
    assert "+3" in text and "+1" in text
    assert len(list(tmp_path.iterdir())) == 2
    with pytest.raises(SystemExit):
        stats.main(["--current", str(after)])


def test_compare_live_with_saved_baseline(monkeypatch, tmp_path):
    old = tmp_path / "old.json"
    old.write_text(json.dumps(sample(1, stars=2, private="SECRET")))
    response = {
        "repository": stats.REPO,
        "repository_id": stats.PROJECT_ID,
        "issues": None,
        "assets": [],
        "top_referrers": [],
        "views": None,
        "clones": None,
        "stars": 6,
        "forks": 0,
        "discussions": {"total": 2, "answered": 0, "categories": {"ideas": 2}},
    }
    monkeypatch.setattr(stats, "collect", lambda repo: response)
    stats.main(["--compare", str(old), "--out", str(tmp_path)])
    (report,) = tmp_path.glob("engagement-*.json")
    data = json.loads(report.read_text(encoding="utf-8"))
    text = report.with_suffix(".md").read_text(encoding="utf-8")
    assert data["comparison"]["net"]["stars"] == 4
    assert "+4" in text and "ideas" in text and "SECRET" not in text + str(data)


@pytest.mark.parametrize(
    "other",
    [
        sample(2, repository_id=100),
        sample(2, repository="other/project", repository_id=None),
        sample(1),
        sample(2, captured_utc="invalid"),
        sample(2, repository_id=True),
    ],
)
def test_compare_rejects_wrong_repo_or_wrong_order(other):
    with pytest.raises(ValueError):
        stats.compare(sample(1), other)
