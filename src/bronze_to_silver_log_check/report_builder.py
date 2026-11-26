from __future__ import annotations

import io
import logging
from pathlib import Path
from typing import List, Tuple

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .log_parser import SurveyLogResult

logger = logging.getLogger(__name__)


# Two-tier header definition
# Tier 1: Group name and column span (start_col_1based, end_col_1based)
HEADER_GROUPS = [
    ("run_summary", 1, 15),
    ("Parquet status", 16, 16),
    ("dq_report", 17, 22),
]

# Tier 2: Column names
HEADER_COLUMNS = [
    # run_summary
    "started",
    "finished",
    "seconds",
    "zone",
    "phase",
    "cycle",
    "upc",
    "status",
    "tables",
    "rows",
    "dq_pass",
    "dq_warn",
    "dq_fail",
    "dq_skip",
    "error",
    # Parquet status
    "18 parquets",
    # dq_report
    "status",
    "fail_count",
    "section",
    "check",
    "scope",
    "detail",
]


class ReportBuilder:
    """Builds formatted Excel and CSV reports according to exact specification."""

    def __init__(self, results: List[SurveyLogResult]):
        self.results = results

    def build_excel_workbook(self) -> openpyxl.Workbook:
        """Create openpyxl Workbook with two-tier headers, custom cell formatting, and red fill."""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Survey Logs Check"

        # Styles
        font_tier1 = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        fill_tier1_run = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")  # Navy
        fill_tier1_parquet = PatternFill(start_color="2F5597", end_color="2F5597", fill_type="solid")  # Blue
        fill_tier1_dq = PatternFill(start_color="203764", end_color="203764", fill_type="solid")  # Dark Blue

        font_tier2 = Font(name="Calibri", size=10, bold=True, color="000000")
        fill_tier2 = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")  # Soft light blue

        thin_side = Side(border_style="thin", color="BFBFBF")
        thin_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

        align_center = Alignment(horizontal="center", vertical="center", wrap_text=True)
        align_left = Alignment(horizontal="left", vertical="center", wrap_text=True)

        # Highlight fills for status and parquet
        red_fill = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")  # Light red
        red_font = Font(name="Calibri", size=10, bold=True, color="9C0006")  # Dark red

        green_fill = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")  # Light green
        green_font = Font(name="Calibri", size=10, color="006100")

        # Row 1: Group Headers
        ws.row_dimensions[1].height = 24
        for group_name, start_col, end_col in HEADER_GROUPS:
            if start_col == end_col:
                cell = ws.cell(row=1, column=start_col, value=group_name)
            else:
                ws.merge_cells(start_row=1, start_column=start_col, end_row=1, end_column=end_col)
                cell = ws.cell(row=1, column=start_col, value=group_name)

            # Pick group fill
            if group_name == "run_summary":
                grp_fill = fill_tier1_run
            elif group_name == "Parquet status":
                grp_fill = fill_tier1_parquet
            else:
                grp_fill = fill_tier1_dq

            for c in range(start_col, end_col + 1):
                cur_cell = ws.cell(row=1, column=c)
                cur_cell.fill = grp_fill
                cur_cell.font = font_tier1
                cur_cell.alignment = align_center
                cur_cell.border = thin_border

        # Row 2: Sub-headers
        ws.row_dimensions[2].height = 20
        for col_idx, col_name in enumerate(HEADER_COLUMNS, start=1):
            cell = ws.cell(row=2, column=col_idx, value=col_name)
            cell.font = font_tier2
            cell.fill = fill_tier2
            cell.alignment = align_center
            cell.border = thin_border

        # Freeze header panes
        ws.freeze_panes = "A3"

        # Row 3+: Data Rows
        row_num = 3
        for res in self.results:
            ws.row_dimensions[row_num].height = 20
            row_dict = res.to_row_dict()

            row_values = [
                row_dict["started"],
                row_dict["finished"],
                row_dict["seconds"],
                row_dict["zone"],
                row_dict["phase"],
                row_dict["cycle"],
                row_dict["upc"],
                row_dict["status"],
                row_dict["tables"],
                row_dict["rows"],
                row_dict["dq_pass"],
                row_dict["dq_warn"],
                row_dict["dq_fail"],
                row_dict["dq_skip"],
                row_dict["error"],
                row_dict["18 parquets"],
                row_dict["status_dq"],
                row_dict["fail_count"],
                row_dict["section"],
                row_dict["check"],
                row_dict["scope"],
                row_dict["detail"],
            ]

            for col_idx, val in enumerate(row_values, start=1):
                cell = ws.cell(row=row_num, column=col_idx, value=val)
                cell.font = Font(name="Calibri", size=10)
                cell.border = thin_border

                # Center align status, counts, flags, align left text details
                if col_idx in [1, 2, 3, 4, 5, 6, 8, 9, 10, 11, 12, 13, 14, 16, 17, 18]:
                    cell.alignment = align_center
                else:
                    cell.alignment = align_left

                # Condition 1: "if 18 parquets populated then YES other NO and if NO then put this in red cell"
                # Column 16 is '18 parquets'
                if col_idx == 16:
                    if str(val).strip().upper() == "NO":
                        cell.fill = red_fill
                        cell.font = red_font
                    elif str(val).strip().upper() == "YES":
                        cell.fill = green_fill
                        cell.font = green_font

                # Condition 2: dq_report status (Column 17)
                if col_idx == 17:
                    if str(val).strip().upper() == "FAIL":
                        cell.fill = red_fill
                        cell.font = red_font
                    elif str(val).strip().upper() == "PASS":
                        cell.fill = green_fill
                        cell.font = green_font

                # Highlight run_summary error / not found (Column 8)
                if col_idx == 8 and str(val).strip().upper() in ["NOT_FOUND", "ERROR", "FAILED", "MISSING_LOG"]:
                    cell.fill = red_fill
                    cell.font = red_font

            row_num += 1

        # Auto-adjust column widths
        for col in ws.columns:
            max_len = 0
            col_letter = get_column_letter(col[0].column)
            for cell in col:
                # Avoid merged cells affecting width calculation excessively
                if cell.row == 1:
                    continue
                v_str = str(cell.value or "")
                if len(v_str) > max_len:
                    max_len = len(v_str)
            ws.column_dimensions[col_letter].width = max(max_len + 3, 12)

        return wb

    def save_excel(self, output_path: str) -> str:
        """Save workbook to a file path."""
        p = Path(output_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        wb = self.build_excel_workbook()
        wb.save(str(p))
        logger.info(f"Report saved to {p}")
        return str(p)

    def save_csv(self, output_path: str) -> str:
        """Save data as CSV with clear column headers."""
        import csv

        p = Path(output_path)
        p.parent.mkdir(parents=True, exist_ok=True)

        # For CSV, prefix dq columns to ensure no collision with run_summary
        csv_headers = [
            "started", "finished", "seconds", "zone", "phase", "cycle", "upc",
            "status", "tables", "rows", "dq_pass", "dq_warn", "dq_fail", "dq_skip", "error",
            "18_parquets", "dq_status", "dq_fail_count", "dq_section", "dq_check", "dq_scope", "dq_detail"
        ]

        with open(p, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(csv_headers)
            for res in self.results:
                r = res.to_row_dict()
                writer.writerow([
                    r["started"], r["finished"], r["seconds"], r["zone"], r["phase"], r["cycle"], r["upc"],
                    r["status"], r["tables"], r["rows"], r["dq_pass"], r["dq_warn"], r["dq_fail"], r["dq_skip"], r["error"],
                    r["18 parquets"], r["status_dq"], r["fail_count"], r["section"], r["check"], r["scope"], r["detail"]
                ])

        logger.info(f"CSV report saved to {p}")
        return str(p)

    def get_excel_bytes(self) -> bytes:
        """Return Excel workbook as in-memory bytes."""
        wb = self.build_excel_workbook()
        stream = io.BytesIO()
        wb.save(stream)
        stream.seek(0)
        return stream.getvalue()
