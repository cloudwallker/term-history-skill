# term-history

### A Codex skill for tracing terms, sources, and trends

**Investigate a term's earliest verifiable records and spread, examine peaks within a specified trend source and time range, and keep an evidence report you can resume and extend.** Supports Google Trends and generic CSV imports; investigation reports are written in Chinese by default.

English | [中文](README_ZH.md)

[Get started](#get-started) · [Examples](#examples) · [Data limits](#data-limits)

![Term-history research workflow](docs/images/cartoon-infographic.png)

## Get started

Open this repository in Codex and ask:

```text
Use $term-history to investigate the origin of the anime character Takamatsu Tomori.
Verify sources for the earliest public introduction and first appearance.
```

The skill lives in `.agents/skills/term-history/`. If it does not appear in the skill picker, reopen the project or start a new session. You can also explicitly ask Codex to read that directory's `SKILL.md`. The session needs web search and page-reading tools; browser assistance is optional.

The local data tools use the Python 3.9+ standard library. Research and web retrieval use the current Codex session's tools and allowance.

```sh
python -X utf8 .agents/skills/term-history/scripts/term_history.py --help
```

## Results and continued research

Each investigation is stored in `runs/<run_id>/`: `investigation.json` contains the complete record, `report.md` is the readable report, and `trends/` holds imported CSV files and SVG charts. `runs/` is ignored by Git.

- **Earliest known record:** cite verified, meaning-matched evidence and preserve date precision. An archive timestamp establishes that a record existed no later than that date.
- **Spread:** show evidence identifiers and verification status; a repost does not automatically establish the original source.
- **Trend results:** require real time-series data and identify the platform, region, range, and metric. Missing evidence is reported as insufficient data.
- **Continue:** preserve evidence, search logs, and conclusion versions. Adding trend data does not require repeating the origin investigation.

```text
Use $term-history to continue the previous Takamatsu Tomori investigation in runs.
Use $term-history to add my Google Trends CSV to this investigation report.
```

Each round defaults to at most 18 queries, 24 page visits, and a soft 600-second budget. Tool waits can exceed the time target. On reaching a limit, the skill summarizes the current findings so another round can continue. The skill enforces the budget using its log; the scripts still allow already-completed visits to be recorded.

## Trend data

Import an official Google Trends chart CSV or a `date,value` CSV with source metadata. For a multi-term Google CSV, specify the column name. See the [operations guide](.agents/skills/term-history/references/operations.md) for commands and JSON examples.

Indexes from different platforms are not combined, and search-result counts are not used as a popularity metric. Zero, missing values, and `<1` remain distinct; missing data is not filled with zero. Weekly and monthly bins retain their full intervals, and all tied peaks are kept. Query boundaries must fully contain the bins. Incomplete data cannot establish a term's most popular day across the internet.

Access to a term in Baidu Index depends on the account and page. This project does not depend on a free Baidu API or automatic CSV export. Automatic Google CSV downloads also depend on the current browser session; a manually supplied export can be used.

## Examples

- The [research report](examples/live-report.md) shows bounded searches, candidates, and follow-up work. The separate [synthetic trend example](examples/synthetic-run/report.md) demonstrates a curve and tied peaks.
- Actual investigation outputs stay in local `runs/` and are not automatically published as project examples.

## Data limits

The result is the earliest verifiable record found in the current search, not proof that the entire internet has been searched. Chinese word forms, foreign-language concepts, and new internet meanings are investigated separately. Date conflicts, deleted posts, inaccessible pages, and missing citation links remain visible in the report. Validating evidence fields does not independently verify the source's facts.

The project combines a Codex skill with local data tools, connected by a shared record format for investigation, trend imports, and report generation.

## Command-line usage

Run `term_history.py evidence RUN --status verified` to print matching source records as JSON in collection order. Omit the status to export all evidence.

Browse evidence by date. A source dated only to a month or year is included if its possible interval overlaps the query. Undated evidence IDs are listed separately.

```console
python .agents/skills/term-history/scripts/term_history.py chronology examples/synthetic-run --from-date 2020 --to-date 2025
```

Use `--matching-meaning` on `evidence` or `chronology` to exclude unrelated senses. Both commands accept `--status verified`, and the timeline applies the same filters to undated sources.

Repeat `--query` on `evidence` or `chronology` to search titles and excerpts. For example, `--query blog --query 术语` requires both terms in the same source. Search ignores case and character width, and respects status, sense and date filters.

Use `chronology --earliest N` to inspect the first N dated sources after applying all filters. Ties are ordered by the end of each possible date interval, then by source ID. All matching undated IDs stay visible for follow-up.

```console
python .agents/skills/term-history/scripts/term_history.py chronology examples/synthetic-run --earliest 3
```
