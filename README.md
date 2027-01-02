# UK procurement dashboard

A local dashboard for **1,400 Find a Tender notice releases across 1,311 procurement processes**. Filter publication dates and notice tags, then inspect which releases for a process were public at a chosen time.

The importer commits one API page at a time. A recovery check kills it halfway through page eight, restarts it, and compares the finished database with a clean import.

![Publication counts in the bundled sample](results/publications.svg)

## Open the dashboard

Download or clone this repository and open [`results/dashboard.html`](results/dashboard.html) in a browser. It is self-contained and works offline. Group publication dates by day, Monday-start week or calendar month. Click a chart label to filter the sample to that whole UTC period; use **Clear filters** to reset it. **Load a sample process** preserves the historical cutoff and chooses a process with more than one cached release available by that instant. It explains when no such process exists. Previous/Next cached publication moves the cutoff through distinct publication times for the exact process. The matching-notices table supports 25, 50 or 100 results per page with first/last-page navigation, with oldest-first, newest-first and process-ID sorting. CSV export follows the selected sort order. **Multiple matching notices** keeps processes with at least two releases after the other matching filters, rather than implying complete market history. Choose **Exact ID** to exclude partial process matches, or keep **Contains** for discovery. Select a Process ID to inspect its publication history and use exact ID matching for the notices table. Use the Notice ID field for a case-insensitive substring search within the cached notice identifiers. **Export analysis JSON** bundles matching original notice metadata in display order, filter settings and the bounded-sample description for downstream analysis. **Export filtered CSV** downloads every matching notice across all pages. Filters are saved in the address fragment, so a bookmarked view restores its dates, tag, process and historical cutoff. Links shared with another person need their copy of the same offline file. **Latest 7 sample days** and **Latest 30 sample days** set an inclusive UTC date range ending on the latest available notice in the selected publication scope, not today. Historical scope anchors the end date at or before its cutoff and disables the presets when no cutoff or available notice exists. Other filters remain active. Choose **At history cutoff** in Publication scope to apply that inclusive cutoff to matching notices, charts, counts and exports as well. This mode requires an As of value. The default retains all cached publication times for matching filters. History shows elapsed hours between consecutive cached releases, rounded to two decimals. These are sample gaps, not a claim that intervening notices do not exist. Select a history publication time to set its inclusive UTC cutoff, or **Show all cached history** to remove only that cutoff. **Export history CSV** downloads only the selected exact process at its historical cutoff, independently of the date/tag filters used for the matching-notices table.

Exclude tag removes any matching notice carrying that tag, including notices with several tags. Include and exclude choices are bookmarked and apply to matching counts, summaries and exports, independently of exact process history.

Active-filter buttons remove one setting while preserving the others. Clearing an As of value in historical scope leaves the required-cutoff guard in place, rather than exposing later releases.

Restore a saved analysis JSON to reopen its filters on a matching sample. Files with a different/missing fingerprint, unsupported settings or invalid dates are rejected before any settings change. Imported rows never replace cached data.

Every rebuilt HTML page and analysis JSON carries a SHA-256 of its embedded compact ASCII-escaped notice JSON. This identifies the exact exported cache, including process-only exports, rather than claiming coverage of the upstream API.

Export chart counts CSV to reuse selected date-bucket and tag counts with the full filter settings and sample fingerprint. Publication buckets count each matching notice once. Tags can overlap, so tag totals can exceed the notice count.

Print current view uses a readable print layout with the sample fingerprint and filter summary. It explicitly labels the current notice page and the current 20-row process-summary page. Charts and headline totals still describe all matching releases. Use CSV/JSON for complete matching records.

The matching process overview pages through every matching process, ranked by matching release count, 20 per page and exports every matching process to CSV. First/last publications describe the filtered cache, not complete procurement lifetimes. Selecting a process keeps the other filters and uses an exact ID.

## Rebuild

Python 3.12; the importer and exporter use the standard library only.

```sh
python -m procurement.index
python -m procurement.dashboard
python -m procurement.verify
python -m unittest procurement.test_index -v
```

To run the browser check:

```sh
python -m pip install -r requirements-browser.txt
python -m playwright install chromium
python -m unittest procurement.test_dashboard -v
```

Run commands from the repository root. The 14 cached metadata pages are included. `python -m procurement.fetch` can fetch the bounded API window again.

## What is checked

| Check | Result |
|---|---:|
| Cached pages | 14 |
| Unique notice releases | 1,400 |
| Procurement processes | 1,311 |
| Processes with several releases | 76 |
| Historical publication cutoffs checked | 165 |
| Committed pages skipped after restart | 7 |
| Recovered database vs clean import | Same row checksum |

