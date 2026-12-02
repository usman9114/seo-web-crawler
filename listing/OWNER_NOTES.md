# Notes for the owner (not for publication)

## Manual steps (I did none of these)

1. Read the Agensi Terms yourself (note the governing-law clause, section 13) and create your account.
2. Decide free or paid. Paid needs a payout method (Stripe Connect or USDC on Solana) and an identity
   check; free needs neither.
3. Choose a licence for this repository (there is no LICENSE file) and decide whether the public
   GitHub copy stays public. A free public copy competes with a paid listing.
4. Upload `dist-skill/seo-audit-skill.zip` (top folder `seo-audit-skill/`, 30 KB).
5. Check the permissions Agensi auto-detects and the security-scan result against `TESTING.md`
   (section "Security-scan self-check"). The real scanner was never run; its behaviour is UNCONFIRMED.
6. Fill the form from `LISTING.md`; upload the three screenshots in `listing/screenshots/`.
7. Decide about script size: `audit_page.py` is about 42 KB and Agensi's guideline is under 20 KB per
   script (UNCONFIRMED whether it is enforced). Splitting it would break the "scripts cannot import each
   other" constraint, so I left it single-file and documented the trade-off.
8. Review PR #1 and merge it yourself if you are happy. The default branch is `master`, not `main`.
9. Publish. Agensi review is by a person, "usually 24-48 hours" (as stated in their docs).

## Optional Agensi tools: starting prices seen on 2 Dec 2026

Only for deciding whether to attach tools; listing text must not state prices and the skill does not.
Firecrawl crawl $0.026 per 10 pages, map $0.0065 per call, extract $0.0026 per call; ScrapeGraphAI
scrape-to-Markdown $0.0052 per call; Tavily crawl $0.0312 per 10 results. Browserbase price UNCONFIRMED.
The skill's scripts cannot call tools; only the agent can, and `SKILL.md` tells it to state the cost first.

## Honest caveats

- Testing used one agent (Claude Code) on 12 runs; other agents, OSes and Python versions beyond 3.9-3.13
  are not tested.
- Live outputs change as sites change; the sample reports are from 2 Dec 2026.
