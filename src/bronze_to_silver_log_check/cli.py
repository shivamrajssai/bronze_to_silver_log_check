from __future__ import annotations

import argparse
import logging
from pathlib import Path
import sys
from typing import List, Optional

from botocore.exceptions import NoCredentialsError
from .config import AppConfig
from .log_parser import DQReportData, LogParser, ParquetStatusData, RunSummaryData, SurveyLogResult
from .report_builder import ReportBuilder
from .s3_service import S3Service, parse_s3_uri
from .survey_finder import SurveyFinder, SurveySpec
from .utils import setup_logging

logger = logging.getLogger(__name__)


def parse_args(args: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Bronze to Silver Log Checker - Verify S3 run_summary, 18 KPI Parquets, and DQ Reports for Survey batches."
    )
    parser.add_argument(
        "-b", "--batch-file",
        dest="batch_file",
        required=False,
        help="Path to the batch .txt file containing surveys (e.g. batch/sample_batch_20.txt).",
    )
    parser.add_argument(
        "-c", "--config",
        dest="config_path",
        default="config/config.yaml",
        help="Path to configuration YAML file (default: config/config.yaml).",
    )
    parser.add_argument(
        "--base-prefix",
        dest="base_prefix",
        help="Override base S3 prefix (default from config: s3://dhms-new-stgae/DHMS/NSV/Silver/).",
    )
    parser.add_argument(
        "-o", "--output-dir",
        dest="output_dir",
        help="Local output directory to save generated reports (default: output).",
    )
    parser.add_argument(
        "--s3-upload",
        dest="s3_upload",
        action="store_true",
        default=True,
        help="Upload the generated report to S3 under <base_prefix>/logs check/ (default: True).",
    )
    parser.add_argument(
        "--no-s3-upload",
        dest="s3_upload",
        action="store_false",
        help="Do NOT upload the report to S3 (local file generation only).",
    )
    parser.add_argument(
        "--dry-run",
        dest="dry_run",
        action="store_true",
        help="Run in mock/dry-run mode without requiring live AWS credentials (generates sample report).",
    )
    parser.add_argument(
        "-v", "--verbose",
        dest="verbose",
        action="store_true",
        help="Enable debug logging.",
    )
    return parser.parse_args(args)


def run_batch_check(
    batch_file_path: str,
    config: AppConfig,
    s3_service: Optional[S3Service] = None,
    s3_upload: bool = True,
) -> Tuple[List[SurveyLogResult], str, str]:
    """Run log check for all surveys in the given batch file."""
    batch_path = Path(batch_file_path)
    if not batch_path.is_file():
        raise FileNotFoundError(f"Batch file not found: {batch_file_path}")

    # 1. Parse batch surveys
    surveys = SurveyFinder.parse_batch_file(str(batch_path))
    logger.info(f"Loaded {len(surveys)} surveys from {batch_path.name}")

    if len(surveys) != config.execution.recommended_batch_size:
        logger.warning(
            f"Note: Loaded {len(surveys)} surveys. Standard batch size is {config.execution.recommended_batch_size}."
        )

    # 2. Setup S3 & Services
    if s3_service is None:
        s3_service = S3Service(timeout_seconds=config.execution.s3_timeout_seconds)

    finder = SurveyFinder(
        s3_service=s3_service,
        base_prefix=config.s3.base_prefix,
        candidate_zones=config.s3.candidate_zones,
        prefix_template=config.s3.prefix_template,
    )

    bucket, root_prefix = parse_s3_uri(config.s3.base_prefix)

    parser = LogParser(
        s3_service=s3_service,
        bucket=bucket,
        run_summary_rel_path=config.s3.run_summary_rel_path,
        parquet_dir_rel_path=config.s3.parquet_dir_rel_path,
        dq_report_rel_path=config.s3.dq_report_rel_path,
        expected_parquet_count=config.s3.expected_parquet_count,
    )

    # 3. Process each survey sequentially
    results: List[SurveyLogResult] = []
    total = len(surveys)

    print(f"\n=======================================================")
    print(f" Starting verification for batch: {batch_path.name} ({total} surveys)")
    print(f" S3 Base: {config.s3.base_prefix}")
    print(f"=======================================================\n")

    for idx, survey in enumerate(surveys, start=1):
        z_str = survey.zone or "[auto-discover]"
        print(f"[{idx}/{total}] Checking: Zone={z_str} Phase={survey.phase} Cycle={survey.cycle} UPC={survey.upc} ...", end=" ", flush=True)

        resolved = finder.resolve_survey(survey)
        res = parser.process_survey(resolved)
        results.append(res)

        status_flag = "PASS" if res.dq_report.status == "PASS" and res.parquet_status.is_18_populated == "YES" else "ISSUES_FOUND"
        print(f"-> {status_flag} (Zone={resolved.resolved_zone}, 18_parquets={res.parquet_status.is_18_populated}, DQ={res.dq_report.status})")

    # 4. Generate Reports
    # User requirement:
    # "to save the output base_prefix = s3://dhms-new-stgae/DHMS/NSV/Silver/
    #  Inside that create a folder called logs check and put the .txt file name that is there in the batch folder"
    batch_stem = batch_path.stem  # e.g. sample_batch_20
    output_filename_xlsx = f"{batch_stem}.xlsx"
    output_filename_csv = f"{batch_stem}.csv"

    # Local paths
    local_dir = Path(config.execution.local_output_dir) / "logs_check"
    local_dir.mkdir(parents=True, exist_ok=True)
    local_xlsx_path = local_dir / output_filename_xlsx
    local_csv_path = local_dir / output_filename_csv

    report_builder = ReportBuilder(results)
    report_builder.save_excel(str(local_xlsx_path))
    if config.execution.save_csv_alongside_excel:
        report_builder.save_csv(str(local_csv_path))

    # 5. Upload to S3 if requested
    s3_dest_uri = ""
    if s3_upload:
        # Construct S3 destination key
        # base_prefix/logs check/<batch_name>.xlsx
        clean_root = root_prefix.rstrip("/")
        s3_folder = config.s3.output_folder_name.strip("/")
        s3_key_xlsx = f"{clean_root}/{s3_folder}/{output_filename_xlsx}" if clean_root else f"{s3_folder}/{output_filename_xlsx}"
        s3_dest_uri = f"s3://{bucket}/{s3_key_xlsx}"

        print(f"\nUploading Excel report to S3: {s3_dest_uri} ...", end=" ", flush=True)
        uploaded = s3_service.upload_file(str(local_xlsx_path), bucket, s3_key_xlsx)
        if uploaded:
            print("DONE")
        else:
            print("FAILED (check AWS credentials/permissions)")

        if config.execution.save_csv_alongside_excel:
            s3_key_csv = f"{clean_root}/{s3_folder}/{output_filename_csv}" if clean_root else f"{s3_folder}/{output_filename_csv}"
            s3_service.upload_file(str(local_csv_path), bucket, s3_key_csv)

    # 6. Print Summary
    print_cli_summary(results, str(local_xlsx_path), s3_dest_uri)

    return results, str(local_xlsx_path), s3_dest_uri


