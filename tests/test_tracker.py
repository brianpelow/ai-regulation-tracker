"""Tests for AI Regulation Tracker."""

from tracker.sources import RegulatoryItem, is_ai_relevant, is_horizon_item, AI_KEYWORDS
import datetime
import time

from tracker import sources
from tracker.sources import _is_recent
from tracker.synthesizer import (
    _template_digest,
    feed_health_note,
    find_citations,
    unsupported_citations,
)


def make_item(title: str, summary: str = "", agency: str = "OCC") -> RegulatoryItem:
    return RegulatoryItem(title=title, url="https://example.com", agency=agency, summary=summary)


def test_ai_relevant_detects_model_risk() -> None:
    item = make_item("OCC Issues Guidance on Model Risk Management for AI Systems")
    assert is_ai_relevant(item)


def test_ai_relevant_detects_algorithmic() -> None:
    item = make_item("CFPB Proposes Rule on Algorithmic Credit Decisioning")
    assert is_ai_relevant(item)


def test_ai_relevant_detects_llm() -> None:
    item = make_item("Federal Reserve Examines Large Language Model Use in Banking")
    assert is_ai_relevant(item)


def test_ai_relevant_rejects_unrelated() -> None:
    item = make_item("OCC Releases Annual Report on Community Bank Performance")
    assert not is_ai_relevant(item)


def test_ai_relevant_detects_generative_ai() -> None:
    item = make_item("SEC Issues Staff Bulletin on Generative AI Disclosures")
    assert is_ai_relevant(item)


def test_horizon_detects_proposed_rule() -> None:
    item = make_item("OCC Proposed Rule on AI Model Governance", "Comment period closes March 2026")
    assert is_horizon_item(item)


def test_horizon_detects_rfi() -> None:
    item = make_item("Federal Reserve Request for Information on AI in Banking")
    assert is_horizon_item(item)


def test_horizon_rejects_enforcement() -> None:
    item = make_item("OCC Issues Enforcement Action Against Bank for Model Failures")
    assert not is_horizon_item(item)


def test_template_digest_contains_issue_number() -> None:

    digest = _template_digest([], [], issue_number=7, today=datetime.date(2026, 5, 10))
    assert "Issue #7" in digest


def test_template_digest_contains_agency_items() -> None:

    items = [make_item("AI Governance Proposed Rule", agency="OCC")]
    digest = _template_digest(items, [], issue_number=1, today=datetime.date(2026, 5, 10))
    assert "OCC" in digest


def test_template_digest_contains_footer() -> None:

    digest = _template_digest([], [], issue_number=1, today=datetime.date(2026, 5, 10))
    assert "Brian Pelow" in digest


def test_template_digest_no_items_message() -> None:

    digest = _template_digest([], [], issue_number=1, today=datetime.date(2026, 5, 10))
    assert "No new AI-relevant" in digest


def test_ai_keywords_coverage() -> None:
    assert "model risk" in [k.lower() for k in AI_KEYWORDS]
    assert "SR 26-2" in AI_KEYWORDS
    assert "generative AI" in AI_KEYWORDS
    assert "agentic" in AI_KEYWORDS

# --- Relevance: whole-term matching -------------------------------------------

def test_ai_keyword_does_not_match_inside_words() -> None:
    # These headlines appeared in published digests because "ai" matched
    # inside "said", "Chair", "against" and similar words.
    for title in (
        "Federal Reserve Board announces enforcement action against a bank holding company",
        "Chair says the committee maintained its policy stance",
        "Federal Reserve Board releases results of the Survey of Consumer Finances",
    ):
        assert not is_ai_relevant(make_item(title)), title


def test_ai_acronym_matches_as_a_word() -> None:
    assert is_ai_relevant(make_item("OCC Releases Report on AI Use in Banking"))


def test_sr_26_2_is_relevant() -> None:
    assert is_ai_relevant(make_item("Revised guidance on model risk management (SR 26-2)"))


# --- Recency --------------------------------------------------------------------

def test_recency_excludes_old_and_undated_entries() -> None:
    now = datetime.datetime.now(datetime.timezone.utc)
    cutoff = now - datetime.timedelta(days=7)
    fresh = {"published_parsed": time.gmtime((now - datetime.timedelta(days=1)).timestamp())}
    stale = {"published_parsed": time.gmtime((now - datetime.timedelta(days=40)).timestamp())}
    assert _is_recent(fresh, cutoff)
    assert not _is_recent(stale, cutoff)
    assert not _is_recent({}, cutoff)


# --- No unsupported regulatory claims ---------------------------------------------

def test_template_digest_cites_no_regulation() -> None:
    # The fallback digest must never assert regulatory content of its own.
    today = datetime.date(2026, 12, 13)
    for current in ([], [make_item("Agency publishes report on AI adoption")]):
        digest = _template_digest(current, [], issue_number=216, today=today)
        assert find_citations(digest) == set(), digest


def test_template_digest_never_mentions_rescinded_guidance() -> None:
    digest = _template_digest([], [], issue_number=1, today=datetime.date(2026, 12, 13))
    assert "SR 11-7" not in digest


def test_find_citations_recognizes_common_forms() -> None:
    text = "SR 26-2, OCC Bulletin 2026-13, FIL-15-2026, 12 CFR 1002.9 and Regulation B"
    assert find_citations(text) == {
        "SR 26-2", "OCC Bulletin 2026-13", "FIL-15-2026", "12 CFR 1002.9", "Regulation B",
    }


def test_unsupported_citation_is_detected() -> None:
    items = [make_item("Agencies issue revised model risk guidance", "Issued as SR 26-2.")]
    assert unsupported_citations("Review against SR 26-2.", items) == set()
    assert unsupported_citations("Review against SR 11-7.", items) == {"SR 11-7"}


# --- Feed health --------------------------------------------------------------------

def test_feed_health_names_empty_feeds() -> None:
    sources.FEED_HEALTH.clear()
    sources.FEED_HEALTH.update({"https://a.example/feed": 12, "https://b.example/feed": 0})
    note = feed_health_note()
    assert "https://b.example/feed" in note
    assert "https://a.example/feed" not in note
    sources.FEED_HEALTH.clear()
    assert feed_health_note() == ""


def test_fca_date_format_is_read_as_uk_time() -> None:
    from datetime import datetime, timezone

    from tracker.sources import entry_datetime

    winter = entry_datetime({"published": "Friday, December 11, 2026 - 16:10"})
    summer = entry_datetime({"published": "Friday, July 10, 2026 - 16:10"})
    assert winter == datetime(2026, 12, 11, 16, 10, tzinfo=timezone.utc)
    assert summer == datetime(2026, 7, 10, 15, 10, tzinfo=timezone.utc)
    assert entry_datetime({"published": "sometime last week"}) is None
