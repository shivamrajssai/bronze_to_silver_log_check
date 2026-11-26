import unittest
from pathlib import Path
import tempfile
from unittest.mock import MagicMock, patch
import pandas as pd

from bronze_to_silver_log_check.cli import run_batch_check
from bronze_to_silver_log_check.config import AppConfig
from bronze_to_silver_log_check.s3_service import S3Service


class TestCLIIntegration(unittest.TestCase):
    def test_run_batch_check_with_mocked_s3(self):
        # Create temporary batch file
        batch_content = """zone,phase,cycle,upc
B,1,2,N_02001_02008_RJ
"""
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
            f.write(batch_content)
            batch_file = f.name

        with tempfile.TemporaryDirectory() as tmp_output:
            config = AppConfig()
            config.execution.local_output_dir = tmp_output

            mock_s3 = MagicMock(spec=S3Service)
            mock_s3.prefix_exists.return_value = True

            # Mock run_summary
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

            # Mock dq_report
            dq_df = pd.DataFrame([
                {"section": "Completeness", "check": "null_check", "scope": "tbl", "detail": "ok", "status": "PASS"}
            ])

            mock_s3.read_csv.side_effect = lambda b, k: run_summary_df if "run_summary.csv" in k else dq_df
            mock_s3.list_objects.return_value = [f"f{i}.parquet" for i in range(18)]
            mock_s3.upload_file.return_value = True

            try:
                results, local_xlsx, s3_dest = run_batch_check(
                    batch_file_path=batch_file,
                    config=config,
                    s3_service=mock_s3,
                    s3_upload=True,
                )

                self.assertEqual(len(results), 1)
                self.assertEqual(results[0].parquet_status.is_18_populated, "YES")
                self.assertEqual(results[0].dq_report.status, "PASS")
                self.assertTrue(Path(local_xlsx).exists())
                self.assertIn("logs check", s3_dest)
            finally:
                Path(batch_file).unlink()


if __name__ == "__main__":
    unittest.main()