def print_cli_summary(results: List[SurveyLogResult], local_path: str, s3_uri: str) -> None:
    total = len(results)
    pass_count = sum(1 for r in results if r.dq_report.status == "PASS" and r.parquet_status.is_18_populated == "YES")
    fail_parquet = sum(1 for r in results if r.parquet_status.is_18_populated != "YES")
    fail_dq = sum(1 for r in results if r.dq_report.status != "PASS")

    print("\n" + "=" * 60)
    print(" BATCH VERIFICATION SUMMARY")
    print("=" * 60)
    print(f"Total Surveys Processed: {total}")
    print(f"Fully Validated (PASS):  {pass_count}")
    print(f"Parquet Count Issues:    {fail_parquet} (expected 18 parquets)")
    print(f"DQ Failures:             {fail_dq}")
    print(f"Local Report:            {local_path}")
    if s3_uri:
        print(f"S3 Report Destination:   {s3_uri}")
    print("=" * 60 + "\n")


def main(cli_args: Optional[List[str]] = None) -> int:
    args = parse_args(cli_args)
    setup_logging(verbose=args.verbose)

    # Load configuration
    config = AppConfig.load_from_yaml(args.config_path)
    if args.base_prefix:
        config.s3.base_prefix = args.base_prefix
    if args.output_dir:
        config.execution.local_output_dir = args.output_dir

    # Detect batch file
    batch_file = args.batch_file
    if not batch_file:
        # Look in batch/ directory for any .txt file
        batch_dir = Path("batch")
        candidate_files = list(batch_dir.glob("*.txt")) if batch_dir.exists() else []
        if candidate_files:
            batch_file = str(candidate_files[0])
            logger.info(f"No --batch-file specified. Using found batch file: {batch_file}")
        else:
            logger.error("No batch file specified and no .txt files found in batch/ directory.")
            print("Error: Please provide a batch file using -b or --batch-file <path_to_txt>.")
            return 1

    try:
        if args.dry_run:
            from unittest.mock import MagicMock
            import pandas as pd
            mock_s3 = MagicMock(spec=S3Service)
            mock_s3.prefix_exists.return_value = True
            mock_run_summary_df = pd.DataFrame([{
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
            mock_dq_df = pd.DataFrame([
                {"section": "Completeness", "check": "null_check", "scope": "tbl", "detail": "ok", "status": "PASS"}
            ])
            mock_s3.read_csv.side_effect = lambda b, k: mock_run_summary_df if "run_summary.csv" in k else mock_dq_df
            mock_s3.list_objects.return_value = [f"tbl_{i}.parquet" for i in range(18)]
            mock_s3.upload_file.return_value = True

            run_batch_check(
                batch_file_path=batch_file,
                config=config,
                s3_service=mock_s3,
                s3_upload=False,
            )
        else:
            run_batch_check(
                batch_file_path=batch_file,
                config=config,
                s3_upload=args.s3_upload,
            )
        return 0
    except NoCredentialsError:
        print("\n[ERROR] AWS credentials not found!")
        print("Please configure your AWS credentials using:")
        print("  1. aws configure")
        print("  2. export AWS_ACCESS_KEY_ID=... and export AWS_SECRET_ACCESS_KEY=...")
        print("  3. Or run with --dry-run for offline verification and testing.")
        return 1
    except Exception as e:
        logger.exception(f"Execution failed: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
