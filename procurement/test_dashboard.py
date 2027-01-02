"""Browser checks for the standalone procurement dashboard."""
from collections import Counter
import csv
from datetime import datetime
import tempfile
import json
import os
from pathlib import Path
import sqlite3
import unittest

from playwright.sync_api import sync_playwright

DASHBOARD = Path("results/dashboard.html")
DB = Path("results/notices.sqlite3")


class DashboardTest(unittest.TestCase):
    def test_filters_and_publication_cutoff(self):
        with sqlite3.connect(DB) as db:
            rows = db.execute("SELECT published, tags FROM release").fetchall()
            date_counts = Counter(timestamp[:10] for timestamp, _ in rows)
            tag_counts = Counter(tag for _, tags in rows for tag in json.loads(tags))
            proc = db.execute(
                "SELECT ocid, MIN(published) FROM release GROUP BY ocid HAVING COUNT(*)>1 ORDER BY ocid LIMIT 1"
            ).fetchone()
            total, = db.execute("SELECT COUNT(DISTINCT ocid) FROM release").fetchone()
            history, = db.execute(
                "SELECT COUNT(*) FROM release WHERE ocid=? AND published<=?", proc
            ).fetchone()
        with sync_playwright() as playwright:
            executable = os.environ.get("CHROMIUM_EXECUTABLE")
            browser = playwright.chromium.launch(executable_path=executable, args=["--no-sandbox"])
            page = browser.new_page(viewport={"width": 390, "height": 844})
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(DASHBOARD.resolve().as_uri())
            self.assertEqual(page.locator("#release-count").inner_text(), f"{len(rows):,}")
            self.assertEqual(page.locator("#process-count").inner_text(), f"{total:,}")
            self.assertEqual(page.locator("#dates .row").count(), len(date_counts))
            self.assertEqual(page.locator("#tags .row").count(), len(tag_counts))
            day = sorted(date_counts)[0]
            page.get_by_role("button", name=f"Filter by {day}").click()
            self.assertEqual(page.locator("#release-count").inner_text(), f"{date_counts[day]:,}")
            page.locator("#from").fill("")
            page.locator("#to").fill("")
            tag = tag_counts.most_common(1)[0][0]
            page.get_by_role("button", name=f"Filter by {tag}", exact=True).click()
            self.assertEqual(page.locator("#release-count").inner_text(), f"{tag_counts[tag]:,}")
            page.locator("#tag").select_option("")
            page.locator("#process").evaluate("(field, value) => { field.value = value; field.dispatchEvent(new Event('input', {bubbles: true})); }", proc[0])
            self.assertEqual(page.locator("#process").input_value(), proc[0])
            page.locator("#asof").fill(proc[1][:19])
            self.assertEqual(page.locator("#history tr").count(), history)
            page.get_by_role("button", name="Load a sample process").click()
            self.assertTrue(page.locator("#process").input_value())
            self.assertEqual(page.locator("#tag").input_value(), "")
            self.assertEqual(datetime.fromisoformat(page.locator("#asof").input_value()), datetime.fromisoformat(proc[1][:19]))
            self.assertTrue(page.evaluate("visibleHistory.every(row => Date.parse(row.time) <= Date.parse(id('asof').value + 'Z'))"))
            page.get_by_role("button", name="Clear filters").click()
            self.assertEqual(page.locator("#release-count").inner_text(), f"{len(rows):,}")
            page.locator("#process").fill("no-such-process")
            self.assertEqual(page.locator("#release-count").inner_text(), "0")
            self.assertEqual(page.locator("#status").inner_text(), "No notices match these filters.")
            page.get_by_role("button", name="Clear filters").click()
            self.assertEqual(page.evaluate("document.documentElement.scrollWidth"), 390)
            page.set_viewport_size({"width": 1440, "height": 900})
            self.assertEqual(page.evaluate("document.documentElement.scrollWidth"), 1440)
            self.assertEqual(errors, [])
            browser.close()

    def test_csv_export_matches_visible_notices(self):
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                executable_path=os.environ.get("CHROMIUM_EXECUTABLE"), args=["--no-sandbox"])
            page = browser.new_page(accept_downloads=True, viewport={"width": 390, "height": 844})
            page.goto(DASHBOARD.resolve().as_uri())
            with tempfile.TemporaryDirectory() as root:
                def download_rows():
                    with page.expect_download() as pending:
                        page.get_by_role("button", name="Export filtered CSV").click()
                    path = Path(root) / "export.csv"
                    pending.value.save_as(path)
                    with path.open(encoding="utf-8-sig", newline="") as stream:
                        return list(csv.reader(stream))
                rows = download_rows()
                self.assertEqual(rows[0], ["Process ID", "Notice ID", "Published UTC", "Tags", "Sample SHA-256", "Export scope", "Query settings JSON"])
                self.assertTrue(all(len(row[4]) == 64 and row[5] == "matching notices" for row in rows[1:]))
                self.assertEqual(len(rows) - 1, int(page.locator("#release-count").inner_text().replace(",", "")))
                process = rows[1][0]
                page.locator("#process").fill(process)
                selected = download_rows()[1:]
                self.assertTrue(selected)
                self.assertTrue(all(row[0] == process for row in selected))
                self.assertEqual(len(selected), int(page.locator("#release-count").inner_text().replace(",", "")))
                page.locator("#process").fill("no-such-process")
                self.assertTrue(page.locator("#export").is_disabled())
                self.assertEqual(page.evaluate('csvField(\'a,"b"\')'), '"a,""b"""')
                self.assertEqual(page.evaluate('csvField("=1+1")'), '"\'=1+1"')
            browser.close()


    def test_notice_pages_and_process_selection(self):
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                executable_path=os.environ.get("CHROMIUM_EXECUTABLE"), args=["--no-sandbox"])
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.goto(DASHBOARD.resolve().as_uri())
            self.assertEqual(page.locator("#notices tr").count(), 25)
            self.assertTrue(page.locator("#previous").is_disabled())
            first = page.locator("#notices tr").first.inner_text()
            page.locator("#next").click()
            self.assertNotEqual(page.locator("#notices tr").first.inner_text(), first)
            self.assertTrue(page.locator("#page-status").inner_text().startswith("26"))
            process = page.locator("#notices .process-link").first.inner_text()
            page.locator("#notices .process-link").first.click()
            self.assertEqual(page.locator("#process").input_value(), process)
            self.assertTrue(page.locator("#previous").is_disabled())
            self.assertTrue(all(x == process for x in page.locator("#notices .process-link").all_text_contents()))
            self.assertEqual(page.evaluate("document.documentElement.scrollWidth"), 390)
            browser.close()

    def test_bookmarked_filters_restore_and_clear(self):
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                executable_path=os.environ.get("CHROMIUM_EXECUTABLE"), args=["--no-sandbox"])
            page = browser.new_page()
            page.goto(DASHBOARD.resolve().as_uri() + "#tag=tender&process=ocds")
            self.assertEqual(page.locator("#tag").input_value(), "tender")
            self.assertEqual(page.locator("#process").input_value(), "ocds")
            page.locator("#from").fill("2025-07-01")
            self.assertIn("from=2025-07-01", page.url)
            page.reload()
            self.assertEqual(page.locator("#from").input_value(), "2025-07-01")
            self.assertEqual(page.locator("#tag").input_value(), "tender")
            page.get_by_role("button", name="Clear filters").click()
            self.assertNotIn("#", page.url)
            self.assertEqual(page.locator("#release-count").inner_text(), "1,400")
            browser.close()

    def test_reversed_dates_explain_empty_results(self):
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                executable_path=os.environ.get("CHROMIUM_EXECUTABLE"), args=["--no-sandbox"])
            page = browser.new_page()
            page.goto(DASHBOARD.resolve().as_uri())
            page.locator("#from").fill("2025-07-15")
            page.locator("#to").fill("2025-07-01")
            self.assertIn("start date is after", page.locator("#status").inner_text())
            self.assertEqual(page.locator("#from").get_attribute("aria-invalid"), "true")
            self.assertTrue(page.locator("#export").is_disabled())
            page.get_by_role("button", name="Clear filters").click()
            self.assertEqual(page.locator("#from").get_attribute("aria-invalid"), "false")
            self.assertEqual(page.locator("#release-count").inner_text(), "1,400")
            browser.close()

    def test_latest_sample_date_shortcuts(self):
        from datetime import datetime, timedelta
        with sqlite3.connect(DB) as db:
            latest, = db.execute("SELECT MAX(published) FROM release").fetchone()
        last = latest[:10]
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                executable_path=os.environ.get("CHROMIUM_EXECUTABLE"), args=["--no-sandbox"])
            page = browser.new_page()
            page.goto(DASHBOARD.resolve().as_uri())
            for days, button in [(7, "#latest-week"), (30, "#latest-month")]:
                page.locator(button).click()
                first = (datetime.fromisoformat(last) - timedelta(days=days-1)).date().isoformat()
                self.assertEqual(page.locator("#from").input_value(), first)
                self.assertEqual(page.locator("#to").input_value(), last)
                with sqlite3.connect(DB) as db:
                    expected, = db.execute("SELECT COUNT(*) FROM release WHERE substr(published,1,10) BETWEEN ? AND ?", (first,last)).fetchone()
                self.assertEqual(page.locator("#release-count").inner_text(), f"{expected:,}")
            browser.close()

    def test_history_csv_respects_exact_process_and_cutoff(self):
        with sqlite3.connect(DB) as db:
            process, cutoff = db.execute("SELECT ocid,MIN(published) FROM release GROUP BY ocid HAVING COUNT(*)>1 ORDER BY ocid LIMIT 1").fetchone()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                executable_path=os.environ.get("CHROMIUM_EXECUTABLE"), args=["--no-sandbox"])
            page = browser.new_page(accept_downloads=True)
            page.goto(DASHBOARD.resolve().as_uri())
            self.assertTrue(page.locator("#export-history").is_disabled())
            page.locator("#process").fill(process)
            page.locator("#asof").fill(cutoff[:19])
            with page.expect_download() as pending:
                page.locator("#export-history").click()
            with tempfile.TemporaryDirectory() as root:
                path = Path(root)/"history.csv"
                pending.value.save_as(path)
                with path.open(encoding="utf-8-sig", newline="") as stream:
                    rows = list(csv.DictReader(stream))
            self.assertEqual(len(rows), page.locator("#history tr").count())
            self.assertTrue(rows)
            self.assertTrue(all(row["Process ID"] == process for row in rows))
            self.assertTrue(all(datetime.fromisoformat(row["Published UTC"]) <= datetime.fromisoformat(cutoff) for row in rows))
            browser.close()

    def test_notice_search_is_case_insensitive_and_bookmarked(self):
        with sqlite3.connect(DB) as db:
            notice, = db.execute("SELECT id FROM release ORDER BY published,id LIMIT 1").fetchone()
            expected, = db.execute("SELECT COUNT(*) FROM release WHERE lower(id) LIKE ?", ("%"+notice.lower()+"%",)).fetchone()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                executable_path=os.environ.get("CHROMIUM_EXECUTABLE"), args=["--no-sandbox"])
            page = browser.new_page()
            page.goto(DASHBOARD.resolve().as_uri())
            page.locator("#notice").fill(notice.upper())
            self.assertEqual(page.locator("#release-count").inner_text(), f"{expected:,}")
            self.assertIn("notice=", page.url)
            page.reload()
            self.assertEqual(page.locator("#notice").input_value(), notice.upper())
            page.get_by_role("button", name="Clear filters").click()
            self.assertEqual(page.locator("#notice").input_value(), "")
            self.assertEqual(page.locator("#release-count").inner_text(), "1,400")
            browser.close()

    def test_sorting_preserves_counts_and_bookmarked_choice(self):
        with sqlite3.connect(DB) as db:
            newest, = db.execute("SELECT MAX(published) FROM release").fetchone()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                executable_path=os.environ.get("CHROMIUM_EXECUTABLE"), args=["--no-sandbox"])
            page = browser.new_page()
            page.goto(DASHBOARD.resolve().as_uri())
            page.locator("#next").click()
            page.locator("#sort").select_option("latest")
            self.assertEqual(page.locator("#notices tr").first.locator("td").first.inner_text(), newest.replace("T", " ")[:19])
            self.assertEqual(page.locator("#release-count").inner_text(), "1,400")
            self.assertTrue(page.locator("#previous").is_disabled())
            page.reload()
            self.assertEqual(page.locator("#sort").input_value(), "latest")
            page.locator("#sort").select_option("process")
            ids = page.locator("#notices .process-link").all_text_contents()
            self.assertEqual(ids, sorted(ids))
            browser.close()


    def test_exact_process_matching(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=["--no-sandbox"])
            page = browser.new_page()
            page.goto(DASHBOARD.resolve().as_uri())
            process = page.locator("#notices .process-link").first.inner_text()
            page.locator("#process").fill(process.upper())
            page.locator("#process-match").select_option("exact")
            self.assertGreater(page.locator("#notices tr").count(), 0)
            page.reload()
            self.assertEqual(page.locator("#process-match").input_value(), "exact")
            page.locator("#process").fill(process[:-1])
            self.assertEqual(page.locator("#release-count").inner_text(), "0")
            browser.close()

    def test_multiple_matching_notices(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=["--no-sandbox"])
            page = browser.new_page()
            page.goto(DASHBOARD.resolve().as_uri())
            page.locator("#activity").select_option("repeat")
            self.assertEqual(page.locator("#process-count").inner_text(), "76")
            page.reload()
            self.assertEqual(page.locator("#activity").input_value(), "repeat")
            page.locator("#notice").fill("no-such-notice")
            self.assertEqual(page.locator("#release-count").inner_text(), "0")
            browser.close()

    def test_page_size_and_boundary_navigation(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=["--no-sandbox"])
            page = browser.new_page(viewport={"width":390,"height":844})
            page.goto(DASHBOARD.resolve().as_uri())
            page.locator("#page-size").select_option("100")
            self.assertEqual(page.locator("#notices tr").count(),100)
            page.locator("#last-page").click()
            self.assertTrue(page.locator("#next").is_disabled())
            self.assertTrue(page.locator("#page-status").inner_text().startswith("1,301"))
            page.locator("#first-page").click()
            self.assertTrue(page.locator("#previous").is_disabled())
            self.assertEqual(page.evaluate("document.documentElement.scrollWidth"),390)
            browser.close()

    def test_monthly_chart_drilldown(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=["--no-sandbox"])
            page = browser.new_page()
            page.goto(DASHBOARD.resolve().as_uri())
            page.locator("#date-group").select_option("month")
            page.locator("#dates button").first.click()
            self.assertTrue(page.locator("#from").input_value().endswith("-01"))
            self.assertGreater(page.locator("#notices tr").count(),0)
            page.reload()
            self.assertEqual(page.locator("#date-group").input_value(),"month")
            browser.close()

    def test_history_time_sets_and_clears_cutoff(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=["--no-sandbox"])
            page = browser.new_page()
            page.goto(DASHBOARD.resolve().as_uri())
            page.locator("#sample").click()
            total = page.locator("#history tr").count()
            page.locator("#history button").first.click()
            self.assertTrue(page.locator("#asof").input_value())
            self.assertLessEqual(page.locator("#history tr").count(),total)
            page.locator("#clear-cutoff").click()
            self.assertEqual(page.locator("#history tr").count(),total)
            browser.close()

    def test_observed_history_gaps(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=["--no-sandbox"])
            page = browser.new_page()
            page.goto(DASHBOARD.resolve().as_uri())
            page.locator("#sample").click()
            rows = page.locator("#history tr")
            self.assertEqual(rows.first.locator("td").last.inner_text(),"—")
            first = rows.nth(0).locator("td").first.inner_text()
            second = rows.nth(1).locator("td").first.inner_text()
            hours = (datetime.fromisoformat(second)-datetime.fromisoformat(first)).total_seconds()/3600
            self.assertAlmostEqual(float(rows.nth(1).locator("td").last.inner_text()),hours,places=2)
            browser.close()

    def test_analysis_json_preserves_filter_context(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=["--no-sandbox"])
            page = browser.new_page(accept_downloads=True)
            page.goto(DASHBOARD.resolve().as_uri())
            page.locator("#tag").select_option("tender")
            with page.expect_download() as pending:
                page.locator("#export-analysis").click()
            with tempfile.TemporaryDirectory() as root:
                path = Path(root)/"analysis.json"
                pending.value.save_as(path)
                payload = json.loads(path.read_text())
            self.assertEqual(payload["filters"]["tag"],"tender")
            self.assertEqual(len(payload["matching_notices"]),int(page.locator("#release-count").inner_text().replace(",","")))
            self.assertTrue(all("tender" in row["tag"] for row in payload["matching_notices"]))
            browser.close()

    def test_matching_scope_obeys_inclusive_history_cutoff(self):
        with sqlite3.connect(DB) as db:
            cutoff, = db.execute("SELECT MIN(published) FROM release").fetchone()
            count, = db.execute("SELECT COUNT(*) FROM release WHERE published<=?",(cutoff,)).fetchone()
        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=["--no-sandbox"])
            page = browser.new_page()
            page.goto(DASHBOARD.resolve().as_uri())
            page.locator("#scope").select_option("cutoff")
            self.assertTrue(page.locator("#export").is_disabled())
            page.locator("#asof").fill(cutoff[:19])
            self.assertEqual(page.locator("#release-count").inner_text(),f"{count:,}")
            page.reload()
            self.assertEqual(page.locator("#scope").input_value(),"cutoff")
            self.assertEqual(page.locator("#release-count").inner_text(),f"{count:,}")
            browser.close()


    def test_process_overview_and_summary_download(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"])
            page=browser.new_page(accept_downloads=True)
            page.goto(DASHBOARD.resolve().as_uri())
            self.assertEqual(page.locator("#process-summary tr").count(),20)
            with page.expect_download() as download:
                page.locator("#export-processes").click()
            with tempfile.TemporaryDirectory() as root:
                path=Path(root)/"processes.csv"
                download.value.save_as(path)
                with path.open(encoding="utf-8-sig",newline="") as stream:rows=list(csv.DictReader(stream))
            self.assertEqual(len(rows),1311)
            self.assertEqual(sum(int(row["Matching releases"]) for row in rows),1400)
            page.locator("#process-summary button").first.click()
            self.assertEqual(page.locator("#process-match").input_value(),"exact")
            browser.close()

    def test_excluded_tags_and_bookmarks(self):
        with sqlite3.connect(DB) as db:
            expected=sum("tender" not in json.loads(tags) for (tags,) in db.execute("SELECT tags FROM release"))
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"])
            page=browser.new_page()
            page.goto(DASHBOARD.resolve().as_uri())
            page.locator("#exclude-tag").select_option("tender")
            self.assertEqual(page.locator("#release-count").inner_text(),f"{expected:,}")
            page.reload()
            self.assertEqual(page.locator("#exclude-tag").input_value(),"tender")
            page.locator("#tag").select_option("tender")
            self.assertIn("both included and excluded",page.locator("#status").inner_text())
            self.assertEqual(page.locator("#release-count").inner_text(),"0")
            browser.close()

    def test_cutoff_navigation_and_sample_preserves_boundary(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"])
            page=browser.new_page()
            page.goto(DASHBOARD.resolve().as_uri())
            page.locator("#sample").click()
            page.locator("#earlier-cutoff").click()
            latest=page.locator("#asof").input_value()
            self.assertTrue(page.locator("#later-cutoff").is_disabled())
            page.locator("#earlier-cutoff").click()
            self.assertLess(page.locator("#asof").input_value(),latest)
            page.locator("#later-cutoff").click()
            self.assertEqual(page.locator("#asof").input_value(),latest)
            page.locator("#sample").click()
            self.assertEqual(page.locator("#asof").input_value(),latest)
            browser.close()

    def test_clear_individual_filter_keeps_cutoff_guard(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"])
            page=browser.new_page()
            page.goto(DASHBOARD.resolve().as_uri())
            page.locator("#tag").select_option("tender")
            page.locator("#sort").select_option("latest")
            page.get_by_role("button",name="Clear filter: Notice tag",exact=True).click()
            self.assertEqual(page.locator("#sort").input_value(),"latest")
            page.locator("#scope").select_option("cutoff")
            page.locator("#asof").fill("2025-07-01T00:00")
            page.get_by_role("button",name="Clear filter: History cutoff UTC",exact=True).click()
            self.assertEqual(page.locator("#scope").input_value(),"cutoff")
            self.assertEqual(page.locator("#release-count").inner_text(),"0")
            self.assertIn("Set As of",page.locator("#status").inner_text())
            browser.close()

    def test_embedded_sample_fingerprint_is_visible(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"])
            page=browser.new_page(viewport={"width":390,"height":844})
            page.goto(DASHBOARD.resolve().as_uri())
            digest=page.evaluate("sourceInfo.sha256")
            self.assertEqual(len(digest),64)
            self.assertIn(digest,page.locator("#source-info").inner_text())
            self.assertEqual(page.evaluate("document.documentElement.scrollWidth"),390)
            browser.close()

    def test_saved_analysis_file_round_trip_and_mismatch(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"])
            page=browser.new_page(accept_downloads=True)
            page.goto(DASHBOARD.resolve().as_uri())
            page.locator("#tag").select_option("tender")
            with page.expect_download() as download:
                page.locator("#export-analysis").click()
            with tempfile.TemporaryDirectory() as root:
                path=Path(root)/"analysis.json"
                download.value.save_as(path)
                page.locator("#reset").click()
                page.locator("#restore-analysis").set_input_files(path)
                page.wait_for_function("id('restore-status').textContent.startsWith('Restored')")
                self.assertEqual(page.locator("#tag").input_value(),"tender")
                payload=json.loads(path.read_text())
                payload["sample"]["sha256"]="wrong"
                path.write_text(json.dumps(payload))
                page.locator("#restore-analysis").set_input_files(path)
                page.wait_for_function("id('restore-status').textContent.includes('different')")
                self.assertEqual(page.locator("#tag").input_value(),"tender")
            browser.close()

    def test_chart_count_csv_conserves_publications(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"])
            page=browser.new_page(accept_downloads=True)
            page.goto(DASHBOARD.resolve().as_uri())
            page.locator("#date-group").select_option("month")
            with page.expect_download() as download:
                page.locator("#export-aggregates").click()
            with tempfile.TemporaryDirectory() as root:
                path=Path(root)/"counts.csv"
                download.value.save_as(path)
                with path.open(encoding="utf-8-sig",newline="") as stream:rows=list(csv.DictReader(stream))
            dates=[row for row in rows if row["Series"]=="publication"]
            self.assertEqual(sum(int(row["Matching notices"]) for row in dates),1400)
            self.assertTrue(all(row["Period start UTC"].endswith("-01") for row in dates))
            self.assertTrue(all(len(row["Sample SHA-256"])==64 for row in rows))
            browser.close()

    def test_print_layout_labels_the_current_notice_page(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"])
            page=browser.new_page()
            page.goto(DASHBOARD.resolve().as_uri())
            page.locator("#next").click()
            page.emulate_media(media="print")
            self.assertTrue(page.locator("#print-note").is_visible())
            self.assertIn("26–50",page.locator("#print-note").inner_text())
            self.assertFalse(page.locator(".filters").is_visible())
            self.assertEqual(page.locator("#notices tr").count(),25)
            document=page.pdf(format="A4",print_background=True)
            self.assertTrue(document.startswith(b"%PDF-"))
            self.assertGreater(len(document),1000)
            browser.close()


    def test_notice_process_link_uses_exact_matching(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page()
            page.goto(DASHBOARD.resolve().as_uri())
            selected=page.locator("#notices .process-link").first.inner_text()
            page.locator("#notices .process-link").first.click()
            self.assertEqual(page.locator("#process-match").input_value(),"exact")
            self.assertEqual(page.locator("#process").input_value(),selected)
            self.assertTrue(all(x==selected for x in page.locator("#notices .process-link").all_text_contents()))
            browser.close()

    def test_process_frequency_conserves_filtered_counts(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page()
            page.goto(DASHBOARD.resolve().as_uri())
            self.assertEqual(sum(int(x) for x in page.locator("#frequency td:nth-child(2)").all_text_contents()),1311)
            self.assertEqual(sum(int(x) for x in page.locator("#frequency td:nth-child(3)").all_text_contents()),1400)
            page.locator("#tag").select_option("tender")
            self.assertEqual(sum(int(x) for x in page.locator("#frequency td:nth-child(3)").all_text_contents()),int(page.locator("#release-count").inner_text().replace(",","")))
            browser.close()

    def test_process_pagination_reaches_last_rank(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page(viewport={"width":390,"height":844})
            page.goto(DASHBOARD.resolve().as_uri())
            page.locator("#process-last").click()
            self.assertEqual(page.locator("#process-summary tr").count(),11)
            self.assertIn("1301–1311",page.locator("#process-summary-status").inner_text())
            self.assertTrue(page.locator("#process-next").is_disabled())
            page.locator("#tag").select_option("tender")
            self.assertIn("Showing 1–",page.locator("#process-summary-status").inner_text())
            self.assertEqual(page.evaluate("document.documentElement.scrollWidth"),390)
            browser.close()

    def test_tag_combinations_partition_notices(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page()
            page.goto(DASHBOARD.resolve().as_uri())
            self.assertEqual(sum(int(x) for x in page.locator("#combinations td:nth-child(2)").all_text_contents()),1400)
            self.assertEqual(page.locator("#combinations td:nth-child(2)").first.inner_text(),"778")
            page.locator("#exclude-tag").select_option("award")
            self.assertEqual(sum(int(x) for x in page.locator("#combinations td:nth-child(2)").all_text_contents()),int(page.locator("#release-count").inner_text().replace(",","")))
            browser.close()

    def test_latest_release_view_obeys_cutoff_and_restores(self):
        with sqlite3.connect(DB) as db:
            cutoff,=db.execute("SELECT MIN(published) FROM release").fetchone()
            expected,=db.execute("SELECT COUNT(DISTINCT ocid) FROM release WHERE published<=?",(cutoff,)).fetchone()
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page()
            page.goto(DASHBOARD.resolve().as_uri())
            page.locator("#release-view").select_option("latest")
            self.assertEqual(page.locator("#release-count").inner_text(),"1,311")
            page.locator("#scope").select_option("cutoff");page.locator("#asof").fill(cutoff[:19])
            self.assertEqual(page.locator("#release-count").inner_text(),f"{expected:,}")
            page.reload();self.assertEqual(page.locator("#release-view").input_value(),"latest")
            page.locator("#reset").click();self.assertEqual(page.locator("#release-count").inner_text(),"1,400")
            browser.close()

    def test_history_diagnostics_respect_exact_cutoff(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page()
            page.goto(DASHBOARD.resolve().as_uri())
            page.locator("#sample").click()
            self.assertEqual(page.locator("#history-diagnostics tr").count(),page.locator("#history tr").count()-1)
            page.locator("#history button").first.click()
            self.assertEqual(page.locator("#history-diagnostics tr").count(),0)
            self.assertTrue(page.locator("#export-history-diagnostics").is_disabled())
            browser.close()

    def test_filter_undo_restores_context_after_reset(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page()
            page.goto(DASHBOARD.resolve().as_uri())
            self.assertTrue(page.locator("#undo-filters").is_disabled())
            page.locator("#tag").select_option("tender")
            page.locator("#scope").select_option("cutoff")
            page.locator("#asof").fill("2025-07-01T00:00")
            expected=page.locator("#release-count").inner_text()
            page.locator("#reset").click();page.locator("#undo-filters").click()
            self.assertEqual(page.locator("#tag").input_value(),"tender")
            self.assertEqual(page.locator("#scope").input_value(),"cutoff")
            self.assertEqual(page.locator("#asof").input_value(),"2025-07-01T00:00")
            self.assertEqual(page.locator("#release-count").inner_text(),expected)
            self.assertTrue(page.locator("#undo-filters").is_disabled())
            browser.close()

    def test_latest_sample_days_anchor_to_history_scope(self):
        with sqlite3.connect(DB) as db:
            cutoff,=db.execute("SELECT MIN(published) FROM release").fetchone()
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page()
            page.goto(DASHBOARD.resolve().as_uri())
            page.locator("#scope").select_option("cutoff")
            self.assertTrue(page.locator("#latest-week").is_disabled())
            page.locator("#asof").fill(cutoff[:19]);page.locator("#latest-week").click()
            self.assertEqual(page.locator("#to").input_value(),cutoff[:10])
            self.assertGreater(int(page.locator("#release-count").inner_text().replace(",","")),0)
            page.locator("#latest-month").click()
            self.assertEqual((datetime.fromisoformat(page.locator("#to").input_value())-datetime.fromisoformat(page.locator("#from").input_value())).days,29)
            browser.close()


    def test_latest_release_date_chart_is_chronological(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page()
            page.goto(DASHBOARD.resolve().as_uri());page.locator("#release-view").select_option("latest")
            for group in ["","week","month"]:
                page.locator("#date-group").select_option(group)
                labels=page.locator("#dates button").all_text_contents()
                self.assertEqual(labels,sorted(labels))
                self.assertEqual(sum(int(x.replace(",","")) for x in page.locator("#dates .row span").all_text_contents()),1311)
            browser.close()

    def test_exact_notice_search_restores_and_excludes_prefixes(self):
        with sqlite3.connect(DB) as db:
            notice,=db.execute("SELECT id FROM release ORDER BY published,id LIMIT 1").fetchone()
            expected,=db.execute("SELECT COUNT(*) FROM release WHERE lower(id)=?",(notice.lower(),)).fetchone()
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page()
            page.goto(DASHBOARD.resolve().as_uri());page.locator("#notice").fill(notice.upper());page.locator("#notice-match").select_option("exact")
            self.assertEqual(page.locator("#release-count").inner_text(),str(expected))
            page.reload();self.assertEqual(page.locator("#notice-match").input_value(),"exact")
            page.locator("#notice").fill(notice[:-1]);self.assertEqual(page.locator("#release-count").inner_text(),"0")
            browser.close()

    def test_notice_inspector_exports_original_metadata_and_clears(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page(accept_downloads=True)
            page.goto(DASHBOARD.resolve().as_uri())
            chosen=page.locator("#notices .notice-link").first.inner_text();page.locator("#notices .notice-link").first.click()
            self.assertIn(chosen,page.locator("#inspection-status").inner_text())
            with page.expect_download() as download:page.locator("#export-notice").click()
            with tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/"notice.json";download.value.save_as(path);payload=json.loads(path.read_text())
            self.assertEqual(payload["release"]["id"],chosen);self.assertNotIn("time",payload["release"])
            self.assertEqual(len(payload["sample_sha256"]),64)
            page.locator("#notice").fill("no-such-notice");self.assertTrue(page.locator("#export-notice").is_disabled())
            self.assertEqual(page.locator("#notice-json").inner_text(),"")
            browser.close()

    def test_exclusive_lower_and_inclusive_upper_publication_bounds(self):
        with sqlite3.connect(DB) as db:
            first,second=[row[0] for row in db.execute("SELECT DISTINCT published FROM release ORDER BY published LIMIT 2")]
            expected,=db.execute("SELECT COUNT(*) FROM release WHERE published>? AND published<=?",(first,second)).fetchone()
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page()
            page.goto(DASHBOARD.resolve().as_uri());page.locator("#published-after").fill(first[:19]);page.locator("#scope").select_option("cutoff");page.locator("#asof").fill(second[:19])
            self.assertEqual(page.locator("#release-count").inner_text(),str(expected))
            page.reload();self.assertEqual(page.locator("#published-after").input_value(),first[:16] if first[17:19]=="00" else first[:19])
            page.locator("#asof").fill(first[:19]);self.assertEqual(page.locator("#release-count").inner_text(),"0")
            browser.close()

    def test_empty_process_export_remains_usable(self):
        from procurement.dashboard import export
        with tempfile.TemporaryDirectory() as folder, sync_playwright() as pw:
            path=Path(folder)/"empty.html";export(DB,path,process_id="no-such-process-in-cache")
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page();errors=[]
            page.on("pageerror",lambda error:errors.append(str(error)));page.goto(path.as_uri())
            self.assertEqual(page.locator("#release-count").inner_text(),"0")
            self.assertTrue(page.locator("#export").is_disabled());self.assertTrue(page.locator("#latest-week").is_disabled())
            self.assertTrue(page.locator("#next").is_disabled());self.assertTrue(page.locator("#inspection-next").is_disabled())
            page.locator("#sample").click();self.assertIn("No process",page.locator("#history-status").inner_text())
            self.assertEqual(errors,[]);browser.close()

    def test_combined_latest_scope_export_matches_independent_sql(self):
        with sqlite3.connect(DB) as db:
            times=[row[0] for row in db.execute("SELECT DISTINCT published FROM release ORDER BY published")]
            lower,cutoff=times[0],times[len(times)*3//4]
            query="""WITH available AS (
              SELECT ocid,id,published,payload,
              ROW_NUMBER() OVER (PARTITION BY ocid ORDER BY published DESC,id DESC) AS position
              FROM release WHERE published<=?
            ) SELECT payload FROM available WHERE position=1 AND published>? ORDER BY published DESC,id,ocid"""
            expected=[json.loads(row[0]) for row in db.execute(query,(cutoff,lower))]
            expected=[row for row in expected if "award" in row["tag"] and "contractUpdate" not in row["tag"]]
        self.assertTrue(expected)
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page(accept_downloads=True)
            page.goto(DASHBOARD.resolve().as_uri());page.locator("#release-view").select_option("latest")
            page.locator("#scope").select_option("cutoff");page.locator("#asof").fill(cutoff[:19])
            page.locator("#published-after").fill(lower[:19]);page.locator("#tag").select_option("award")
            page.locator("#exclude-tag").select_option("contractUpdate");page.locator("#sort").select_option("latest")
            self.assertEqual(page.locator("#release-count").inner_text(),f"{len(expected):,}")
            with page.expect_download() as download:page.locator("#export").click()
            with tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/"combined.csv";download.value.save_as(path)
                with path.open(encoding="utf-8-sig",newline="") as stream:actual=list(csv.DictReader(stream))
            self.assertEqual([(row["Process ID"],row["Notice ID"]) for row in actual],[(row["ocid"],row["id"]) for row in expected])
            browser.close()

    def test_publication_timestamp_control_fits_mobile_width(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page(viewport={"width":390,"height":844})
            page.goto(DASHBOARD.resolve().as_uri());page.locator("#published-after").fill("2025-07-08T13:45:12")
            bounds=page.locator("#published-after").bounding_box()
            self.assertGreater(bounds["width"],250)
            self.assertLessEqual(bounds["x"]+bounds["width"],390)
            self.assertEqual(page.evaluate("document.documentElement.scrollWidth"),390)
            browser.close()

    def test_shortlist_persists_ids_but_counts_only_matching_releases(self):
        with sqlite3.connect(DB) as db:
            processes=[row[0] for row in db.execute("SELECT DISTINCT ocid FROM release ORDER BY ocid LIMIT 2")]
            expected=sum(db.execute("SELECT COUNT(*) FROM release WHERE ocid=?",(process,)).fetchone()[0] for process in processes)
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page()
            page.goto(DASHBOARD.resolve().as_uri())
            for process in processes:
                page.locator("#process").fill(process);page.locator("#process-match").select_option("exact")
                self.assertTrue(all(text.strip()==process for text in page.locator("#notices td:nth-child(2)").all_text_contents()))
                page.locator("#notices .notice-link").first.click()
                self.assertEqual(json.loads(page.locator("#notice-json").inner_text())["ocid"],process)
                self.assertTrue(page.locator("#shortlist-add").is_enabled(),page.locator("#inspection-status").inner_text()+" | "+page.locator("#shortlist-status").inner_text())
                page.locator("#shortlist-add").click()
                page.locator("#reset").click()
            self.assertEqual(page.locator("#shortlist tr").count(),2)
            self.assertEqual(sum(int(x) for x in page.locator("#shortlist td:nth-child(2)").all_text_contents()),expected)
            page.locator("#notice").fill("no-such-notice")
            self.assertEqual(page.locator("#shortlist tr").count(),2)
            self.assertTrue(all(x=="0" for x in page.locator("#shortlist td:nth-child(2)").all_text_contents()))
            page.locator("#shortlist-clear").click();self.assertEqual(page.locator("#shortlist tr").count(),0)
            browser.close()

    def test_csv_provenance_distinguishes_matching_and_history_queries(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page(accept_downloads=True)
            page.goto(DASHBOARD.resolve().as_uri());page.locator("#tag").select_option("tender")
            with tempfile.TemporaryDirectory() as folder:
                with page.expect_download() as download:page.locator("#export").click()
                path=Path(folder)/"matching.csv";download.value.save_as(path)
                with path.open(encoding="utf-8-sig",newline="") as stream:matching=list(csv.DictReader(stream))
                self.assertTrue(matching)
                self.assertTrue(all(row["Export scope"]=="matching notices" and len(row["Sample SHA-256"])==64 for row in matching))
                self.assertTrue(all(json.loads(row["Query settings JSON"])["tag"]=="tender" for row in matching))
                page.locator("#sample").click();page.locator("#tag").select_option("award")
                with page.expect_download() as download:page.locator("#export-history").click()
                path=Path(folder)/"history.csv";download.value.save_as(path)
                with path.open(encoding="utf-8-sig",newline="") as stream:history=list(csv.DictReader(stream))
                self.assertTrue(history)
                self.assertTrue(all(row["Export scope"]=="exact process history" for row in history))
                self.assertTrue(all(set(json.loads(row["Query settings JSON"]))=={"process","asof"} for row in history))
            browser.close()

    def test_shortlist_from_process_overview_preserves_page_and_focus(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"))
            page = browser.new_page()
            page.goto(DASHBOARD.resolve().as_uri())
            page.locator("#process-next").click()
            toggle = page.locator("#process-summary .shortlist-toggle").first
            process = page.locator("#process-summary .process-link").first.inner_text()
            toggle.focus()
            toggle.press("Enter")
            self.assertEqual(page.locator("#shortlist td").first.inner_text(), process)
            self.assertTrue(toggle.evaluate("el => el === document.activeElement"))
            self.assertIn("Showing 21–40", page.locator("#process-summary-status").inner_text())
            toggle.press("Enter")
            self.assertEqual(page.locator("#shortlist tr").count(), 0)
            browser.close()

    def test_saved_shortlist_merges_into_filtered_page(self):
        with sync_playwright() as pw, tempfile.TemporaryDirectory() as folder:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"))
            page = browser.new_page(viewport={"width": 390, "height": 844}, accept_downloads=True)
            page.goto(DASHBOARD.resolve().as_uri())
            page.locator(".shortlist-toggle").first.click()
            with page.expect_download() as download:
                page.locator("#save-shortlist").click()
            file = Path(folder) / "list.json"
            download.value.save_as(file)
            page.locator("#shortlist-clear").click()
            page.locator("#notice").fill("missing-notice-id")
            page.locator("#load-shortlist").set_input_files(file)
            page.locator("#shortlist tr").wait_for()
            self.assertEqual(page.locator("#shortlist td:nth-child(2)").inner_text(), "0")
            self.assertEqual(page.locator("#notice").input_value(), "missing-notice-id")
            browser.close()

    def test_shortlist_release_download_is_scoped(self):
        with sync_playwright() as pw, tempfile.TemporaryDirectory() as folder:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"))
            page = browser.new_page(accept_downloads=True)
            page.goto(DASHBOARD.resolve().as_uri())
            page.locator(".shortlist-toggle").first.click()
            page.locator("#shortlist-release-count").click()
            expected = page.locator("#shortlist-notices td:nth-child(3)").all_text_contents()
            self.assertGreater(len(expected), 1)
            with page.expect_download() as download:
                page.locator("#export-shortlist-notices").click()
            file = Path(folder) / "notices.csv"
            download.value.save_as(file)
            with file.open(encoding="utf-8-sig", newline="") as stream:
                records = list(csv.DictReader(stream))
            self.assertEqual([r["Notice ID"] for r in records], expected)
            page.locator("#scope").select_option("cutoff")
            self.assertTrue(page.locator("#export-shortlist-notices").is_disabled())
            self.assertEqual(page.locator("#shortlist-notices tr").count(), 0)
            browser.close()

    def test_inspect_shortlisted_notice_and_return(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"))
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.goto(DASHBOARD.resolve().as_uri())
            page.locator(".shortlist-toggle").first.click()
            page.locator("#shortlist-release-count").click()
            button = page.locator("#shortlist-notices button").last
            expected = button.inner_text()
            before = page.url
            button.press("Enter")
            self.assertEqual(json.loads(page.locator("#notice-json").inner_text())["id"], expected)
            self.assertTrue(page.locator("#notice-inspector:focus").count())
            page.locator("#back-to-shortlist").click()
            self.assertTrue(page.locator("#shortlist-release-count:focus").count())
            self.assertEqual(page.url, before)
            browser.close()

    def test_shortlisted_tag_comparison(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"))
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.goto(DASHBOARD.resolve().as_uri())
            page.locator(".shortlist-toggle").first.click()
            page.locator(".shortlist-toggle").nth(1).click()
            page.locator("#compare-tags").click()
            self.assertEqual(page.locator("#tag-counts tr").count(), 2)
            self.assertGreater(page.locator("#tag-counts td").count(), 0)
            self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), 390)
            page.locator("#scope").select_option("cutoff")
            self.assertTrue(page.locator("#shortlist-comparison").is_hidden())
            self.assertEqual(page.locator("#tag-counts td").count(), 0)
            browser.close()

    def test_undo_shortlist_after_filter_change(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"))
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.goto(DASHBOARD.resolve().as_uri())
            undo = page.locator("#undo-shortlist")
            self.assertTrue(undo.is_disabled())
            page.locator(".shortlist-toggle").first.click()
            page.locator(".shortlist-toggle").nth(1).click()
            ids = page.locator("#shortlist td:first-child").all_text_contents()
            page.locator("#shortlist-clear").click()
            page.locator("#scope").select_option("cutoff")
            undo.click()
            self.assertEqual(page.locator("#shortlist td:first-child").all_text_contents(), ids)
            self.assertEqual(page.locator("#shortlist td:nth-child(2)").all_text_contents(), ["0", "0"])
            self.assertEqual(page.locator("#scope").input_value(), "cutoff")
            self.assertTrue(undo.is_disabled())
            browser.close()

    def test_shortlist_page_capacity(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"))
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.goto(DASHBOARD.resolve().as_uri())
            page.locator(".shortlist-toggle").first.click()
            add = page.locator("#shortlist-page")
            add.click()
            self.assertEqual(page.locator("#shortlist tr").count(), 20)
            page.locator("#undo-shortlist").click()
            self.assertEqual(page.locator("#shortlist tr").count(), 1)
            page.locator("#process-next").click()
            self.assertTrue(add.is_disabled())
            page.locator("#process-last").click()
            add.click()
            self.assertEqual(page.locator("#shortlist tr").count(), 1 + page.locator(".shortlist-toggle").count())
            browser.close()

    def test_daily_shortlist_drilldown(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"))
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.goto(DASHBOARD.resolve().as_uri())
            page.locator("#shortlist-page").click()
            page.locator("#activity-heading").click()
            page.locator("#activity-unit").select_option("processes")
            button = page.locator("#activity-days button").first
            day = button.inner_text()
            button.click()
            self.assertEqual(page.locator("#from").input_value(), day)
            self.assertEqual(page.locator("#to").input_value(), day)
            self.assertEqual(page.locator("#activity-days button").count(), 1)
            page.locator("#undo-filters").click()
            self.assertGreater(page.locator("#activity-days button").count(), 1)
            self.assertEqual(page.evaluate("document.documentElement.scrollWidth"), 390)
            browser.close()

    def test_shortlist_update_pairs(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"))
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.goto(DASHBOARD.resolve().as_uri())
            page.locator("#shortlist-page").click()
            page.locator("#updates-heading").click()
            pairs = page.locator("#update-pairs tr")
            self.assertGreater(pairs.count(), 0)
            before = pairs.all_text_contents()
            page.locator("#sort").select_option("latest")
            self.assertEqual(pairs.all_text_contents(), before)
            with page.expect_download() as download:
                page.locator("#save-updates").click()
            self.assertEqual(download.value.suggested_filename, "shortlisted-notice-changes.csv")
            page.locator("#release-view").select_option("latest")
            self.assertEqual(pairs.count(), 0)
            self.assertTrue(page.locator("#shortlist-updates").is_hidden())
            browser.close()

    def test_filter_update_kinds(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"))
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.goto(DASHBOARD.resolve().as_uri())
            page.locator("#shortlist-page").click()
            page.locator("#updates-heading").click()
            pairs = page.locator("#update-pairs tr")
            total = pairs.count()
            before = page.url
            counts = []
            for kind in ("changed", "same"):
                page.locator("#change-kind").select_option(kind)
                counts.append(pairs.count())
                self.assertEqual(page.locator("#save-updates").is_disabled(), not counts[-1])
            self.assertEqual(sum(counts), total)
            self.assertEqual(page.url, before)
            browser.close()

    def test_pair_compare_mobile(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"))
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.goto(DASHBOARD.resolve().as_uri())
            page.locator("#shortlist-page").click()
            page.locator("#updates-heading").click()
            button = page.locator("#update-pairs button").first
            button.press("Enter")
            self.assertEqual(page.locator("#pair-cards article").count(), 2)
            self.assertEqual(page.evaluate("document.documentElement.scrollWidth"), 390)
            page.locator("#pair-cards button").click()
            self.assertTrue(button.evaluate("e => document.activeElement === e"))
            button.click()
            page.locator("#scope").select_option("cutoff")
            self.assertEqual(page.locator("#pair-cards article").count(), 0)
            browser.close()

    def test_tag_matrix_csv(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"))
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.goto(DASHBOARD.resolve().as_uri())
            page.locator("#shortlist-page").click()
            page.locator("#compare-tags").click()
            with page.expect_download() as download:
                page.locator("#save-tag-matrix").click()
            with download.value.path().open(encoding="utf-8-sig", newline="") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(len(rows), 20)
            for index, row in enumerate(rows):
                cells = page.locator("#tag-counts tr").nth(index).locator("span").all_text_contents()
                self.assertEqual([v for k, v in row.items() if k.startswith("Tag: ")], cells)
                self.assertEqual(row["Matching notices"], page.locator("#shortlist tr").nth(index).locator("td").nth(1).inner_text())
                self.assertEqual(len(row["Sample SHA-256"]), 64)
            browser.close()

    def test_inspect_same_process(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"))
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.goto(DASHBOARD.resolve().as_uri())
            page.select_option("#activity", "repeat")
            page.select_option("#sort", "latest")
            page.locator("#notices .notice-link").first.click()
            release = json.loads(page.inner_text("#notice-json"))
            self.assertTrue(page.is_disabled("#inspection-later"))
            page.click("#inspection-earlier")
            earlier = json.loads(page.inner_text("#notice-json"))
            self.assertEqual(earlier["ocid"], release["ocid"])
            self.assertNotEqual(earlier["id"], release["id"])
            page.click("#inspection-later")
            self.assertEqual(json.loads(page.inner_text("#notice-json")), release)
            page.select_option("#activity", "")
            page.select_option("#release-view", "latest")
            self.assertTrue(page.is_disabled("#inspection-earlier"))
            browser.close()

    def test_inspector_previous_change(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"))
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.goto(DASHBOARD.resolve().as_uri())
            page.select_option("#activity", "repeat")
            page.locator("#notices .notice-link").first.click()
            first = json.loads(page.inner_text("#notice-json"))
            self.assertIn("No earlier matching", page.inner_text("#inspection-change"))
            page.click("#inspection-later")
            second = json.loads(page.inner_text("#notice-json"))
            change = page.inner_text("#inspection-change")
            self.assertIn(first["id"], change)
            self.assertIn("hours", change)
            if set(second["tag"]) == set(first["tag"]):
                self.assertIn("Tags unchanged", change)
            else:
                for tag in set(first["tag"]) ^ set(second["tag"]):
                    self.assertIn(tag, change)
            page.click("#inspection-clear")
            self.assertEqual(page.inner_text("#inspection-change"), "")
            browser.close()

    def test_locate_inspected_notice(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"))
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.goto(DASHBOARD.resolve().as_uri())
            page.locator("#notices .notice-link").last.click()
            self.assertEqual(page.locator("#notice-inspector:focus").count(), 1)
            page.click("#inspection-next")
            record = json.loads(page.inner_text("#notice-json"))
            page.click("#locate-notice")
            self.assertIn("26–50", page.inner_text("#page-status"))
            self.assertEqual(page.inner_text("#notices .notice-link:focus"), record["id"])
            page.select_option("#page-size", "100")
            page.click("#locate-notice")
            self.assertEqual(page.inner_text("#notices .notice-link:focus"), record["id"])
            self.assertEqual(page.locator("#notices .notice-link").nth(25).inner_text(), record["id"])
            page.click("#inspection-clear")
            self.assertTrue(page.is_disabled("#locate-notice"))
            browser.close()

    def test_inspector_opens_history_at_publication(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"))
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.goto(DASHBOARD.resolve().as_uri())
            page.select_option("#activity", "repeat")
            page.locator("#notices .notice-link").first.click()
            release = json.loads(page.inner_text("#notice-json"))
            page.click("#inspect-cutoff")
            self.assertEqual(page.input_value("#process"), release["ocid"])
            self.assertEqual(page.input_value("#scope"), "cutoff")
            self.assertEqual(page.locator("#history-heading:focus").count(), 1)
            self.assertEqual(page.locator("#history tr").count(), 1)
            self.assertIn(release["id"], page.inner_text("#history"))
            self.assertEqual(page.inner_text("#release-count"), "0")
            page.click("#undo-filters")
            self.assertEqual(page.input_value("#activity"), "repeat")
            self.assertEqual(page.input_value("#scope"), "")
            browser.close()

    def test_process_order_and_export(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"))
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.goto(DASHBOARD.resolve().as_uri())
            page.click("#process-next")
            page.select_option("#process-order", "recent")
            self.assertIn("Showing 1–20", page.inner_text("#process-summary-status"))
            top = page.locator("#process-summary .process-link").first.inner_text()
            with page.expect_download() as download:
                page.click("#export-processes")
            with download.value.path().open(encoding="utf-8-sig", newline="") as stream:
                rows = list(csv.reader(stream))[1:]
            self.assertEqual(rows[0][0], top)
            dates = [r[3] for r in rows]
            self.assertEqual(dates, sorted(dates, reverse=True))
            page.select_option("#process-order", "span")
            page.click("#reset")
            self.assertEqual(page.input_value("#process-order"), "")
            browser.close()

    def test_longest_matching_gaps(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"))
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.goto(DASHBOARD.resolve().as_uri())
            page.click("#matching-gaps summary")
            self.assertEqual(page.locator("#gap-list tr").count(), 10)
            first = page.locator("#gap-list tr").first
            hours = first.locator("td").nth(3).inner_text()
            notice = first.locator("button").inner_text()
            first.locator("button").click()
            self.assertEqual(json.loads(page.inner_text("#notice-json"))["id"], notice)
            self.assertIn(hours, page.inner_text("#inspection-change"))
            page.select_option("#release-view", "latest")
            self.assertEqual(page.locator("#gap-list tr").count(), 0)
            self.assertIn("No process", page.inner_text("#gap-status"))
            browser.close()

    def test_process_order_fits_narrow_panel(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"))
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.goto(DASHBOARD.resolve().as_uri())
            for width in [320, 390]:
                page.set_viewport_size({"width": width, "height": 800})
                for order in ["recent", "span", ""]:
                    page.select_option("#process-order", order)
                    self.assertTrue(page.locator("#process-order").evaluate(
                        "el => el.getBoundingClientRect().right <= el.closest('section').getBoundingClientRect().right"))
                    self.assertLessEqual(page.locator("#process-order").bounding_box()["width"], width)
            browser.close()

    def test_gap_export(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"))
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.goto(DASHBOARD.resolve().as_uri())
            page.click("#matching-gaps summary")
            with page.expect_download() as download:
                page.click("#save-gaps")
            with download.value.path().open(encoding="utf-8-sig", newline="") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(len(rows), 89)
            for row in rows:
                delta = datetime.fromisoformat(row["Next UTC"].replace("Z", "+00:00")) - datetime.fromisoformat(row["Previous UTC"].replace("Z", "+00:00"))
                self.assertAlmostEqual(delta.total_seconds()/3600, float(row["Hours"]))
            page.select_option("#release-view", "latest")
            self.assertTrue(page.is_disabled("#save-gaps"))
            browser.close()

    def test_duration_chart(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"))
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.goto(DASHBOARD.resolve().as_uri())
            page.click("#matching-gaps summary")
            longest = page.locator("#gap-chart button").last
            longest.click()
            self.assertEqual(page.locator("#gap-list tr").count(), 6)
            self.assertEqual(longest.get_attribute("aria-pressed"), "true")
            with page.expect_download() as download:
                page.click("#save-gaps")
            with download.value.path().open(encoding="utf-8-sig", newline="") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(len(rows), 6)
            self.assertTrue(all(float(r["Hours"]) >= 72 for r in rows))
            page.click("#clear-duration")
            self.assertIn("10 of 89", page.inner_text("#gap-status"))
            browser.close()

    def test_tag_transition_gap(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"))
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.goto(DASHBOARD.resolve().as_uri())
            page.click("#matching-gaps summary")
            page.select_option("#tag-pair", label="tender → tenderUpdate (17)")
            self.assertIn("10 of 17", page.inner_text("#gap-status"))
            self.assertEqual(sum(map(int, page.locator("#gap-chart span").all_text_contents())), 17)
            page.locator("#gap-chart button").first.click()
            self.assertTrue(page.locator("#gap-chart button").first.evaluate("el => el === document.activeElement"))
            page.click("#reset")
            self.assertEqual(page.input_value("#tag-pair"), "")
            self.assertIn("10 of 89", page.inner_text("#gap-status"))
            browser.close()
