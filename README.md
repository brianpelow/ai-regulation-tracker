# ai-regulation-tracker

> Nightly agent that reads OCC, Federal Reserve, CFPB, FDIC, SEC, FCA and ECB feeds, plus EU AI Act news, for AI-relevant regulatory developments. Published daily to GitHub Discussions.

**Correction, December 2026.** Thirty digests between May 17 and December 7 told readers to review against "current SR 11-7 expectations." SR 11-7 was rescinded on April 17, 2026 and replaced by SR 26-2 / OCC Bulletin 2026-13. See [How this tracker failed, and what changed](#how-this-tracker-failed-and-what-changed).

![Tracker](https://github.com/brianpelow/ai-regulation-tracker/actions/workflows/tracker.yml/badge.svg)

## Follow this repo

**Star and watch this repo** to receive daily AI regulatory intelligence in your GitHub notifications.

Browse past digests in [Discussions](https://github.com/brianpelow/ai-regulation-tracker/discussions) or the [archive/](./archive/) directory.

## What it monitors

| Source | What it tracks |
|--------|---------------|
| OCC | News releases and bulletins |
| Federal Reserve | All press releases, which include interagency guidance announcements |
| CFPB | Automated decisioning, algorithmic credit, adverse action |
| FDIC | AI in banking, model risk, technology guidance |
| SEC | AI disclosures, algorithmic trading, model governance |
| FCA | AI guidance, model risk, algorithmic accountability |
| ECB | AI in banking supervision, model risk, stress testing |
| EU AI Act | News coverage via Hacker News search; not an official EU feed |

## What it produces

Each digest contains:

- **New This Week** -- AI-relevant items published by monitored sources in the last seven days
- **On the Horizon** -- Upcoming comment deadlines, effective dates, proposed rules
- **Engineering Implication** -- One sentence drawn from that day's items, written by a language model and checked before publishing. When no model is available, the digest says so and makes no claim of its own.
- **Source health** -- Any feed that returned no entries is named, so a quiet digest is not mistaken for full coverage.

## Why this matters

The regulatory landscape for AI in regulated industries is moving faster than most engineering organizations can track. An institution that misses a key guidance update or comment deadline faces examination risk, litigation exposure, and competitive disadvantage.

This tracker ensures engineering leaders in regulated financial services have daily visibility into the regulatory developments that affect how they build and govern AI systems.

## How this tracker failed, and what changed

Four defects let the tracker publish confident, wrong content for seven months.

The relevance filter matched keywords as substrings, so "AI" matched inside "said", "Chair" and "against". Replaying every headline the tracker ever published through the corrected filter keeps none of them as AI-relevant by headline.

The seven-day window was computed and never applied, so "New This Week" carried items more than a month old.

When the language model was unavailable, the digest rotated in one of seven fixed "engineering implications." One of them cited SR 11-7 as current guidance after it had been rescinded. Nothing checked that list against the world.

In 215 digests, no item from the OCC, FDIC, SEC, FCA or ECB ever appeared; every item came from the CFPB or the Federal Reserve. The OCC feed address was wrong. The new source-health line will show whether the others are reachable.

The fixes are structural rather than editorial. Keywords match as whole terms. Entries older than seven days, or with no date, are excluded. The fixed list is gone. Generated text that names a regulation absent from the day's sources is rejected, and a test fails the build if the fallback digest cites any regulation at all. Each digest names the feeds that returned nothing. The model call uses a fallback chain and logs which model wrote the digest.

The lesson is the same one this portfolio keeps relearning: a scheduled agent that publishes every night is making a claim every night, and a claim needs an artifact behind it.

## Related work

| Document | The argument |
|----------|-------------|
| [ai-governance-framework](https://github.com/brianpelow/ai-governance-framework) | Why 1:1 replay of every AI decision is paramount to staying in business |
| [integrated-strategy](https://github.com/brianpelow/integrated-strategy) | How platform, org, and governance fit together |
| [platform-engineering-thesis](https://github.com/brianpelow/platform-engineering-thesis) | Platform engineering is the prerequisite for AI in regulated industries |

## License

Apache 2.0