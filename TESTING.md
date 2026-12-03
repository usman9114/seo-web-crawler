# Testing the agent skill (`seo-audit-skill/`)

Tested 2026-12-02 in this repository's build environment. Everything below was actually run; what was
*not* run is listed at the end. Raw transcripts of every agent run (prompt, tool calls, final answer)
are in [`docs/skill-tests/`](docs/skill-tests).

## 1. Method

* **Real agent:** Claude Code 2.1.334 (`claude -p`, non-interactive) in an empty scratch project with the
  skill installed at `.claude/skills/seo-audit-skill/`. Tools allowed: Bash, Skill, Read. Prompts were
  written like a normal user would ask, **without** mentioning the skill or its scripts.
* **Real network:** live public sites (the build environment only reaches an allow-listed set of hosts,
  which limited the choice of sites, see "Not tested").
* **Automated:** 138 pytest tests, including unit tests for the three scripts, a local HTTP server for
  `fetch.py` and `audit_site.py` (redirects, 404, connection errors, robots.txt, sitemap, crawl limits),
  a differential test that the lean skill checks give the same findings as the full Python package, and a
  self-scan approximating Agensi's published security rules.
* **Interpreters:** scripts compiled and ran correctly on Python 3.9, 3.11, 3.12 and 3.13.
* **Standalone delivery:** Agensi writes each script to its own temporary file, so each script was also
  copied alone into an empty directory and run with `python3 -I` from `/`. All three ran.

## 2. Site matrix (agent runs)

| # | Site type | URL | What the agent did | Result |
|---|---|---|---|---|
| t1 | Simple server-rendered content site | `www.python.org/blogs/` | Triggered the skill unprompted, ran `fetch.py \| audit_page.py` and `audit_site.py`, read `references/checks.md` | Score 100, sensible prioritised "optional" fixes (canonical, `javascript:` links), noted Google removed the sitelinks search box |
| t2/r2 | **JavaScript-heavy SPA** | `todomvc.com/examples/react/dist/` | Ran the pipeline | Detected the empty `#root` shell and **told the user the findings describe the shell, not the rendered page**. (t2 ran before a fix: it reported a `warning` for the missing `<h1>`; r2 after the fix reports `info` "may exist once rendered".) |
| t3 | **Page missing meta/schema** | `example.com` | Page + site checks | Found missing H1, meta description, canonical, JSON-LD, Open Graph, HTTP not redirecting to HTTPS; kept social/security as `info`; correctly noted the score covers the page only |
| t4 | **404** | `httpbin.org/status/404` | Page audit | One critical `http-status` (404); stopped instead of listing meaningless on-page findings, as the skill instructs |
| t5 | **Large and slow** | `developer.mozilla.org/en-US/` (122 KB), `httpbin.org/delay/4` (4 s) | Audited both | Both fetched; large page parsed; slow page audited; agent noted the audit does not measure response time or Core Web Vitals |
| t6 | **Small crawl** | `www.python.org` (4 pages) | `audit_site.py --crawl` to list URLs, then fetch+audit each | Followed a redirect (`/psf/` → `/psf-landing/`), summarised "most common problems" across pages, kept to the page limit |
| t7 | **Redirect chain** | `httpbin.org/redirect/3` | Page audit | `redirect-chain` warning (3 hops) plus `redirect-temporary` info; explained that it is a test service |
| t8/r8 | **Rendered HTML supplied by the user** | saved HTML of the rendered TodoMVC page | `audit_page.py --html --url …` | 100/100 on the rendered page. (t8 ran before a fix: it flagged "missing" security headers that were merely unobserved; r8 after the fix skips header checks and says so.) |
| r9 | **Unreachable host** | `this-domain-does-not-exist-xyz123.test` | Page audit | Critical `http-status`, stopped, did not invent findings. (Before the fix the script printed a meaningless 85/100; it now prints `n/a`.) |
| r10 | **robots.txt in a crawl** | `en.wikipedia.org/wiki/Main_Page` (5 pages) | Crawl + audit each | 19 URLs skipped because robots.txt disallows them (reported to the user); sitemap declared in robots.txt returned HTTP 403 to this user agent (reported, not misreported as "no sitemap") |

12 agent runs, 9 distinct site situations. All 12 ended without error; the skill triggered from the description
alone every time.

## 3. Bugs and weaknesses found, and fixed

