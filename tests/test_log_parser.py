import unittest
from unittest.mock import MagicMock
import pandas as pd

from bronze_to_silver_log_check.log_parser import LogParser, format_bracket_list
from bronze_to_silver_log_check.s3_service import S3Service
from bronze_to_silver_log_check.survey_finder import ResolvedSurvey, SurveySpec


class TestLogParser(unittest.TestCase):
    def test_format_bracket_list(self):
        self.assertEqual(format_bracket_list([]), "")
        self.assertEqual(format_bracket_list(["secA"]), "{ secA }")
        self.assertEqual(format_bracket_list(["secA", "secB"]), "{ secA : secB }")
        self.assertEqual(format_bracket_list(["secA", "secB", "secC"]), "{ secA : secB : secC }")
        # Handles None and whitespace
        self.assertEqual(format_bracket_list(["  x  ", "", None, "y"]), "{ x : y }")

    def test_process_survey_success(self):
        mock_s3 = MagicMock(spec=S3Service)

        # Mock run_summary.csv dataframe
        run_summary_df = pd.DataFrame([{
            "started": "11/20/2026 19:55",
            "finished": "11/20/2026 20:22",
            "seconds": 1633,
            "zone": "B",
            "phase": 1,
            "cycle": 2,
            "upc": "N_02001_02008_RJ",
            "status": "SUCCESS",
            "tables": 18,
            "rows": 453822,
            "dq_pass": 144,
            "dq_warn": 0,
            "dq_fail": 0,
            "dq_skip": 4,
            "error": "",
        }])

        # Mock dq_report.csv dataframe with all PASS
        dq_df = pd.DataFrame([
            {"section": "Completeness", "check": "null_check", "scope": "table1", "detail": "ok", "status": "PASS"},
            {"section": "Uniqueness", "check": "pk_check", "scope": "table2", "detail": "ok", "status": "PASS"},
        ])

        def mock_read_csv(bucket, key):
            if "run_summary.csv" in key:
                return run_summary_df
            elif "dq_report.csv" in key:
                return dq_df
            return None

        mock_s3.read_csv.side_effect = mock_read_csv

        # Mock list_objects returning 18 parquet files
        mock_parquet_files = [f"file_{i}.parquet" for i in range(18)]
        mock_s3.list_objects.return_value = mock_parquet_files

        parser = LogParser(
            s3_service=mock_s3,
            bucket="dhms-new-stgae",
            expected_parquet_count=18,
        )

        spec = SurveySpec(zone="B", phase="1", cycle="2", upc="N_02001_02008_RJ")
        resolved = ResolvedSurvey(spec=spec, resolved_zone="B", full_prefix="DHMS/NSV/Silver/Zone=B/Phase=1/Cycle=2/UPC=N_02001_02008_RJ/", found_in_s3=True)

        res = parser.process_survey(resolved)

        # Check run_summary values
        self.assertEqual(res.run_summary.started, "11/20/2026 19:55")
        self.assertEqual(res.run_summary.status, "SUCCESS")
        self.assertEqual(res.run_summary.tables, "18")
        self.assertEqual(res.run_summary.rows, "453822")

        # Check parquet status (18 files populated)
        self.assertEqual(res.parquet_status.parquet_count, 18)
        self.assertEqual(res.parquet_status.is_18_populated, "YES")
        self.assertFalse(res.parquet_status.is_red_cell)

        # Check dq_report status
        self.assertEqual(res.dq_report.status, "PASS")
        self.assertEqual(res.dq_report.fail_count, 0)
        self.assertEqual(res.dq_report.section, "")

    def test_process_survey_with_failures(self):
        mock_s3 = MagicMock(spec=S3Service)

        # Mock run_summary.csv
        run_summary_df = pd.DataFrame([{
            "started": "11/20/2026 10:00",
            "finished": "11/20/2026 10:15",
            "seconds": 900,
            "zone": "B",
            "phase": 1,
            "cycle": 2,
            "upc": "N_02001_02008_RJ",
            "status": "FAILED",
            "tables": 15,
            "rows": 1000,
            "dq_pass": 10,
            "dq_warn": 1,
            "dq_fail": 2,
            "dq_skip": 0,
            "error": "Pipeline failure",
        }])

        # Mock dq_report.csv with 2 failures
        dq_df = pd.DataFrame([
            {"section": "Completeness", "check": "null_check", "scope": "kpi_1", "detail": "Column A has nulls", "status": "FAIL"},
            {"section": "Validity", "check": "range_check", "scope": "kpi_2", "detail": "Value > 100", "status": "FAIL"},
            {"section": "Uniqueness", "check": "pk_check", "scope": "kpi_3", "detail": "ok", "status": "PASS"},
        ])

        mock_s3.read_csv.side_effect = lambda b, k: run_summary_df if "run_summary.csv" in k else dq_df

        # Mock only 15 parquet files (not 18)
        mock_s3.list_objects.return_value = [f"file_{i}.parquet" for i in range(15)]

        parser = LogParser(
            s3_service=mock_s3,
            bucket="dhms-new-stgae",
            expected_parquet_count=18,
        )

        spec = SurveySpec(zone="B", phase="1", cycle="2", upc="N_02001_02008_RJ")
        resolved = ResolvedSurvey(spec=spec, resolved_zone="B", full_prefix="DHMS/NSV/Silver/Zone=B/Phase=1/Cycle=2/UPC=N_02001_02008_RJ/", found_in_s3=True)

        res = parser.process_survey(resolved)

        # Parquet status should be NO and red cell
        self.assertEqual(res.parquet_status.parquet_count, 15)
        self.assertEqual(res.parquet_status.is_18_populated, "NO")
        self.assertTrue(res.parquet_status.is_red_cell)

        # DQ status should be FAIL with count 2
        self.assertEqual(res.dq_report.status, "FAIL")
        self.assertEqual(res.dq_report.fail_count, 2)
        self.assertEqual(res.dq_report.section, "{ Completeness : Validity }")
        self.assertEqual(res.dq_report.check, "{ null_check : range_check }")
        self.assertEqual(res.dq_report.scope, "{ kpi_1 : kpi_2 }")
        self.assertEqual(res.dq_report.detail, "{ Column A has nulls : Value > 100 }")


if __name__ == "__main__":
    unittest.main()
