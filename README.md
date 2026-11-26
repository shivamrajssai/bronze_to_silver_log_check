# Bronze to Silver Survey Log Verification Tool

A robust data pipeline verification and monitoring tool for **Bronze to Silver** survey processing in AWS S3.

It automatically inspects survey runs in batches (typically 20 surveys per `.txt` file), verifies execution summaries, validates that exactly **18 KPI parquet tables** were generated, checks data quality reports (`dq_report.csv`), and produces formatted Excel reports with conditional color coding (red-flagging missing parquets or DQ failures) saved directly back to S3.

---

## Architecture & S3 Hierarchy

### S3 Survey Location
Surveys reside under the base prefix:
```
s3://dhms-new-stgae/DHMS/NSV/Silver/
```

Each survey is identified by:
- **Zone**: `B`, `A`, `C`, `D`, `E` (auto-discovered if omitted or searched across candidates)
- **Phase**: e.g., `1`
- **Cycle**: e.g., `2`
- **UPC**: e.g., `N_02001_02008_RJ`

The full prefix pattern is:
```
s3://dhms-new-stgae/DHMS/NSV/Silver/Zone={z}/Phase={phase}/Cycle={cycle}/UPC={u}/
```

### Verified Files per Survey

| Target Component | S3 Relative Path | Verification Rule |
| :--- | :--- | :--- |
| **Run Summary** | `dlm_logs/run_summary.csv` | Reads `started`, `finished`, `seconds`, `status`, `tables`, `rows`, `dq_pass`, `dq_warn`, `dq_fail`, `dq_skip`, `error`. |
| **KPI Parquets** | `dlm_kpi_new/*.parquet` | Checks if **exactly 18 parquet files** are populated. Outputs `YES` if 18, `NO` otherwise (**cell filled with red in Excel**). |
| **Data Quality Report** | `dlm_logs/dq_report.csv` | Checks check status. If any check fails: `status = FAIL`, calculates `fail_count`, and formats failed `section`, `check`, `scope`, `detail` as `{ name }` (1 fail) or `{ name1 : name2 }` (multiple fails). |

### Output Destination
As specified:
```
Base Prefix: s3://dhms-new-stgae/DHMS/NSV/Silver/
Folder:      logs check/
File:        <batch_file_stem>.xlsx (and .csv)
```
For example, for batch file `batch/sample_batch_20.txt`, the output is saved to:
- **S3**: `s3://dhms-new-stgae/DHMS/NSV/Silver/logs check/sample_batch_20.xlsx`
- **Local**: `output/logs_check/sample_batch_20.xlsx`

---

## Output Report Structure

The generated Excel file contains a **two-tier grouped header**:

```
+---------------------------------------------------------------------------------------------------------+----------------+---------------------------------------------------------+
|                                               run_summary                                               | Parquet status |                        dq_report                        |
+---------+----------+---------+------+-------+-------+------------------+---------+--------+------+---------+----------------+--------+------------+-----------+-------+-------+--------+
| started | finished | seconds | zone | phase | cycle | upc              | status  | tables | rows | dq_pass | 18 parquets    | status | fail_count | section   | check | scope | detail |
+---------+----------+---------+------+-------+-------+------------------+---------+--------+------+---------+----------------+--------+------------+-----------+-------+-------+--------+
| 11/20...| 11/20... | 1633    | B    | 1     | 2     | N_02001_02008_RJ | SUCCESS | 18     | 453K | 144     | YES            | PASS   | 0          |           |       |       |        |
+---------+----------+---------+------+-------+-------+------------------+---------+--------+------+---------+----------------+--------+------------+-----------+-------+-------+--------+
```

### Visual Highlights
- **`18 parquets`**: If `NO` (i.e. count != 18), the cell is highlighted with a **RED background** and dark red text. If `YES`, it is styled in light green.
- **`dq_report status`**: If `FAIL`, styled in red. If `PASS`, styled in light green.
- **Headers**: Styled with dark professional theme and frozen panes for easy scrolling.

---

## Repository Structure

