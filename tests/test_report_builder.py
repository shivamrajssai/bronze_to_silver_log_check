import unittest
from pathlib import Path
import tempfile
import openpyxl

from bronze_to_silver_log_check.log_parser import (
    DQReportData,
    ParquetStatusData,
    RunSummaryData,
    SurveyLogResult,
)
from bronze_to_silver_log_check.report_builder import ReportBuilder
from bronze_to_silver_log_check.survey_finder import ResolvedSurvey, SurveySpec


class TestReportBuilder(unittest.TestCase):
    def setUp(self):
        # Sample result 1: Pass with 18 parquets
        spec1 = SurveySpec(zone="B", phase="1", cycle="2", upc="N_02001_02008_RJ")
        res1 = SurveyLogResult(
            survey=ResolvedSurvey(spec=spec1, resolved_zone="B", full_prefix="...", found_in_s3=True),
            run_summary=RunSummaryData(
                started="11/20/2026 19:55",
                finished="11/20/2026 20:22",
                seconds="1633",
                zone="B",
                phase="1",
                cycle="2",
                upc="N_02001_02008_RJ",
                status="SUCCESS",
                tables="18",
                rows="453822",
                dq_pass="144",
                dq_warn="0",
                dq_fail="0",
                dq_skip="4",
                error="",
            ),
            parquet_status=ParquetStatusData(parquet_count=18, is_18_populated="YES", is_red_cell=False),
            dq_report=DQReportData(status="PASS", fail_count=0),
        )

        # Sample result 2: Fail with 15 parquets
        spec2 = SurveySpec(zone="A", phase="1", cycle="1", upc="N_01001_01001_DL")
        res2 = SurveyLogResult(
            survey=ResolvedSurvey(spec=spec2, resolved_zone="A", full_prefix="...", found_in_s3=True),
            run_summary=RunSummaryData(
                started="11/20/2026 10:00",
                finished="11/20/2026 10:20",
                seconds="1200",
                zone="A",
                phase="1",
                cycle="1",
                upc="N_01001_01001_DL",
                status="FAILURE",
                tables="15",
                rows="100000",
                dq_pass="120",
                dq_warn="2",
                dq_fail="1",
                dq_skip="0",
                error="Some error",
            ),
            parquet_status=ParquetStatusData(parquet_count=15, is_18_populated="NO", is_red_cell=True),
            dq_report=DQReportData(
                status="FAIL",
                fail_count=1,
                section="{ Section1 }",
                check="{ CheckA }",
                scope="{ Scope1 }",
                detail="{ Detail1 }",
            ),
        )

        self.builder = ReportBuilder([res1, res2])

    def test_excel_headers_and_structure(self):
        wb = self.builder.build_excel_workbook()
        ws = wb.active

        # Check Tier 1 headers
        self.assertEqual(ws["A1"].value, "run_summary")
        self.assertEqual(ws["P1"].value, "Parquet status")
        self.assertEqual(ws["Q1"].value, "dq_report")

        # Check Tier 2 sub-headers
        self.assertEqual(ws["A2"].value, "started")
        self.assertEqual(ws["D2"].value, "zone")
        self.assertEqual(ws["G2"].value, "upc")
        self.assertEqual(ws["P2"].value, "18 parquets")
        self.assertEqual(ws["Q2"].value, "status")
        self.assertEqual(ws["R2"].value, "fail_count")
        self.assertEqual(ws["S2"].value, "section")
        self.assertEqual(ws["T2"].value, "check")
        self.assertEqual(ws["U2"].value, "scope")
        self.assertEqual(ws["V2"].value, "detail")

    def test_cell_highlighting(self):
        wb = self.builder.build_excel_workbook()
        ws = wb.active

        # Row 3 (Sample 1): 18 parquets is YES -> green
        row3_parquet = ws["P3"]
        self.assertEqual(row3_parquet.value, "YES")
        self.assertEqual(row3_parquet.fill.start_color.rgb, "00C6EFCE")

        # Row 4 (Sample 2): 18 parquets is NO -> red
        row4_parquet = ws["P4"]
        self.assertEqual(row4_parquet.value, "NO")
        self.assertEqual(row4_parquet.fill.start_color.rgb, "00FFC7CE")

        # Row 4 DQ status is FAIL -> red
        row4_dq = ws["Q4"]
        self.assertEqual(row4_dq.value, "FAIL")
        self.assertEqual(row4_dq.fill.start_color.rgb, "00FFC7CE")

    def test_save_excel_and_csv(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            xlsx_path = Path(tmpdir) / "test.xlsx"
            csv_path = Path(tmpdir) / "test.csv"

            self.builder.save_excel(str(xlsx_path))
            self.builder.save_csv(str(csv_path))

            self.assertTrue(xlsx_path.exists())
            self.assertTrue(csv_path.exists())
            self.assertGreater(xlsx_path.stat().st_size, 1000)
            self.assertGreater(csv_path.stat().st_size, 100)


if __name__ == "__main__":
    unittest.main()
