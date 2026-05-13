"""
CSV导出器模块
导出漏签清单和统计数据为CSV格式
"""

import csv
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from models import MedicalRecord, Statistics, WindowAnalysis


class CSVExporter:
    """CSV导出器"""

    def __init__(self, output_dir: str = "output"):
        """
        初始化CSV导出器

        Args:
            output_dir: 输出目录
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def export_risk_records(
        self, analyses: List[WindowAnalysis], output_path: Optional[str] = None
    ) -> str:
        """
        导出漏签风险记录为CSV

        Args:
            analyses: 窗口分析结果列表
            output_path: 输出文件路径，None则自动生成

        Returns:
            输出文件路径
        """
        if output_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = self.output_dir / f"risk_records_{timestamp}.csv"
        else:
            output_path = Path(output_path)

        output_path.parent.mkdir(parents=True, exist_ok=True)

        fieldnames = [
            "record_id",
            "patient_id",
            "patient_name",
            "record_type",
            "department",
            "attending_doctor",
            "qc_inspector",
            "doctor_sign_time",
            "qc_sign_time",
            "current_status",
            "window_duration_hours",
            "risk_level",
            "risk_factors",
            "suggestions",
            "analysis_time",
        ]

        with open(output_path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()

            for analysis in analyses:
                record = analysis.record
                writer.writerow(
                    {
                        "record_id": record.record_id,
                        "patient_id": record.patient_id,
                        "patient_name": record.patient_name,
                        "record_type": record.record_type,
                        "department": record.department,
                        "attending_doctor": record.attending_doctor,
                        "qc_inspector": record.qc_inspector or "",
                        "doctor_sign_time": self._format_datetime(
                            record.doctor_sign_time
                        ),
                        "qc_sign_time": self._format_datetime(record.qc_sign_time),
                        "current_status": record.current_status.value,
                        "window_duration_hours": analysis.window_duration,
                        "risk_level": analysis.risk_level.value,
                        "risk_factors": "; ".join(analysis.risk_factors),
                        "suggestions": "; ".join(analysis.suggestions),
                        "analysis_time": self._format_datetime(analysis.analysis_time),
                    }
                )

        return str(output_path)

    def export_statistics(
        self, stats: Statistics, output_path: Optional[str] = None
    ) -> str:
        """
        导出统计数据为CSV

        Args:
            stats: 统计数据
            output_path: 输出文件路径，None则自动生成

        Returns:
            输出文件路径
        """
        if output_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = self.output_dir / f"statistics_{timestamp}.csv"
        else:
            output_path = Path(output_path)

        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)

            # 基本统计
            writer.writerow(["项目", "数值"])
            writer.writerow(["总病历数", stats.total_records])
            writer.writerow(["待签名数", stats.pending_count])
            writer.writerow(["医生已签数", stats.doctor_signed_count])
            writer.writerow(["质控已签数", stats.qc_signed_count])
            writer.writerow(["已归档数", stats.archived_count])
            writer.writerow(["平均窗口时长(小时)", round(stats.avg_window_duration, 2)])
            writer.writerow(["最大窗口时长(小时)", round(stats.max_window_duration, 2)])
            writer.writerow(["最小窗口时长(小时)", round(stats.min_window_duration, 2)])
            writer.writerow(["高风险数量", stats.high_risk_count])

            # 科室统计
            writer.writerow([])
            writer.writerow(["科室", "病历数", "平均窗口时长(小时)", "高风险数"])
            for dept, dept_stats in stats.department_stats.items():
                writer.writerow(
                    [
                        dept,
                        dept_stats.get("count", 0),
                        round(dept_stats.get("avg_duration", 0), 2),
                        dept_stats.get("high_risk_count", 0),
                    ]
                )

            # 医生统计
            writer.writerow([])
            writer.writerow(
                ["医生", "科室", "病历数", "平均窗口时长(小时)", "高风险数"]
            )
            for doctor, doc_stats in stats.doctor_stats.items():
                writer.writerow(
                    [
                        doctor,
                        doc_stats.get("department", ""),
                        doc_stats.get("count", 0),
                        round(doc_stats.get("avg_duration", 0), 2),
                        doc_stats.get("high_risk_count", 0),
                    ]
                )

            # 病历类型统计
            writer.writerow([])
            writer.writerow(["病历类型", "病历数", "平均窗口时长(小时)", "高风险数"])
            for record_type, type_stats in stats.record_type_stats.items():
                writer.writerow(
                    [
                        record_type,
                        type_stats.get("count", 0),
                        round(type_stats.get("avg_duration", 0), 2),
                        type_stats.get("high_risk_count", 0),
                    ]
                )

            # 时间分布
            if stats.time_distribution:
                writer.writerow([])
                writer.writerow(["时间段", "数量"])
                for time_period, count in sorted(stats.time_distribution.items()):
                    writer.writerow([time_period, count])

        return str(output_path)

    def export_records(
        self, records: List[MedicalRecord], output_path: Optional[str] = None
    ) -> str:
        """
        导出病历记录为CSV

        Args:
            records: 病历记录列表
            output_path: 输出文件路径，None则自动生成

        Returns:
            输出文件路径
        """
        if output_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = self.output_dir / f"records_{timestamp}.csv"
        else:
            output_path = Path(output_path)

        output_path.parent.mkdir(parents=True, exist_ok=True)

        fieldnames = [
            "record_id",
            "patient_id",
            "patient_name",
            "record_type",
            "department",
            "attending_doctor",
            "qc_inspector",
            "doctor_sign_time",
            "qc_sign_time",
            "archive_time",
            "current_status",
            "window_duration_hours",
            "created_at",
            "updated_at",
        ]

        with open(output_path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()

            for record in records:
                writer.writerow(
                    {
                        "record_id": record.record_id,
                        "patient_id": record.patient_id,
                        "patient_name": record.patient_name,
                        "record_type": record.record_type,
                        "department": record.department,
                        "attending_doctor": record.attending_doctor,
                        "qc_inspector": record.qc_inspector or "",
                        "doctor_sign_time": self._format_datetime(
                            record.doctor_sign_time
                        ),
                        "qc_sign_time": self._format_datetime(record.qc_sign_time),
                        "archive_time": self._format_datetime(record.archive_time),
                        "current_status": record.current_status.value,
                        "window_duration_hours": record.get_window_duration() or "",
                        "created_at": self._format_datetime(record.created_at),
                        "updated_at": self._format_datetime(record.updated_at),
                    }
                )

        return str(output_path)

    @staticmethod
    def _format_datetime(dt: Optional[datetime]) -> str:
        """格式化日期时间"""
        if dt is None:
            return ""
        return dt.strftime("%Y-%m-%d %H:%M:%S")
