# Changelog

## 2026-12-30

### Added
- First architecture decision record: a digest claims only what that day's sources say.
- Security policy.

### Security
- GitHub Actions are pinned to commit hashes, and workflows run with read-only tokens unless a job needs more.
- The dependency lock file is committed, checked in CI and refreshed.

## [Unreleased]

### Fixed
- FCA items were always dropped as undated because the FCA feed writes dates as "Friday, December 11, 2026 - 16:10", which feedparser cannot read. That format is now parsed as UK local time.

## [0.3.0] - 2026-12-13

### Fixed
- FDIC returned no entries because fdic.gov no longer serves its old rss.xml. FDIC press releases and Financial Institution Letters now come from FDIC's GovDelivery feeds.
- SEC returned no entries because the press release feed moved. It now reads sec.gov/news/pressreleases.rss and sends the declared User-Agent that sec.gov requires.
- Feed fetches had no network timeout, so one slow feed could hang the nightly run. Each feed now has a 20-second timeout.

### Added
- scripts/check_feeds.py reports entry count, HTTP status and newest date for every feed. CI runs it on every push and pull request and raises a warning for any empty feed.

## [0.2.0] - 2026-12-13

### Fixed
- Keyword relevance matched substrings, so "AI" matched inside unrelated words. Keywords now match as whole terms; acronyms match case-sensitively.
- The seven-day recency window was computed but never applied. Entries older than seven days, or undated, are now excluded.
- OCC feed URL corrected to occ.gov/rss/occ_news.xml; OCC bulletins feed added.
- LLM model `qwen/qwen3-8b:free` replaced with a three-model fallback chain.

### Removed
- The fixed list of rotating "engineering implications," including a line citing SR 11-7 as current guidance after its rescission on April 17, 2026.

### Added
- Generated digests are rejected if they cite a regulation that no source item contains.
- Digests name any feed that returned no entries.
- Keywords for SR 26-2, OCC 2026-13 and agentic AI.
- CI workflow running lint and tests on every push and pull request.
- Tests: whole-term matching against headlines that were wrongly published, recency, citation detection, fallback text containing no regulatory citation, feed health.

## [0.1.0] - 2026-05-10

### Added
- Nightly agent monitoring 8 regulatory sources
- AI relevance filtering with 25+ keyword patterns
- Horizon detection for proposed rules and comment deadlines
- LLM synthesis via OpenRouter with template fallback
- GitHub Discussions publisher via GraphQL API
- Archive of all digests in repo
- 13 passing tests