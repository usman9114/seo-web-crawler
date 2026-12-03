"""Security: HTTPS, mixed content, headers. These are security findings, not Google ranking factors."""

from __future__ import annotations

from seo_audit.checks import finding, page_check, site_check
from seo_audit.context import PageContext, SiteContext
from seo_audit.models import Finding, Severity
from seo_audit.urls import SRC

CRITICAL, WARNING, INFO = Severity.CRITICAL, Severity.WARNING, Severity.INFO
_ACTIVE = {"script", "iframe", "object", "embed"}


@page_check("https-used", category="security", title="Served over HTTPS", source=SRC["page_exp"])
def https_used(ctx: PageContext) -> list[Finding] | None:
    if ctx.fetch.status is None:
        return None
    if ctx.is_https:
        return []
    return [
        finding(
            CRITICAL,
            f"Final URL is not HTTPS: {ctx.final_url}.",
            "Browsers label HTTP pages 'Not secure', and Google's page-experience guidance points to serving HTTPS pages.",
            "Install a TLS certificate and 301-redirect all HTTP URLs to HTTPS.",
            SRC["page_exp"],
        )
    ]


@page_check("mixed-content", category="security", title="Mixed content", source=SRC["mixed"])
def mixed_content(ctx: PageContext) -> list[Finding] | None:
    if ctx.page is None or ctx.fetch.status != 200 or not ctx.is_https:
        return None
    active = [u for tag, _, u in ctx.page.http_resources if tag in _ACTIVE or (tag == "link")]
    passive = [u for tag, _, u in ctx.page.http_resources if tag not in _ACTIVE and tag != "link"]
    out: list[Finding] = []
    if active:
        out.append(
            finding(
                CRITICAL,
                f"{len(active)} active resource(s) loaded over HTTP on an HTTPS page, e.g. {active[0]}.",
                "Active mixed content (scripts, stylesheets, iframes) 'interacts with the page as a whole' and is blocked by most browsers, breaking the page.",
                "Load every resource over https:// (or protocol-relative paths).",
                SRC["mixed"],
                examples=active[:5],
            )
        )
    if passive:
        out.append(
            finding(
                WARNING,
                f"{len(passive)} passive resource(s) (images/media) loaded over HTTP, e.g. {passive[0]}.",
                "Passive mixed content is upgraded or blocked depending on the browser and weakens the secure-page indicator.",
                "Serve media over https://.",
                SRC["mixed"],
                examples=passive[:5],
            )
        )
    return out


@page_check("hsts", category="security", title="Strict-Transport-Security", source=SRC["hsts"])
def hsts(ctx: PageContext) -> list[Finding] | None:
    if ctx.fetch.status is None or not ctx.is_https:
        return None
    v = ctx.header.get("strict-transport-security", "")
    if not v:
        return [
            finding(
                INFO,
                "No Strict-Transport-Security header.",
                "HSTS tells browsers to use HTTPS only, preventing downgrade attacks and extra http→https redirects.",
                "Send Strict-Transport-Security: max-age=<seconds>; includeSubDomains once all subdomains support HTTPS.",
                SRC["hsts"],
            )
        ]
    if "max-age" not in v.lower():
        return [
            finding(
                INFO,
                f"HSTS header lacks max-age ('{v}').",
                "max-age is required for the header to have an effect.",
                "Add max-age=<seconds>.",
                SRC["hsts"],
            )
        ]
    return []


@page_check(
    "security-headers", category="security", title="Basic security headers", source=SRC["csp"]
)
def security_headers(ctx: PageContext) -> list[Finding] | None:
    if ctx.fetch.status is None or ctx.page is None:
        return None
    h = ctx.header
    missing = []
    if h.get("x-content-type-options", "").lower() != "nosniff":
        missing.append(("X-Content-Type-Options: nosniff", SRC["nosniff"]))
    if "content-security-policy" not in h:
        missing.append(("Content-Security-Policy", SRC["csp"]))
    if "referrer-policy" not in h:
        missing.append(("Referrer-Policy", SRC["referrer"]))
    if not missing:
        return []
    return [
        finding(
            INFO,
            "Missing recommended header(s): " + ", ".join(m for m, _ in missing) + ".",
            "These harden the site against MIME sniffing, XSS/injection and referrer leakage. Security best practice - not a Google ranking factor.",
            "Add the headers at your web server/CDN. Start CSP in report-only mode.",
            missing[0][1],
            missing=[m for m, _ in missing],
        )
    ]


@page_check(
    "legacy-security-headers",
    category="security",
    title="Obsolete security headers",
    source=SRC["xxss"],
)
def legacy_headers(ctx: PageContext) -> list[Finding] | None:
    if ctx.fetch.status is None:
        return None
    h = ctx.header
    out: list[Finding] = []
    if "x-xss-protection" in h:
        out.append(
            finding(
                INFO,
                f"X-XSS-Protection header present ('{h['x-xss-protection']}').",
                "MDN lists it as deprecated and non-standard; modern browsers rely on a strong Content-Security-Policy instead.",
                "Remove it (or set 0) and use CSP.",
                SRC["xxss"],
            )
        )
    if "x-frame-options" in h and "frame-ancestors" not in h.get("content-security-policy", ""):
        out.append(
            finding(
                INFO,
                "X-Frame-Options is used without CSP frame-ancestors.",
                "MDN: X-Frame-Options is superseded by CSP's frame-ancestors directive.",
                "Add frame-ancestors to your CSP (keep X-Frame-Options for old browsers if needed).",
                SRC["xfo"],
            )
        )
    return out


@site_check(
    "https-redirect", category="security", title="HTTP redirects to HTTPS", source=SRC["page_exp"]
)
def https_redirect(sc: SiteContext) -> list[Finding] | None:
    r = sc.site.http_redirects_to_https
    if r is None:
        return None
    if r:
        return []
    return [
        finding(
            WARNING,
            f"http://{sc.site.host}/ does not redirect to HTTPS.",
            "Two live versions of every URL split signals and leave visitors on an insecure connection.",
            "301-redirect all http:// URLs to their https:// equivalents.",
            SRC["page_exp"],
        )
    ]
