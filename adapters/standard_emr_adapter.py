"""
标准EMR适配器
适配标准电子病历系统导出的日志格式
"""

import csv
import json
from pathlib import Path
from typing import List, Optional, Dict

from .base_adapter import BaseAdapter, AdaptedRecord
from models import SignatureEvent, MedicalRecord


class StandardEmrAdapter(BaseAdapter[AdaptedRecord]):
    """
    标准EMR适配器

    支持两种格式：
    1. CSV格式（与HIS略有不同）
       record_id,action_type,action_time,user_id,user_name,dept_name,visit_id,doc_type

    2. JSON格式
       {
         "recordId": "MR001",
         "actionType": "doctorSign",
         "actionTime": "2025-05-08 14:30:00",
         "userId": "D001",
         "userName": "张三",
         "deptName": "内科",
         "visitId": "V001",
         "docType": "入院记录"
       }
    """

    def _get_default_field_mapping(self) -> Dict[str, str]:
        """
        获取EMR系统默认字段映射

        Returns:
            字段映射字典
        """
        return {
            "record_id": "record_id",
            "action_type": "action_type",
            "action_time": "action_time",
            "user_id": "user_id",
            "user_name": "user_name",
            "dept_name": "dept_name",
            "visit_id": "visit_id",
            "doc_type": "doc_type",
            # JSON格式字段别名
            "recordId": "record_id",
            "actionType": "action_type",
            "actionTime": "action_time",
            "userId": "user_id",
            "userName": "user_name",
            "deptName": "dept_name",
            "visitId": "visit_id",
            "docType": "doc_type",
        }

    def parse_raw_line(self, line: str) -> Optional[AdaptedRecord]:
        """
        解析单行EMR日志（支持CSV和JSON格式自动检测）

        Args:
            line: 日志行

        Returns:
            AdaptedRecord或None
        """
        if not line or not line.strip():
            return None

        stripped = line.strip()
        if stripped.startswith("#") or not stripped:
            return None

        # 检测JSON格式
        if stripped.startswith("{") and stripped.endswith("}"):
            return self._parse_json_line(stripped)

        # 否则按CSV处理
        return self._parse_csv_line(line)

    def _parse_json_line(self, line: str) -> Optional[AdaptedRecord]:
        """
        解析JSON格式日志行

        Args:
            line: JSON格式日志行

        Returns:
            AdaptedRecord或None
        """
        try:
            data = json.loads(line)

            record_id = data.get("recordId") or data.get("record_id")
            if not record_id:
                return None

            action_type_raw = data.get("actionType") or data.get("action_type")
            action_type = self.normalize_event_type(action_type_raw)

            action_time_str = data.get("actionTime") or data.get("action_time")
            action_time = self.parse_timestamp(action_time_str)

            user_id = data.get("userId") or data.get("user_id")
            user_name = data.get("userName") or data.get("user_name")
            dept_name = data.get("deptName") or data.get("dept_name")
            visit_id = data.get("visitId") or data.get("visit_id")
            doc_type = data.get("docType") or data.get("doc_type")

            # 映射科室
            dept_name = self.map_department(dept_name)
            # 如果有user_id，尝试映射为医生姓名；否则使用user_name
            if user_id:
                mapped_name = self.map_doctor(user_id)
                # 如果映射结果不同于user_id（说明映射有效），使用映射结果
                if mapped_name != user_id:
                    user_name = mapped_name

            adapted = AdaptedRecord(
                record_id=str(record_id),
                patient_id=str(visit_id) if visit_id else None,
                record_type=doc_type,
                department=dept_name,
                attending_doctor=user_name or self.config.default_operator,
                source_system="EMR",
                extra_data={
                    "raw_action_type": action_type_raw,
                    "visit_id": visit_id,
                    "user_id": user_id,
                },
            )

            # 根据事件类型设置时间戳
            if action_type == "doctor_sign" and action_time:
                adapted.doctor_sign_time = action_time
            elif action_type == "qc_sign" and action_time:
                adapted.qc_sign_time = action_time
            elif action_type == "archive" and action_time:
                adapted.archive_time = action_time

            return adapted

        except (json.JSONDecodeError, KeyError, TypeError):
            return None

    def _parse_csv_line(self, line: str) -> Optional[AdaptedRecord]:
        """
        解析CSV格式日志行

        Args:
            line: CSV格式日志行

        Returns:
            AdaptedRecord或None
        """
        try:
            if '"' in line:
                reader = csv.reader(
                    [line], delimiter=self.config.csv_delimiter, quotechar='"'
                )
            else:
                reader = csv.reader([line], delimiter=self.config.csv_delimiter)

            fields = next(reader)

            # 获取字段值（使用通用映射）
            record_id = self._get_csv_field(fields, "record_id")
            if not record_id:
                return None

            action_type_raw = self._get_csv_field(fields, "action_type")
            action_type = self.normalize_event_type(action_type_raw)

            action_time_str = self._get_csv_field(fields, "action_time")
            action_time = self.parse_timestamp(action_time_str)

            user_id = self._get_csv_field(fields, "user_id")
            user_name = self._get_csv_field(fields, "user_name")
            dept_name = self._get_csv_field(fields, "dept_name")
            visit_id = self._get_csv_field(fields, "visit_id")
            doc_type = self._get_csv_field(fields, "doc_type")

            # 映射科室和医生
            dept_name = self.map_department(dept_name)
            # 如果有user_id，尝试映射为医生姓名；否则使用user_name
            if user_id:
                mapped_name = self.map_doctor(user_id)
                # 如果映射结果不同于user_id（说明映射有效），使用映射结果
                if mapped_name != user_id:
                    user_name = mapped_name

            adapted = AdaptedRecord(
                record_id=record_id,
                patient_id=visit_id,
                record_type=doc_type,
                department=dept_name,
                attending_doctor=user_name or self.config.default_operator,
                source_system="EMR",
                extra_data={
                    "raw_action_type": action_type_raw,
                    "visit_id": visit_id,
                    "user_id": user_id,
                },
            )

            # 根据事件类型设置时间戳
            if action_type == "doctor_sign" and action_time:
                adapted.doctor_sign_time = action_time
            elif action_type == "qc_sign" and action_time:
                adapted.qc_sign_time = action_time
            elif action_type == "archive" and action_time:
                adapted.archive_time = action_time

            return adapted

        except Exception:
            return None

    def _get_csv_field(self, fields: List[str], mapping_key: str) -> str:
        """
        根据字段映射获取CSV字段值

        Args:
            fields: CSV字段列表
            mapping_key: 映射键（目标字段名）

        Returns:
            字段值
        """
        # 直接使用映射键作为列索引（CSV格式约定）
        col_index_map = {
            "record_id": 0,
            "action_type": 1,
            "action_time": 2,
            "user_id": 3,
            "user_name": 4,
            "dept_name": 5,
            "visit_id": 6,
            "doc_type": 7,
        }

        index = col_index_map.get(mapping_key, -1)
        if index >= 0 and index < len(fields):
            return fields[index].strip()
        return ""

    def parse_raw_file(self, file_path: str) -> List[AdaptedRecord]:
        """
        解析EMR日志文件（支持CSV和JSON Lines格式）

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
            event_type = "doctor_sign"
            from datetime import datetime

            timestamp = datetime.now()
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