Repeated pages are skipped. Overlapping pages use `(ocid, id)` as the release key. If the same cursor or release identity returns changed content, the page transaction rolls back. These checks protect the stored history.

Publication times are normalised to UTC before comparison. A cutoff includes releases published exactly at that time. History includes every indexed release up to the cutoff; it does not merge their fields into a complete procurement record. The charts count releases, and one release can have several tags.

The browser check compares chart totals and filters with SQLite, tests a historical cutoff and checks the layout at a 390-pixel viewport.

## Files and data

- `procurement/index.py`: SQLite schema, page transactions, history queries and importer CLI.
- `procurement/verify.py`: crash recovery, reverse replay and historical-cutoff checks.
- `procurement/dashboard.py`, `procurement/web/dashboard.html`: HTML exporter and interface.
- `data/tender_index/`: original API URLs and the four indexed fields: `ocid`, `id`, `date`, `tag`.
- `results/metrics.json`: verified counts and database checksum.

The API query covers updates from 1–15 July 2025, limited to its first 14 pages. Publication dates can fall outside that update window. The sample is bounded and does not represent the whole UK procurement market.

Sources: [Find a Tender](https://www.find-tender.service.gov.uk/), [Cabinet Office open contracting](https://www.gov.uk/government/publications/open-contracting), [OCDS releases and records](https://standard.open-contracting.org/latest/en/primer/releases_and_records/).


To redraw the saved figure, install `requirements-plots.txt` and run `python -m procurement.plot`.





Process-frequency diagnostics group each matching process by its matching release count. Process and notice totals are conserved across buckets. CSV retains full-precision shares, the sample fingerprint and current filters. Counts refer only to the selected cached metadata.

Tag-combination diagnostics count each matching notice exactly once, grouping unordered, deduplicated tag sets. The CSV stores the original tag names as a JSON array, full-precision shares, filters and sample identity. This explains overlapping single-tag counts without treating tags as independent releases.

Latest available release per process chooses one cached release at the publication-scope cutoff before applying date, tag, notice and activity filters. Equal publication times use the lexicographically greatest notice ID. Older matching releases never replace a newer non-matching release. This bookmarked view does not merge fields or imply complete process state; exact process history remains unchanged.

Cached-history diagnostics show tag-set additions/removals and elapsed hours between consecutive releases of the exact process at its cutoff. CSV preserves both source notice IDs, publication times, full-precision gaps, cutoff and sample fingerprint. These are metadata differences, not stage transitions or evidence of continuous coverage.

Undo last filter change restores one previous filter configuration, including the historical scope and cutoff. It also reverses Clear filters or a chart/process drilldown. Duplicate browser input/change events do not overwrite the saved configuration. Undo is page-local, does not modify cached records and is cleared after use or reload.


Publication charts always order UTC buckets chronologically, including the latest-release-per-process view. Notice-table sorting remains independent of chart order.

Notice matching offers case-insensitive Contains or Exact ID search. Exact search excludes partial identifiers, remains scoped by the other filters, and is included in bookmarks, analysis JSON, restore and undo. A notice ID alone is not treated as a globally unique release identity; the process ID is retained in exports.

Select a Notice ID to inspect its original indexed metadata and navigate within the matching order without changing filters. Single-notice JSON retains the composite process/notice identity, original four fields, active filters and sample fingerprint. Inspection is page-local and clears when the release no longer matches. It does not fetch full tender documents.

Published after (UTC) adds an exclusive publication lower bound. With historical publication scope, matching releases fall in `(after, As of]` before other filters are applied. The setting is bookmarked, exported, restored and undoable. Exact process history continues to use only its inclusive cutoff, independently of matching-table filters.

Shortlist up to 20 inspected processes for side-by-side matching release counts and first/last publications. IDs survive filter changes while statistics recompute from the current matching population, including historical scope. Zero is shown when no release matches. CSV includes filters and sample identity. Clear filters keeps the list. Save it before reloading the page.

Matching-notice and exact-history CSV files retain their original four columns and add the sample SHA-256, export scope and query settings JSON to each record. Matching exports record all active matching filters. History exports record only the exact process and inclusive cutoff, since other matching filters do not constrain history.

In **Matching process overview**, choose **Add** beside a process to compare it without leaving the current page. You can remove it from either table. Once 20 processes are selected, remove one to enable new additions.

**Save shortlist JSON** stores the ordered process IDs and sample fingerprint locally. **Merge saved shortlist** adds new IDs in file order, skips duplicates and keeps your current filters. A different sample, unknown ID or combined list over 20 leaves the current selection unchanged. Files contain identifiers, so review them before sharing.

Expand **Matching shortlisted notices** to compare the underlying releases across all notice pages. **Export shortlisted notices CSV** preserves the visible sort order, active filters, sample fingerprint and IDs of the processes represented in the export. For historical analysis choose **At history cutoff**. A missing cutoff then leaves the list of releases empty and disables the download.

Open **Matching shortlisted notices** and choose a notice ID to inspect its original indexed fields or export JSON. **Back to shortlisted notices** returns keyboard focus to the list without changing filters or pages.

Use **Compare tags by process** to spot differences across shortlisted processes. Each bar is scaled to the largest cell in the current view. A notice tagged both award and contract counts once in each column. Tags with no matching releases disappear.

**Undo last shortlist change** restores the previous list in its original order after an addition, removal, clear or merge. It keeps the current filters and recalculates matching counts. The undo history lasts for one change in the current tab and resets on reload.

**Shortlist this page** adds all new processes on the current process page in display order. Existing entries stay in place. If the page exceeds the available spaces, add individual rows instead. One undo reverses the whole addition.

Expand **Shortlist activity by UTC day** to see whether a burst of notices came from several processes or multiple publications for one process. Switch the count without changing the selection. Choose a day to set both date filters, then undo the filter change to return.

**Changes between matching shortlisted notices** compares successive matches within each process in UTC order, regardless of display sorting. Export the added and removed tags with the time gap, active filters and source fingerprint. A filtered pair may span hidden releases. Latest-only mode has no pairs.

Use **Show matching pairs** to isolate added, removed, changed or unchanged tags. A replacement appears in both the added and removed views. Filtering happens after pairing, so it cannot create new neighbours. The local control affects the changes table and its CSV only.

Choose **Compare** beside a notice pair to see both UTC timestamps and complete tag lists, including unchanged tags. The cards stack on narrow screens. **Back to pair** returns keyboard focus to the same comparison. Changes to the filters or shortlist clear the cards.

In **Compare tags by process**, choose **Export tag counts CSV** for one row per shortlisted ID. Tag columns use the original tag codes. Use **Matching notices** for the total because notices can have several tags. Zero-match IDs stay in the export when another process matches. The file includes the current filters and sample fingerprint.

### Follow one process across the filtered notice list

Select **Multiple matching notices**, then open a Notice ID. Use **Earlier in this process** or **Later in this process** to skip unrelated releases across pages. These controls follow UTC publication time even in the newest-first view, with Notice ID resolving ties. Only current matches are reachable. The process position is relative to those matches, so it can differ from the full cached history.

The inspector compares the selected notice with its preceding match, showing elapsed hours and the tags added or removed. Filters can skip intervening releases. “No earlier matching notice” does not establish that this was the first publication.

Selecting a Notice ID moves keyboard focus to the inspector. **Show in matching table** opens the page containing the inspected release and focuses its Notice ID, even after moving across pages or changing the page size. It preserves the current filters and sorting.

Choose **Open process history at this publication** in the inspector to set the exact process and inclusive UTC cutoff together. History includes all cached releases for that process up to that instant. The matching table keeps its other filters, so a multiple-notice filter may leave it empty at the first publication. Use **Undo last filter change** to restore the previous view.

### Prioritise matching processes

In **Matching process overview**, order by the latest matching publication to find recent activity or by the time between first and last match to investigate longer spans. The order applies to the process CSV and page shortlist, leaving notice order unchanged. This is a local display setting. Reset restores count order. A matching span only covers the filtered sample.

Expand **Longest gaps between matching notices** for up to ten intervals across all matching processes, independent of shortlist membership. Open the later ID to check the preceding release and tag changes. A filtered gap may include excluded publications, so it cannot establish inactivity or delay.

### Audit matching publication gaps

Open **Longest gaps between matching notices** and export the full ranking. The CSV includes both notice IDs, UTC times, unrounded hours, tag changes, filters and the sample hash. Filters can exclude intervening publications. The time between matches is not a procurement delay.

Use the duration chart to isolate short updates or long gaps before exporting. Boundaries belong to the higher band, so a gap of exactly 72 hours falls into **72 h or more**. The chart retains all matching pairs for comparison.

Set **Notice tags before and after** to tender → tenderUpdate to compare the time between these matching releases. The chart, ranking and CSV use the selected tag sets. A transition resets if a new search leaves no such pairs.
