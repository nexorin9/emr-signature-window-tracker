"""
标准HIS适配器
适配标准HIS系统导出的日志格式
"""

import csv
from pathlib import Path
from typing import List, Optional, Dict

from .base_adapter import BaseAdapter, AdaptedRecord
from models import SignatureEvent, MedicalRecord


class StandardHisAdapter(BaseAdapter[AdaptedRecord]):
    """
    标准HIS适配器

    支持的CSV格式：
    record_id,event_type,timestamp,operator,department,patient_id,patient_name,record_type,doctor_code,qc_code

    示例行：
    MR001,doctor_sign,2025-05-08 14:30:00,张三,内科,PAT001,李四,入院记录,D001,Q001
    MR001,qc_sign,2025-05-08 16:30:00,王五,内科,PAT001,李四,入院记录,D001,Q001
    """

    def _get_default_field_mapping(self) -> Dict[str, str]:
        """
        获取HIS系统默认字段映射

        Returns:
            字段映射字典 {CSV列名: 目标字段}
        """
        return {
            "record_id": "record_id",
            "event_type": "event_type",
            "timestamp": "timestamp",
            "operator": "operator",
            "department": "department",
            "patient_id": "patient_id",
            "patient_name": "patient_name",
            "record_type": "record_type",
            "doctor_code": "doctor_code",
            "qc_code": "qc_code",
        }

    def parse_raw_line(self, line: str) -> Optional[AdaptedRecord]:
        """
        解析单行HIS日志

        Args:
            line: CSV格式日志行

        Returns:
            AdaptedRecord或None
        """
        if not line or not line.strip():
            return None

        # 跳过注释行和空行
        stripped = line.strip()
        if stripped.startswith("#") or not stripped:
            return None

        try:
            # 解析CSV
            if '"' in line:
                reader = csv.reader(
                    [line], delimiter=self.config.csv_delimiter, quotechar='"'
                )
            else:
                reader = csv.reader([line], delimiter=self.config.csv_delimiter)

            fields = next(reader)

            # 获取字段值
            record_id = self._get_csv_field(fields, "record_id")
            if not record_id:
                return None

            event_type_raw = self._get_csv_field(fields, "event_type")
            event_type = self.normalize_event_type(event_type_raw)

            timestamp_str = self._get_csv_field(fields, "timestamp")
            timestamp = self.parse_timestamp(timestamp_str)

            operator = self._get_csv_field(fields, "operator")
            department = self._get_csv_field(fields, "department")
            patient_id = self._get_csv_field(fields, "patient_id")
            patient_name = self._get_csv_field(fields, "patient_name")
            record_type = self._get_csv_field(fields, "record_type")
            doctor_code = self._get_csv_field(fields, "doctor_code")
            qc_code = self._get_csv_field(fields, "qc_code")

            # 映射科室和医生
            department = self.map_department(department)
            doctor_name = self.map_doctor(doctor_code)
            qc_name = self.map_doctor(qc_code) if qc_code else None

            # 构建AdaptedRecord
            adapted = AdaptedRecord(
                record_id=record_id,
                patient_id=patient_id,
                patient_name=patient_name,
                record_type=record_type,
                department=department,
                attending_doctor=doctor_name,
                qc_inspector=qc_name,
                source_system="HIS",
            )

            # 根据事件类型设置对应的时间戳
            if event_type == "doctor_sign" and timestamp:
                adapted.doctor_sign_time = timestamp
                adapted.attending_doctor = operator
            elif event_type == "qc_sign" and timestamp:
                adapted.qc_sign_time = timestamp
                adapted.qc_inspector = operator
            elif event_type == "archive" and timestamp:
                adapted.archive_time = timestamp

            # 保存额外数据
            if doctor_code:
                adapted.extra_data["doctor_code"] = doctor_code
            if qc_code:
                adapted.extra_data["qc_code"] = qc_code
            if event_type_raw:
                adapted.extra_data["raw_event_type"] = event_type_raw

            return adapted

        except Exception:
            return None

    # CSV列索引（固定顺序）
    CSV_COLUMN_INDEX = {
        "record_id": 0,
        "event_type": 1,
        "timestamp": 2,
        "operator": 3,
        "department": 4,
        "patient_id": 5,
        "patient_name": 6,
        "record_type": 7,
        "doctor_code": 8,
        "qc_code": 9,
    }

    def _get_csv_field(self, fields: List[str], mapping_key: str) -> str:
        """
        根据字段映射获取CSV字段值

        Args:
            fields: CSV字段列表
            mapping_key: 映射键（目标字段名）

        Returns:
            字段值
        """
        index = self.CSV_COLUMN_INDEX.get(mapping_key, -1)
        if index >= 0 and index < len(fields):
            return fields[index].strip()
        return ""

    def parse_raw_file(self, file_path: str) -> List[AdaptedRecord]:
        """
        解析HIS日志文件

        Args:
            file_path: 文件路径

        Returns:
            AdaptedRecord列表
        """
        entries = []

        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"文件不存在: {file_path}")

        with open(path, "r", encoding=self.config.encoding) as f:
            for line in f:
                entry = self.parse_raw_line(line)
                if entry is not None:
                    entries.append(entry)

        return entries

    def to_signature_event(self, adapted: AdaptedRecord) -> SignatureEvent:
        """
        将AdaptedRecord转换为SignatureEvent

        Args:
            adapted: 适配后的记录

        Returns:
            SignatureEvent对象
        """
        # 根据已有时间戳确定事件类型
        if adapted.archive_time:
            event_type = "archive"
            timestamp = adapted.archive_time
            operator = adapted.attending_doctor
        elif adapted.qc_sign_time:
            event_type = "qc_sign"
            timestamp = adapted.qc_sign_time
            operator = adapted.qc_inspector or adapted.attending_doctor
        elif adapted.doctor_sign_time:
            event_type = "doctor_sign"
            timestamp = adapted.doctor_sign_time
            operator = adapted.attending_doctor
        else:
            # 默认为医生签名事件
            event_type = "doctor_sign"
            timestamp = (
                adapted.extra_data.get("timestamp") if adapted.extra_data else None
            )
            from datetime import datetime

            timestamp = timestamp or datetime.now()
            operator = adapted.attending_doctor

        return SignatureEvent(
            event_id=f"{adapted.record_id}_{event_type}_{timestamp.strftime('%Y%m%d%H%M%S')}",
            record_id=adapted.record_id,
            event_type=event_type,
            timestamp=timestamp,
            operator=operator,
            department=adapted.department,
            source_system=adapted.source_system,
            extra_data=adapted.extra_data,
        )

    def to_medical_record(self, adapted: AdaptedRecord) -> MedicalRecord:
        """
        将AdaptedRecord转换为MedicalRecord

        Args:
            adapted: 适配后的记录

        Returns:
            MedicalRecord对象
        """
        return adapted.to_medical_record()

    def merge_records(self, records: List[AdaptedRecord]) -> List[AdaptedRecord]:
        """
        合并同一病历的多条记录

        同一病历可能在不同时间有多条记录，此方法将它们合并为一条完整记录

        Args:
            records: AdaptedRecord列表

        Returns:
            合并后的记录列表
        """
        record_dict: Dict[str, AdaptedRecord] = {}

        for record in records:
            if record.record_id not in record_dict:
                record_dict[record.record_id] = record
            else:
                existing = record_dict[record.record_id]
                # 合并时间戳（取最晚的）
                if record.doctor_sign_time and (
                    not existing.doctor_sign_time
                    or record.doctor_sign_time > existing.doctor_sign_time
                ):
                    existing.doctor_sign_time = record.doctor_sign_time
                if record.qc_sign_time and (
                    not existing.qc_sign_time
                    or record.qc_sign_time > existing.qc_sign_time
                ):
                    existing.qc_sign_time = record.qc_sign_time
                if record.archive_time and (
                    not existing.archive_time
                    or record.archive_time > existing.archive_time
                ):
                    existing.archive_time = record.archive_time
                # 合并额外数据
                existing.extra_data.update(record.extra_data)

        return list(record_dict.values())