```
bronze_to_silver_log_check/
├── .github/
│   └── workflows/
│       └── ci.yml                 # GitHub Actions CI workflow
├── batch/
│   ├── README.md                  # Guide for batch input files
│   ├── sample_batch_20.txt        # Example batch with 20 surveys
│   └── sample_batch_without_zone.txt # Example with auto-discovery
├── config/
│   ├── config.yaml                # Main configuration file
│   └── config_example.yaml        # Template configuration
├── output/
│   └── .gitkeep                   # Local generated reports
├── src/
│   └── bronze_to_silver_log_check/
│       ├── __init__.py
│       ├── cli.py                 # CLI argument parsing and batch orchestration
│       ├── config.py              # Application configuration models
│       ├── log_parser.py          # Log reading, parquet counting, DQ bracket formatting
│       ├── report_builder.py      # Openpyxl styled Excel and CSV report generator
│       ├── s3_service.py          # Boto3 S3 client with prefix listing and retries
│       ├── survey_finder.py       # Batch file parser and candidate zone discovery
│       └── utils.py               # Unified logging setup
├── tests/
│   ├── __init__.py
│   ├── test_cli.py                # End-to-end integration tests
│   ├── test_config.py             # Config loading unit tests
│   ├── test_log_parser.py         # Log parser and bracket formatter tests
│   ├── test_report_builder.py     # Excel headers, cell styles and conditional formatting tests
│   └── test_survey_finder.py      # Batch parsing and zone auto-discovery tests
├── main.py                        # Executable entry point
├── pyproject.toml                 # Modern Python package specification
├── requirements.txt               # Dependencies
├── setup.py                       # Packaging setup
└── README.md                      # Documentation
```

---

## Quickstart

### 1. Prerequisites
- Python 3.9+
- AWS credentials configured (via `~/.aws/credentials`, environment variables `AWS_ACCESS_KEY_ID` & `AWS_SECRET_ACCESS_KEY`, or IAM role)

### 2. Installation
Clone the repository and install dependencies:
```bash
git clone <your-repo-url>
cd bronze_to_silver_log_check
pip install -r requirements.txt
```

### 3. Prepare Batch Files
Add your batch file under `batch/`, e.g. `batch/surveys_batch_01.txt`:
```csv
# zone,phase,cycle,upc
B,1,2,N_02001_02008_RJ
B,1,2,N_02001_02009_RJ
A,1,1,N_01001_01001_DL
```
*Note: If `zone` is omitted (e.g. `1,2,N_02001_02008_RJ`), the tool will automatically search candidate zones `(B, A, C, D, E)` in S3.*

### 4. Running the Tool

#### Default Execution:
Inspects the batch file and uploads the resulting report to S3:
```bash
python3 main.py -b batch/sample_batch_20.txt
```

#### Run Offline / Local Only (Skip S3 Upload):
```bash
python3 main.py -b batch/sample_batch_20.txt --no-s3-upload
```

#### Override S3 Base Prefix:
```bash
python3 main.py -b batch/sample_batch_20.txt --base-prefix s3://dhms-new-stgae/DHMS/NSV/Silver/
```

#### CLI Options:
| Flag | Description | Default |
| :--- | :--- | :--- |
| `-b`, `--batch-file` | Path to the batch `.txt` file containing surveys | Auto-detects in `batch/` |
| `-c`, `--config` | Path to configuration YAML | `config/config.yaml` |
| `--base-prefix` | S3 base prefix override | `s3://dhms-new-stgae/DHMS/NSV/Silver/` |
| `-o`, `--output-dir` | Local report output directory | `output` |
| `--s3-upload` | Upload report to S3 `<base_prefix>/logs check/` | `True` |
| `--no-s3-upload` | Do not upload to S3 | `False` |
| `-v`, `--verbose` | Enable debug logging | `False` |

---

## Running Tests

Run the full automated test suite:
```bash
PYTHONPATH=src python3 -m unittest discover -s tests -p "test_*.py" -v
```

---

## Pushing to GitHub

To push this repository to your GitHub account:
```bash
git remote add origin https://github.com/<your-username>/bronze_to_silver_log_check.git
git branch -M main
git push -u origin main
```