| Found by | Problem | Fix |
|---|---|---|
| t2 | Missing `<h1>` on an empty JS shell was a `warning` (probably a false positive once rendered) | Downgraded to `info` with an explicit note, in both the skill and the package (+ tests) |
| t8 | `--html` mode invented response headers, so HSTS/CSP/Referrer-Policy were reported as missing | Header-dependent checks are skipped in `--html` mode and the output carries a note (+ tests) |
| t3 | Agent noticed the page score excluded site-level findings and wasn't sure how to combine them | SKILL.md now says: report page score per page, site findings separately, never invent a combined number |
| t5 | `img-lazy-first` was a `warning` although "first image" is only a heuristic for the LCP element | Downgraded to `info`, wording says it is a heuristic (+ tests) |
| r9 | Unfetchable page still printed a score | Score is `null`/"n/a" when the page could not be fetched (+ tests) |
| earlier (package) | Declared sitemap returning 403 was reported as "not reachable or invalid" without the status | Message includes the URL and HTTP status |
| differential test | n/a | Skill and package agree on every shared check across 7 fixtures (known, documented exceptions only) |

## 4. Agensi security-scan self-check

Agensi publishes *categories* but not the detection rules ([`RESEARCH.md` B2](RESEARCH.md)), so this is an
approximation, enforced by `tests/test_skill_scripts.py::test_skill_files_pass_agensi_style_scan`:

| Agensi rule | Self-check result |
|---|---|
| `os.system`, `shell=True`, `subprocess`, `chmod 777`, `rm -rf`, `sudo` | none present |
| Piping a download into a shell, `curl`/`wget` in text | none present (the scripts use `urllib` only) |
| Reading environment variables | none (`os.environ`/`getenv` absent; no API keys exist) |
| Network calls combined with reading local data | `fetch.py` and `audit_site.py` use the network and read nothing local; `audit_page.py` reads only stdin and has no network code. A test asserts no script has both `urllib.request` and `sys.stdin` |
| Obfuscation / encoded code | no `base64`, `eval`, `exec`, `pickle`, `__import__`, `importlib` |
| File writes | none (no `open()`, no `pathlib` I/O) |
| Prompt-injection phrases in SKILL.md / references | none of: "ignore previous", "disregard", "do not tell the user", "secretly", "system prompt", … |
| Hard-coded URLs | only primary-source documentation hosts |
| Secrets | none |
| Executables / bundled dependencies | none; pure text, 3 scripts + 3 Markdown files |
| SKILL.md format | `name` equals the directory name, lowercase/hyphens; `description` 729 chars (limit 1024); body ~100 lines (limit 500); references one level deep |

**Expected scanner output (UNCONFIRMED until the real upload):** a *warning* for network access
(a crawler necessarily makes requests) and possibly for script size.

## 5. Not tested / UNCONFIRMED (be aware before publishing)

1. **Agensi's actual scanner and MCP delivery.** I cannot upload anything. Real scan results, and how a
   buyer's agent handles the scripts when they arrive through Agensi's MCP rather than from a folder,
   are untested. The standalone-file test above only proves the scripts do not depend on siblings.
2. **Script size.** `audit_page.py` is ~42 KB; Agensi's guideline is "under 20 KB per script so it stays easy
   to review" ([`RESEARCH.md` B1](RESEARCH.md)). It is a guideline, not a documented hard limit, but a
   reviewer may query it, and a buyer's agent has to re-type the file. If the review objects, the check set
   can be split across two scripts (each would still need its own copy of the ~7 KB HTML parser).
3. **Other agents.** Only Claude Code was used. Codex, Cursor, Copilot, Gemini CLI etc. are untested.
4. **Operating systems.** Linux only. The scripts use only the standard library and `python3`; the pipe
   syntax in SKILL.md assumes a POSIX-style shell.
5. **Agensi tools.** The optional "render with a browser tool" step is written as instructions for the
   agent; no Agensi tool could be called from here, so that path was tested only by giving the agent
   pre-rendered HTML (t8/r8).
6. **Sites.** Common blog platforms (WordPress, Ghost…), real SSR frameworks (Next.js) and pages behind
   a CDN/WAF that blocks unknown bots could not be reached from this environment's network allowlist.
   One server (Wikipedia) did return 403 for a sitemap to the skill's user agent; the scripts report
   such cases rather than hiding them.
7. **Very large crawls.** The crawl is capped at 100 pages and was tested up to 5 pages on live sites and
   a few pages on a local server.
