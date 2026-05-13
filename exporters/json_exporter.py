"""
JSON导出器模块
导出完整分析结果为JSON格式
"""

import json
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Any, Dict

from models import MedicalRecord, Statistics, WindowAnalysis


class JSONExporter:
    """JSON导出器"""

    def __init__(self, output_dir: str = "output"):
        """
        初始化JSON导出器

        Args:
            output_dir: 输出目录
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def export_full_analysis(
        self,
        records: List[MedicalRecord],
        analyses: List[WindowAnalysis],
        stats: Statistics,
        output_path: Optional[str] = None,
    ) -> str:
        """
        导出完整分析结果为JSON

        Args:
            records: 病历记录列表
            analyses: 窗口分析结果列表
            stats: 统计数据
            output_path: 输出文件路径，None则自动生成

        Returns:
            输出文件路径
        """
        if output_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = self.output_dir / f"full_analysis_{timestamp}.json"
        else:
            output_path = Path(output_path)

        output_path.parent.mkdir(parents=True, exist_ok=True)

        data = {
            "export_time": datetime.now().isoformat(),
            "summary": {
                "total_records": stats.total_records,
                "pending_count": stats.pending_count,
                "doctor_signed_count": stats.doctor_signed_count,
                "qc_signed_count": stats.qc_signed_count,
                "archived_count": stats.archived_count,
                "avg_window_duration": round(stats.avg_window_duration, 2),
                "max_window_duration": round(stats.max_window_duration, 2),
                "min_window_duration": round(stats.min_window_duration, 2),
                "high_risk_count": stats.high_risk_count,
            },
            "statistics": self._serialize_statistics(stats),
            "risk_records": [self._serialize_analysis(a) for a in analyses],
            "records": [self._serialize_record(r) for r in records],
        }

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        return str(output_path)

    def export_analyses(
        self, analyses: List[WindowAnalysis], output_path: Optional[str] = None
    ) -> str:
        """
        导出分析结果为JSON

        Args:
            analyses: 窗口分析结果列表
            output_path: 输出文件路径，None则自动生成

        Returns:
            输出文件路径
        """
        if output_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = self.output_dir / f"analyses_{timestamp}.json"
        else:
            output_path = Path(output_path)

        output_path.parent.mkdir(parents=True, exist_ok=True)

        data = {
            "export_time": datetime.now().isoformat(),
            "total_count": len(analyses),
            "analyses": [self._serialize_analysis(a) for a in analyses],
        }

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        return str(output_path)

    def export_records(
        self, records: List[MedicalRecord], output_path: Optional[str] = None
    ) -> str:
        """
        导出病历记录为JSON

        Args:
            records: 病历记录列表
            output_path: 输出文件路径，None则自动生成

        Returns:
            输出文件路径
        """
        if output_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = self.output_dir / f"records_{timestamp}.json"
        else:
            output_path = Path(output_path)

        output_path.parent.mkdir(parents=True, exist_ok=True)

        data = {
            "export_time": datetime.now().isoformat(),
            "total_count": len(records),
            "records": [self._serialize_record(r) for r in records],
        }

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        return str(output_path)

    def export_statistics(
        self, stats: Statistics, output_path: Optional[str] = None
    ) -> str:
        """
        导出统计数据为JSON

        Args:
            stats: 统计数据
            output_path: 输出文件路径，None则自动生成

        Returns:
            输出文件路径
        """
        if output_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = self.output_dir / f"statistics_{timestamp}.json"
        else:
            output_path = Path(output_path)

        output_path.parent.mkdir(parents=True, exist_ok=True)

        data = {
            "export_time": datetime.now().isoformat(),
            "statistics": self._serialize_statistics(stats),
        }

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        return str(output_path)

    def _serialize_record(self, record: MedicalRecord) -> Dict[str, Any]:
        """序列化病历记录"""
        return {
            "record_id": record.record_id,
            "patient_id": record.patient_id,
            "patient_name": record.patient_name,
            "record_type": record.record_type,
            "department": record.department,
            "attending_doctor": record.attending_doctor,
            "qc_inspector": record.qc_inspector,
            "doctor_sign_time": self._format_datetime(record.doctor_sign_time),
            "qc_sign_time": self._format_datetime(record.qc_sign_time),
            "archive_time": self._format_datetime(record.archive_time),
            "current_status": record.current_status.value,
            "window_duration_hours": record.get_window_duration(),
            "created_at": self._format_datetime(record.created_at),
            "updated_at": self._format_datetime(record.updated_at),
        }

    def _serialize_analysis(self, analysis: WindowAnalysis) -> Dict[str, Any]:
        """序列化窗口分析结果"""
        return {
            "record": self._serialize_record(analysis.record),
            "window_duration": analysis.window_duration,
            "risk_level": analysis.risk_level.value,
            "risk_factors": analysis.risk_factors,
            "suggestions": analysis.suggestions,
            "analysis_time": self._format_datetime(analysis.analysis_time),
            "notes": analysis.notes,
        }

    def _serialize_statistics(self, stats: Statistics) -> Dict[str, Any]:
        """序列化统计数据"""
        return {
            "total_records": stats.total_records,
            "pending_count": stats.pending_count,
            "doctor_signed_count": stats.doctor_signed_count,
            "qc_signed_count": stats.qc_signed_count,
            "archived_count": stats.archived_count,
            "avg_window_duration": round(stats.avg_window_duration, 2),
            "max_window_duration": round(stats.max_window_duration, 2),
            "min_window_duration": round(stats.min_window_duration, 2),
            "high_risk_count": stats.high_risk_count,
            "department_stats": stats.department_stats,
            "doctor_stats": stats.doctor_stats,
            "record_type_stats": stats.record_type_stats,
            "time_distribution": stats.time_distribution,
        }

    @staticmethod
    def _format_datetime(dt) -> Optional[str]:
        """格式化日期时间"""
        if dt is None:
            return None
        if isinstance(dt, datetime):
            return dt.strftime("%Y-%m-%d %H:%M:%S")
        return str(dt)
