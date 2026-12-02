from __future__ import annotations

import json

import pytest

from conftest import FakeFetcher
from seo_audit import cli
from seo_audit.audit import run_audit

H = {"content-type": "text/html"}
ROUTES = {"https://a.test/": (200, H, "<html><head><title>T</title></head><body>hi</body></html>")}


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(
        cli, "run_audit", lambda url, opts: run_audit(url, opts, fetcher=FakeFetcher(ROUTES))
    )


def test_default_prints_markdown(capsys):
    assert cli.main(["https://a.test/"]) == 0
    assert "# SEO audit: https://a.test/" in capsys.readouterr().out


def test_all_formats_written_to_dir(tmp_path, capsys):
    assert cli.main(["https://a.test/", "--format", "all", "--out", str(tmp_path)]) == 0
    assert {p.suffix for p in tmp_path.iterdir()} == {".json", ".md", ".html"}
    assert json.loads((tmp_path / "seo-audit.json").read_text())["url"] == "https://a.test/"


def test_single_format_out_directory_does_not_crash(tmp_path):
    assert cli.main(["https://a.test/", "--format", "html", "--out", str(tmp_path)]) == 0
    assert (tmp_path / "seo-audit.html").read_text().lstrip().lower().startswith("<!doctype html")


def test_all_requires_out(capsys):
    assert cli.main(["https://a.test/", "--format", "all"]) == 2


def test_fail_on_threshold_sets_exit_code():
    assert cli.main(["https://a.test/", "--fail-on", "warning"]) == 1  # no meta description etc.
    assert cli.main(["https://a.test/", "--fail-on", "critical"]) == 0
    assert cli.main(["https://a.test/", "--fail-on", "never"]) == 0


def test_invalid_url_exit_2(capsys):
    def boom(url, opts):
        return run_audit(url, opts, fetcher=FakeFetcher())

    assert cli.main(["ftp://a.test/"]) == 2


def test_version_flag(capsys):
    with pytest.raises(SystemExit) as e:
        cli.main(["--version"])
    assert e.value.code == 0 and "seo-audit" in capsys.readouterr().out
