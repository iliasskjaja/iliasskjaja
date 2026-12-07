import datetime as dt
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("up", Path(__file__).resolve().parent.parent / "scripts" / "update_profile.py")
up = importlib.util.module_from_spec(spec)
spec.loader.exec_module(up)

NOW = dt.datetime(2026, 12, 7, tzinfo=dt.timezone.utc)


def repo(name, lang="Python", stars=0, fork=False, archived=False, pushed="2026-12-01T10:00:00Z"):
    return {"name": name, "html_url": "https://github.com/iliasskjaja/" + name, "description": "d " + name, "language": lang,
            "stargazers_count": stars, "fork": fork, "archived": archived, "private": False, "pushed_at": pushed}


REPOS = [repo("a", stars=2), repo("b", "C++", pushed="2026-12-05T10:00:00Z"), repo("old", archived=True), repo("f", fork=True), repo("iliasskjaja")]


def test_summary_filters_forks_archived_and_profile_repo():
    s = up.summarize(REPOS, {"a": 3, "b": 4}, NOW)
    assert s["repos"] == 2 and s["stars"] == 2 and s["commits_30d"] == 7
    assert [p["name"] for p in s["projects"]] == ["b", "a"]  # most recent push first
    assert s["languages"] == {"Python": 1, "C++": 1}


def test_inject_replaces_existing_block_only():
    block = up.render_block(up.summarize(REPOS, {}, NOW))
    readme = "# Hi\n\n" + up.START + "\nold\n" + up.END + "\n\nfooter\n"
    out = up.inject(readme, block)
    assert "old" not in out and "footer" in out and out.startswith("# Hi")
    assert up.inject(out, block) == out  # idempotent


def test_inject_appends_when_markers_missing():
    out = up.inject("# Hi\n", up.render_block(up.summarize(REPOS, {}, NOW)))
    assert up.START in out and out.startswith("# Hi")


def test_svg_has_one_segment_per_language():
    svg = up.languages_svg({"Python": 3, "C++": 1})
    assert svg.count("<rect x=") == 2 and "Python 75%" in svg and svg.startswith("<svg")
