"""
AEROsense Reports & Data Export Router (`/api/v1/reports`).
Generates and serves executive audit PDFs, multi-sheet Excel workbooks, and CSV dumps.
"""

from __future__ import annotations

import logging
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from pydantic import BaseModel

from backend.api.deps import get_auth_service, get_current_user, get_db_manager, require_permission
from backend.database.db_connection import DatabaseConnectionManager
from backend.database.sensor_repository import SensorRepository
from backend.reporting.csv_exporter import CsvDataExporter
from backend.reporting.excel_exporter import MultiTabExcelExporter
from backend.reporting.pdf_generator import EnvironmentalAuditPdfGenerator
from backend.services.anomaly_service import AnomalyService
from backend.services.auth_service import AuthService

logger = logging.getLogger("aerosense.api.reports")
router = APIRouter(prefix="/reports", tags=["Reports"])

REPORTS_DIR = Path("data") / "reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)


class GenerateReportRequest(BaseModel):
    title: str = "Environmental Audit Report"
    report_format: str = "csv"  # "pdf", "csv", or "excel"
    start_date: Optional[str] = None
    end_date: Optional[str] = None


@router.get("")
def list_generated_reports(
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
) -> Dict[str, Any]:
    """List previously generated reporting artifacts."""
    with db_mgr.get_connection() as conn:
        rows = conn.execute("SELECT * FROM reports ORDER BY id DESC;").fetchall()
        reports = [dict(r) for r in rows]

    return {"reports": reports, "total": len(reports)}


@router.post("/generate", status_code=status.HTTP_201_CREATED)
def generate_report(
    payload: GenerateReportRequest,
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
    auth_service: AuthService = Depends(get_auth_service),
    current_user: Dict[str, Any] = Depends(require_permission("export:reports")),
) -> Dict[str, Any]:
    """Generate a downloadable PDF, Excel workbook, or CSV report file."""
    fmt = payload.report_format.lower().strip()
    if fmt not in ("pdf", "csv", "excel", "xlsx"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Supported formats are: 'pdf', 'csv', 'excel'.",
        )

    repo = SensorRepository(db_mgr)
    if payload.start_date and payload.end_date:
        readings_df = repo.get_readings_by_date_range(payload.start_date, payload.end_date)
    else:
        readings_df = repo.get_readings_dataframe(limit=5000)

    report_id = f"rep_{uuid.uuid4().hex[:10]}"
    now_iso = datetime.now(timezone.utc).isoformat()
    now_tag = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    file_name = f"aerosense_{fmt}_{now_tag}.{ 'xlsx' if fmt in ('excel', 'xlsx') else fmt }"
    out_path = REPORTS_DIR / file_name

    try:
        if fmt == "csv":
            csv_bytes = CsvDataExporter().export_readings_csv(
                readings_df,
                start_date=payload.start_date,
                end_date=payload.end_date,
            )
            out_path.write_bytes(csv_bytes)
        elif fmt in ("excel", "xlsx"):
            anom_df = AnomalyService(db_mgr).get_anomalies_dataframe(limit=500)
            excel_bytes = MultiTabExcelExporter().export_complete_workbook(
                readings_df=readings_df,
                anomalies_df=anom_df,
            )
            out_path.write_bytes(excel_bytes)
        elif fmt == "pdf":
            anom_df = AnomalyService(db_mgr).get_anomalies_dataframe(limit=100)
            generator = EnvironmentalAuditPdfGenerator(str(out_path))
            generator.generate(readings_df=readings_df, anomalies_df=anom_df)
    except Exception as exc:
        logger.error(f"Failed to generate {fmt} report: {exc}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Report generation error: {exc}")

    size_bytes = out_path.stat().st_size if out_path.exists() else 0

    with db_mgr.transaction() as conn:
        conn.execute(
            """
            INSERT INTO reports (
                report_id, title, report_format, start_date, end_date,
                file_path, file_size_bytes, generated_by, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'READY', ?);
            """,
            (
                report_id,
                payload.title,
                fmt.upper(),
                payload.start_date,
                payload.end_date,
                str(out_path),
                size_bytes,
                current_user["email"],
                now_iso,
            ),
        )

    auth_service.log_audit(
        actor=current_user["email"],
        action="GENERATE_REPORT",
        resource_type="reports",
        resource_id=report_id,
        details={"format": fmt, "file_name": file_name, "size_bytes": size_bytes},
    )

    return {
        "report_id": report_id,
        "title": payload.title,
        "format": fmt.upper(),
        "file_name": file_name,
        "file_size_bytes": size_bytes,
        "download_url": f"/api/v1/reports/{report_id}/download",
    }


@router.get("/{report_id}/download")
def download_report_file(
    report_id: str,
    db_mgr: DatabaseConnectionManager = Depends(get_db_manager),
):
    """Download a generated report artifact."""
    with db_mgr.get_connection() as conn:
        row = conn.execute("SELECT * FROM reports WHERE report_id = ? LIMIT 1;", (report_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")
        rep = dict(row)

    file_path = Path(rep["file_path"])
    if not file_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report file not found on disk.")

    media_types = {
        "PDF": "application/pdf",
        "CSV": "text/csv",
        "EXCEL": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "XLSX": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    }
    media_type = media_types.get(rep["report_format"].upper(), "application/octet-stream")

    return FileResponse(
        path=str(file_path),
        filename=file_path.name,
        media_type=media_type,
    )
