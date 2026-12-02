"""Transparent scoring.

    score = 100 - sum(deductions), floored at 0

* Only ``critical`` (15 points) and ``warning`` (5 points) findings deduct. ``info`` never does.
* Findings from checks marked *debated* never deduct.
* A site-wide check deducts its full weight when it reports a problem.
* A per-page check deducts ``weight x (pages affected / pages the check applied to)``, so a problem
  on 1 of 20 crawled pages costs 1/20 of what the same problem on every page costs.
* The deduction for one check is taken once, at its worst severity (not once per finding).

The score is a prioritisation aid, not a Google metric: Google publishes no such score.
"""

from __future__ import annotations

from dataclasses import dataclass

from seo_audit.models import Finding, Severity

WEIGHTS = {Severity.CRITICAL: 15.0, Severity.WARNING: 5.0, Severity.INFO: 0.0}

METHOD = (
    "Score = 100 minus deductions. Critical findings deduct 15 points, warnings 5, info 0. A site-wide "
    "problem deducts the full amount; a per-page problem deducts the amount multiplied by the share "
    "of audited pages affected. Each check is counted once, at its worst severity. Debated checks "
    "never deduct. Floor 0. This is a prioritisation aid, not a Google metric."
)


@dataclass(frozen=True)
class Deduction:
    check_id: str
    severity: Severity
    scope: str
    affected: int
    evaluated: int
    points: float

    def to_dict(self) -> dict[str, object]:
        return {
            "check": self.check_id, "severity": self.severity.value, "scope": self.scope,
            "affected": self.affected, "evaluated": self.evaluated, "points": round(self.points, 2),
        }  # fmt: skip


@dataclass(frozen=True)
class Score:
    value: int
    deductions: list[Deduction]
    method: str = METHOD

    def to_dict(self) -> dict[str, object]:
        return {
            "value": self.value,
            "method": self.method,
            "deductions": [d.to_dict() for d in self.deductions],
        }


def compute_score(
    findings: list[Finding],
    scopes: dict[str, str],
    evaluated: dict[str, int],
    debated: set[str],
) -> Score:
    """``scopes`` maps check id -> "page"/"site"; ``evaluated`` maps check id -> pages it applied to."""
    worst: dict[str, Severity] = {}
    urls: dict[str, set[str]] = {}
    for f in findings:
        if f.id in debated or f.debated or WEIGHTS[f.severity] == 0:
            continue
        cur = worst.get(f.id)
        if cur is None or f.severity.rank < cur.rank:
            worst[f.id] = f.severity
        urls.setdefault(f.id, set()).add(f.url)
    deductions: list[Deduction] = []
    for cid, sev in worst.items():
        scope = scopes.get(cid, "page")
        if scope == "site":
            affected = evaluated_n = 1
            points = WEIGHTS[sev]
        else:
            evaluated_n = max(evaluated.get(cid, 0), len(urls[cid]), 1)
            affected = len(urls[cid])
            points = WEIGHTS[sev] * affected / evaluated_n
        deductions.append(Deduction(cid, sev, scope, affected, evaluated_n, points))
    deductions.sort(key=lambda d: -d.points)
    value = max(0, round(100 - sum(d.points for d in deductions)))
    return Score(value, deductions)


def grade(value: int) -> str:
    return "good" if value >= 90 else "needs work" if value >= 70 else "poor"
