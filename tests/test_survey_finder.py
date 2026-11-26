import unittest
from pathlib import Path
import tempfile
from unittest.mock import MagicMock

from bronze_to_silver_log_check.s3_service import S3Service
from bronze_to_silver_log_check.survey_finder import SurveyFinder, SurveySpec


class TestSurveyFinder(unittest.TestCase):
    def test_parse_batch_file_with_header_and_comments(self):
        content = """# Header line
zone,phase,cycle,upc
B,1,2,N_02001_02008_RJ
# A comment in middle
A,1,1,N_01001_01001_DL

C,2,1,N_03001_03001_MH
"""
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
            f.write(content)
            temp_file = f.name

        try:
            surveys = SurveyFinder.parse_batch_file(temp_file)
            self.assertEqual(len(surveys), 3)
            self.assertEqual(surveys[0].zone, "B")
            self.assertEqual(surveys[0].phase, "1")
            self.assertEqual(surveys[0].cycle, "2")
            self.assertEqual(surveys[0].upc, "N_02001_02008_RJ")

            self.assertEqual(surveys[1].zone, "A")
            self.assertEqual(surveys[2].zone, "C")
        finally:
            Path(temp_file).unlink()

    def test_parse_batch_file_omitted_zone(self):
        content = """phase,cycle,upc
1,2,N_02001_02008_RJ
1,1,N_01001_01001_DL
"""
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
            f.write(content)
            temp_file = f.name

        try:
            surveys = SurveyFinder.parse_batch_file(temp_file)
            self.assertEqual(len(surveys), 2)
            self.assertIsNone(surveys[0].zone)
            self.assertEqual(surveys[0].phase, "1")
            self.assertEqual(surveys[0].cycle, "2")
            self.assertEqual(surveys[0].upc, "N_02001_02008_RJ")
        finally:
            Path(temp_file).unlink()

    def test_resolve_survey_direct_match(self):
        mock_s3 = MagicMock(spec=S3Service)
        mock_s3.prefix_exists.return_value = True

        finder = SurveyFinder(
            s3_service=mock_s3,
            base_prefix="s3://dhms-new-stgae/DHMS/NSV/Silver/",
            candidate_zones=["B", "A", "C", "D", "E"],
        )
        spec = SurveySpec(zone="B", phase="1", cycle="2", upc="N_02001_02008_RJ")
        resolved = finder.resolve_survey(spec)

        self.assertTrue(resolved.found_in_s3)
        self.assertEqual(resolved.resolved_zone, "B")
        self.assertEqual(resolved.discovery_method, "direct")

    def test_resolve_survey_candidate_discovery(self):
        mock_s3 = MagicMock(spec=S3Service)
        # Pretend zone B doesn't exist, but zone C does
        def mock_prefix_exists(bucket, prefix):
            return "Zone=C" in prefix

        mock_s3.prefix_exists.side_effect = mock_prefix_exists

        finder = SurveyFinder(
            s3_service=mock_s3,
            base_prefix="s3://dhms-new-stgae/DHMS/NSV/Silver/",
            candidate_zones=["B", "A", "C", "D", "E"],
        )
        spec = SurveySpec(zone=None, phase="2", cycle="1", upc="N_03001_03001_MH")
        resolved = finder.resolve_survey(spec)

        self.assertTrue(resolved.found_in_s3)
        self.assertEqual(resolved.resolved_zone, "C")
        self.assertEqual(resolved.discovery_method, "candidate_search")


if __name__ == "__main__":
    unittest.main()
