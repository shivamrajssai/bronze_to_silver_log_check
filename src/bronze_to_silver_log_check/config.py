from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, List, Optional
import yaml


@dataclass
class S3Config:
    base_prefix: str = "s3://dhms-new-stgae/DHMS/NSV/Silver/"
    candidate_zones: List[str] = field(default_factory=lambda: ["B", "A", "C", "D", "E"])
    prefix_template: str = "Zone={zone}/Phase={phase}/Cycle={cycle}/UPC={upc}/"
    run_summary_rel_path: str = "dlm_logs/run_summary.csv"
    parquet_dir_rel_path: str = "dlm_kpi_new/"
    dq_report_rel_path: str = "dlm_logs/dq_report.csv"
    expected_parquet_count: int = 18
    output_folder_name: str = "logs check"
    master_upc_project_path: str = ""


@dataclass
class ExecutionConfig:
    recommended_batch_size: int = 20
    s3_timeout_seconds: int = 30
    save_csv_alongside_excel: bool = True
    local_output_dir: str = "output"


@dataclass
class AppConfig:
    s3: S3Config = field(default_factory=S3Config)
    execution: ExecutionConfig = field(default_factory=ExecutionConfig)

    @classmethod
    def load_from_yaml(cls, yaml_path: Optional[str] = None) -> AppConfig:
        """Load configuration from YAML file or return defaults."""
        config = cls()
        if not yaml_path:
            # Default search path
            potential_paths = [
                Path("config/config.yaml"),
                Path(__file__).resolve().parent.parent.parent / "config" / "config.yaml",
            ]
            for p in potential_paths:
                if p.is_file():
                    yaml_path = str(p)
                    break

        if yaml_path and os.path.exists(yaml_path):
            with open(yaml_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}

            s3_data = data.get("s3", {})
            exec_data = data.get("execution", {})

            config.s3 = S3Config(
                base_prefix=s3_data.get("base_prefix", config.s3.base_prefix),
                candidate_zones=s3_data.get("candidate_zones", config.s3.candidate_zones),
                prefix_template=s3_data.get("prefix_template", config.s3.prefix_template),
                run_summary_rel_path=s3_data.get("run_summary_rel_path", config.s3.run_summary_rel_path),
                parquet_dir_rel_path=s3_data.get("parquet_dir_rel_path", config.s3.parquet_dir_rel_path),
                dq_report_rel_path=s3_data.get("dq_report_rel_path", config.s3.dq_report_rel_path),
                expected_parquet_count=int(s3_data.get("expected_parquet_count", config.s3.expected_parquet_count)),
                output_folder_name=s3_data.get("output_folder_name", config.s3.output_folder_name),
                master_upc_project_path=s3_data.get("master_upc_project_path", config.s3.master_upc_project_path),
            )

            config.execution = ExecutionConfig(
                recommended_batch_size=int(exec_data.get("recommended_batch_size", config.execution.recommended_batch_size)),
                s3_timeout_seconds=int(exec_data.get("s3_timeout_seconds", config.execution.s3_timeout_seconds)),
                save_csv_alongside_excel=bool(exec_data.get("save_csv_alongside_excel", config.execution.save_csv_alongside_excel)),
                local_output_dir=exec_data.get("local_output_dir", config.execution.local_output_dir),
            )

        return config
