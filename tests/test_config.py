import unittest
from pathlib import Path
import tempfile
import yaml

from bronze_to_silver_log_check.config import AppConfig, S3Config, ExecutionConfig


class TestConfig(unittest.TestCase):
    def test_default_config(self):
        cfg = AppConfig()
        self.assertEqual(cfg.s3.base_prefix, "s3://dhms-new-stgae/DHMS/NSV/Silver/")
        self.assertEqual(cfg.s3.candidate_zones, ["B", "A", "C", "D", "E"])
        self.assertEqual(cfg.s3.expected_parquet_count, 18)
        self.assertEqual(cfg.s3.output_folder_name, "logs check")
        self.assertEqual(cfg.execution.recommended_batch_size, 20)

    def test_load_from_yaml(self):
        with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False) as f:
            yaml_content = {
                "s3": {
                    "base_prefix": "s3://custom-bucket/test/",
                    "candidate_zones": ["X", "Y"],
                    "expected_parquet_count": 18,
                    "output_folder_name": "logs check",
                },
                "execution": {
                    "recommended_batch_size": 10,
                    "local_output_dir": "test_output",
                }
            }
            yaml.dump(yaml_content, f)
            temp_path = f.name

        try:
            cfg = AppConfig.load_from_yaml(temp_path)
            self.assertEqual(cfg.s3.base_prefix, "s3://custom-bucket/test/")
            self.assertEqual(cfg.s3.candidate_zones, ["X", "Y"])
            self.assertEqual(cfg.execution.recommended_batch_size, 10)
            self.assertEqual(cfg.execution.local_output_dir, "test_output")
        finally:
            Path(temp_path).unlink()


if __name__ == "__main__":
    unittest.main()
