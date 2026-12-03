"""AI-search related checks: crawler rules in robots.txt and llms.txt status.

Everything here is ``info`` and nothing affects the score. Blocking an AI crawler is a legitimate
choice (training vs search vs user-initiated fetching are separate tokens), and the benefit of
llms.txt is unproven (Google says its Search ignores it). See RESEARCH.md A9.
"""

from __future__ import annotations

from seo_audit.checks import finding, site_check
from seo_audit.context import SiteContext
from seo_audit.models import Finding, Severity
from seo_audit.robots import RobotsTxt
from seo_audit.urls import SRC

INFO = Severity.INFO

# token, vendor, purpose (vendor wording summarised), source
AI_CRAWLERS: list[tuple[str, str, str, str]] = [
    ("GPTBot", "OpenAI", "training of generative AI models", SRC["openai_bots"]),
    ("OAI-SearchBot", "OpenAI", "ChatGPT search results", SRC["openai_bots"]),
    (
        "ChatGPT-User",
        "OpenAI",
        "user-initiated fetches (robots.txt may not apply)",
        SRC["openai_bots"],
    ),
    ("ClaudeBot", "Anthropic", "training data collection", SRC["anthropic_bots"]),
    ("Claude-SearchBot", "Anthropic", "search result quality", SRC["anthropic_bots"]),
    ("Claude-User", "Anthropic", "user-initiated fetches", SRC["anthropic_bots"]),
    (
        "Google-Extended",
        "Google",
        "control token for Gemini training/grounding use (not a separate crawler)",
        SRC["crawlers"],
    ),
    ("PerplexityBot", "Perplexity", "search indexing", SRC["perplexity_bots"]),
    ("Perplexity-User", "Perplexity", "user-initiated fetches", SRC["perplexity_bots"]),
    ("Applebot", "Apple", "Spotlight/Siri/Safari search", SRC["apple_bots"]),
    (
        "Applebot-Extended",
        "Apple",
        "opt-out of training Apple foundation models",
        SRC["apple_bots"],
    ),
]


def crawler_status(robots: RobotsTxt | None, token: str) -> str:
    """'allowed', 'blocked' or 'partially restricted' for ``token`` (from robots.txt)."""
    if robots is None:
        return "allowed (no robots.txt)"
    group = robots.group_for(token)
    if group is None:
        return "allowed (no matching rule)"
    explicit = robots.explicit_group(token)
    if not robots.allowed(token, "/"):
        return "blocked" + ("" if explicit else " (via User-agent: *)")
    if any(not r.allow for r in group.rules):
        return "partially restricted" + ("" if explicit else " (via User-agent: *)")
    return "allowed" + ("" if explicit else " (via User-agent: *)")


@site_check(
    "ai-crawler-rules",
    category="ai-search",
    title="AI crawler rules in robots.txt",
    source=SRC["openai_bots"],
)
def ai_crawler_rules(sc: SiteContext) -> list[Finding] | None:
    info = sc.site.robots
    if info is None or info.server_error:
        return None
    robots = info.robots
    table = {
        t: {"vendor": v, "purpose": p, "status": crawler_status(robots, t), "source": s}
        for t, v, p, s in AI_CRAWLERS
    }
    lines = "; ".join(f"{t}: {d['status']}" for t, d in table.items())
    return [
        finding(
            INFO,
            "AI crawler status from robots.txt - " + lines + ".",
            "Training bots (GPTBot, ClaudeBot, Google-Extended, Applebot-Extended), search bots (OAI-SearchBot, Claude-SearchBot, PerplexityBot, Applebot) and user-initiated fetchers are separate tokens: each vendor says the settings are independent. Blocking is a business decision, not an error; blocking search bots can reduce visibility in those products.",
            "Decide per token. Example: allow OAI-SearchBot and Claude-SearchBot but disallow GPTBot and ClaudeBot to opt out of training only.",
            SRC["openai_bots"],
            crawlers=table,
        )
    ]


@site_check(
    "llms-txt",
    category="ai-search",
    title="llms.txt (status reported, not scored)",
    source=SRC["ai_features"],
    debated=True,
)
def llms_txt(sc: SiteContext) -> list[Finding] | None:
    present = sc.site.llms_txt.present
    return [
        finding(
            INFO,
            f"/llms.txt {'is present' if present else 'is not present'}.",
            "DEBATED. llms.txt is a proposal (llmstxt.org), not a standard. Google states its Search 'doesn't use' such files and that creating one 'will neither harm nor help your site's visibility or rankings in Google Search'. Whether other AI products read it is not confirmed by their documentation reviewed for this tool.",
            "Optional. Publish one only if you want to help agent/developer tooling that reads it (e.g. documentation sites); don't expect SEO gains.",
            SRC["ai_features"],
            present=present,
        )
    ]
