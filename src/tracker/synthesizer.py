"""Digest synthesizer for AI Regulation Tracker.

Two rules govern everything this module publishes:

1. Nothing regulatory is asserted unless a source item for that day carries it.
   Earlier versions rotated a fixed list of "engineering implications" into
   digests whenever the LLM was unavailable. One of those lines cited SR 11-7
   as current guidance for months after SR 26-2 rescinded it. The fixed list is
   gone. The fallback digest now lists sources and makes no claims of its own.

2. LLM output is checked before it is published. Any regulatory citation in the
   generated text that does not appear in the day's source items causes the
   digest to fall back to the deterministic template.
"""

from __future__ import annotations

import re
from datetime import date

from tracker.sources import FEED_HEALTH, RegulatoryItem

# Free models rate-limit and lose free status without warning, so no single
# model is load-bearing. Tried in order; the first success wins.
# Named free models were withdrawn without notice (December 2026: every model
# this portfolio named had zero provider endpoints). openrouter/free selects an
# available free model per request; the resolved model is logged.
MODEL_CHAIN: tuple[str, ...] = ("openrouter/free",)

COVERAGE = (
    "OCC, Federal Reserve, CFPB, FDIC, SEC, FCA and ECB feeds, plus EU AI Act news"
)

FOOTER = (
    f"*AI Regulation Tracker reads {COVERAGE} nightly. It reports what those sources "
    "published; it is not legal or compliance advice. Published by "
    "[Brian Pelow](https://github.com/brianpelow).*"
)

NO_IMPLICATION = (
    "No implication is generated when the digest is built without a language model. "
    "Read the linked sources directly."
)

# Identifiers that name a specific regulatory instrument. Any of these in
# generated text must also appear in the source items it was generated from.
CITATION_PATTERN = re.compile(
    r"\bSR\s?\d{2}-\d{1,2}\b"
    r"|\bOCC(?:\s+Bulletin)?\s+\d{4}-\d{1,3}\b"
    r"|\bFIL-\d{1,3}-\d{4}\b"
    r"|\bCircular\s+\d{4}-\d{1,2}\b"
    r"|\b\d{1,2}\s+CFR\s+(?:[Pp]art\s+)?\d+(?:\.\d+)?\b"
    r"|\bRegulation\s+[A-Z]{1,2}\b"
    r"|\bRegulation\s+\(EU\)\s+\d{4}/\d+\b",
)


def find_citations(text: str) -> set[str]:
    """Return the regulatory identifiers named in text, whitespace-normalized."""
    return {" ".join(m.group(0).split()) for m in CITATION_PATTERN.finditer(text)}


def unsupported_citations(generated: str, items: list[RegulatoryItem]) -> set[str]:
    """Citations in generated text that no source item contains."""
    source_text = " ".join(f"{i.title} {i.summary}" for i in items)
    supported = find_citations(source_text)
    return find_citations(generated) - supported


def feed_health_note() -> str:
    """A line naming feeds that returned nothing, or an empty string."""
    empty = [url for url, count in FEED_HEALTH.items() if count == 0]
    if not empty:
        return ""
    return "Sources that returned no entries this run: " + ", ".join(empty) + "."


def generate_digest(
    current: list[RegulatoryItem],
    horizon: list[RegulatoryItem],
    api_key: str,
    issue_number: int,
) -> str:
    """Generate the daily regulatory digest."""
    today = date.today()

    if api_key and (current or horizon):
        generated = _llm_digest(current, horizon, api_key, issue_number, today)
        if generated:
            return generated
    return _template_digest(current, horizon, issue_number, today)


def _llm_digest(
    current: list[RegulatoryItem],
    horizon: list[RegulatoryItem],
    api_key: str,
    issue_number: int,
    today: date,
) -> str | None:
    """Return a checked LLM digest, or None to fall back to the template."""
    try:
        from openai import OpenAI
    except ImportError:
        return None

    client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=api_key)
    prompt = _build_prompt(current, horizon, issue_number, today)

    for model in MODEL_CHAIN:
        try:
            response = client.chat.completions.create(
                model=model,
                max_tokens=700,
                messages=[{"role": "user", "content": prompt}],
                extra_body={"transforms": ["middle-out"]},
            )
        except Exception as e:  # rate limit, provider error, model withdrawn
            print(f"[synthesizer] {model} failed: {e}")
            continue

        content = response.choices[0].message.content or ""
        content = re.sub(r"<think>[\s\S]*?</think>", "", content).strip()
        if not content:
            continue

        unsupported = unsupported_citations(content, current + horizon)
        if unsupported:
            print(
                f"[synthesizer] {model} cited {sorted(unsupported)} with no source; "
                "using the template digest"
            )
            return None

        resolved = getattr(response, "model", None) or model
        print(f"[synthesizer] digest written by {resolved}")
        return _append_footer(content)

    return None


def _build_prompt(
    current: list[RegulatoryItem],
    horizon: list[RegulatoryItem],
    issue_number: int,
    today: date,
) -> str:
    current_text = "\n".join(
        f"- [{i.agency}] {i.title}: {i.summary[:200]}" for i in current
    ) or "No new AI-relevant regulatory developments today."
    horizon_text = "\n".join(
        f"- [{i.agency}] {i.title}" for i in horizon
    ) or "No upcoming deadlines or proposed rules identified."

    return f"""You are writing the AI Regulation Tracker digest #{issue_number} for {today.strftime('%B %d, %Y')}.

Audience: engineering leaders in regulated financial services.

Rules you must follow:
- Describe only the items listed below. Do not add regulations, guidance, dates or facts that are not in them.
- Do not name any regulation, SR letter, bulletin or rule unless it appears in the items below.
- If an item's relevance to AI is unclear from its text, say so rather than guessing.

New developments:
{current_text}

Upcoming items:
{horizon_text}

Write the digest with exactly this structure and nothing after it:

## AI Regulation Tracker -- {today.strftime('%B %d, %Y')} -- Issue #{issue_number}

### New This Week
[For each development: agency, what happened, why it matters for engineering teams. 1-2 sentences each. If there are none, say so.]

### On the Horizon
[Upcoming deadlines, effective dates, proposed rules from the items above. If none, say so.]

### Engineering Implication
[One specific sentence drawn from this week's items only. If the items do not support one, write: No specific implication this cycle.]"""


def _append_footer(body: str) -> str:
    lines = [body.rstrip(), ""]
    note = feed_health_note()
    if note:
        lines.extend([note, ""])
    lines.extend(["---", FOOTER])
    return "\n".join(lines)


def _template_digest(
    current: list[RegulatoryItem],
    horizon: list[RegulatoryItem],
    issue_number: int,
    today: date,
) -> str:
    lines = [
        f"## AI Regulation Tracker -- {today.strftime('%B %d, %Y')} -- Issue #{issue_number}",
        "",
        "### New This Week",
    ]

    if current:
        for item in current[:5]:
            lines.append(f"- **[{item.agency}]** [{item.title}]({item.url})")
    else:
        lines.append("No new AI-relevant regulatory developments identified today across monitored sources.")

    lines.extend(["", "### On the Horizon"])

    if horizon:
        for item in horizon[:3]:
            lines.append(f"- **[{item.agency}]** [{item.title}]({item.url})")
    else:
        lines.append("No upcoming comment deadlines or proposed rules identified this cycle.")

    lines.extend(["", "### Engineering Implication"])
    lines.append(NO_IMPLICATION if (current or horizon) else "No items this cycle.")

    return _append_footer("\n".join(lines))
