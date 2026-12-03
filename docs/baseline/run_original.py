"""Run the ORIGINAL v1 code non-interactively, for the before/after comparison.

The v1 ``main.py`` on ``master`` is truncated mid-statement (SyntaxError at line 191), so
this harness loads the intact part (lines 1-186) *unmodified* from git, and the two
network features that were cut off (``social_shares``, ``google_checker``) from the
original 2017 commit. Nothing from v1 is edited.

    python docs/baseline/run_original.py https://example.com/ example
"""

from __future__ import annotations

import subprocess
import sys
import types

ROOT = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], text=True).strip()


def git_show(spec: str) -> str:
    return subprocess.check_output(["git", "-C", ROOT, "show", spec], text=True)


head = "\n".join(git_show("master:main.py").splitlines()[:186])
tail_2017 = "\n".join(git_show("7b99d3f:main.py").splitlines()[189:252])

o = types.ModuleType("orig_head")
exec(compile(head, "main.py(master)", "exec"), o.__dict__)

url, keyword = sys.argv[1], sys.argv[2].casefold()
print(f"### URL: {url}  keyword: {keyword}")
o.is_valid_url(url)
data = o.fetch_page(url)
if data is None:
    sys.exit("fetch_page returned None -> every analyze_* call would crash")
steps = [
    (o.analyze_title, (data, keyword)),
    (o.analyze_stop_words, (data,)),
    (o.analyze_image_alt, (data, keyword)),
    (o.analyze_meta_desc, (data, keyword)),
    (o.analyze_meta_keywords, (data, keyword)),
    (o.analyze_h1_heading, (data,)),
    (o.analyze_a_tags, (data,)),
]
for fn, args in steps:
    try:
        result = fn(*args)
        if result is not None:
            print(result)
    except Exception as exc:
        print(f"!! {fn.__name__} CRASHED: {type(exc).__name__}: {exc}")

import json  # noqa: E402

import requests  # noqa: E402

ns = {"requests": requests, "json": json, "url": url}
exec(tail_2017, ns)
for name, call in (
    ("social_shares", lambda: ns["social_shares"]()),
    ("google_checker", lambda: ns["google_checker"](data)),
):
    try:
        result = call()
        if result is not None:
            print(result)
    except Exception as exc:
        print(f"!! {name} CRASHED: {type(exc).__name__}: {exc}")
