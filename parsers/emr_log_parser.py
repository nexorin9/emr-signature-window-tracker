"""
EMR日志解析器
从EMR（电子病历）系统日志中提取签名事件
EMR日志格式可能与HIS不同，可能包含更多病历内容信息
"""

import csv
import json
from typing import List, Optional, Dict, Any
from pathlib import Path

from .base_parser import BaseParser, ParsedLogEntry


class EmrLogParser(BaseParser):
    """EMR日志解析器"""

    # EMR日志事件类型映射（EMR可能有更丰富的类型）
    EVENT_TYPE_MAP = {
        "doctor_sign": [
            "doctor_sign",
            "doctor_signature",
            "医生签名",
            "电子签名",
            "physician_sign",
            "attending_sign",
            "main_doctor_sign",
        ],
        "qc_sign": [
            "qc_sign",
            "qc_signature",
            "质控签名",
            "质控签章",
            "quality_sign",
            "review_sign",
            "audit_sign",
        ],
        "archive": ["archive", "归档", "归档完成", "filed", "completed"],
    }

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        初始化EMR日志解析器

        Args:
            config: 解析配置
                - field_mapping: 字段映射字典
                - timestamp_formats: 时间戳格式列表
                - department_code_map: 科室代码映射
                - record_type_map: 病历类型映射
        """
        super().__init__(config)
        self.department_code_map = self.config.get("department_code_map", {})
        self.record_type_map = self.config.get("record_type_map", {})
        self.csv_delimiter = self.config.get("csv_delimiter", ",")

    def _normalize_event_type(self, raw_type: str) -> Optional[str]:
        """
        规范化事件类型

        Args:
            raw_type: 原始事件类型

        Returns:
            规范化后的事件类型
        """
        if not raw_type:
            return None

        raw_lower = raw_type.lower().strip()

        for standard_type, aliases in self.EVENT_TYPE_MAP.items():
            if raw_lower in aliases or raw_lower == standard_type:
                return standard_type

        return None

    def parse_line(self, line: str) -> Optional[ParsedLogEntry]:
        """
        解析单行EMR日志（支持CSV和JSON格式）

        CSV格式：
        record_id,event_type,timestamp,operator,department,patient_id,record_type,content_id,...

        JSON格式：
        {"record_id":"...","event_type":"...","timestamp":"...","operator":"...",...}

        Args:
            line: 日志行

        Returns:
            ParsedLogEntry 或 None
        """
        if not line or not line.strip():
            return None

        # 跳过注释行
        if line.strip().startswith("#"):
            return None

        # 跳过空行
        if not line.strip():
            return None

        # 判断格式
        line = line.strip()
        if line.startswith("{"):
            return self._parse_json_line(line)
        else:
            return self._parse_csv_line(line)

    def _parse_json_line(self, line: str) -> Optional[ParsedLogEntry]:
        """
        解析JSON格式日志行

        Args:
            line: 日志行

        Returns:
            ParsedLogEntry 或 None
        """
        try:
            data = json.loads(line)

            event_type_raw = data.get("event_type", "")
            event_type = self._normalize_event_type(event_type_raw)
            if event_type is None:
                return None

            timestamp_str = data.get("timestamp", "")
            timestamp = self.parse_timestamp(timestamp_str)
            if timestamp is None:
                return None

            record_id = data.get("record_id", "")
            operator = data.get("operator", data.get("user", data.get("username", "")))
            department = data.get("department", data.get("dept", ""))
            patient_id = data.get("patient_id", data.get("patient", ""))

            # 转换科室代码为名称
            if department in self.department_code_map:
                department = self.department_code_map[department]

            # 提取额外数据
            extra_data = {}
            for key, value in data.items():
                if key not in (
                    "record_id",
                    "event_type",
                    "timestamp",
                    "operator",
                    "department",
                    "patient_id",
                ):
                    extra_data[key] = value

            return ParsedLogEntry(
                record_id=record_id,
                event_type=event_type,
                timestamp=timestamp,
                operator=operator,
                department=department or "未知科室",
                patient_id=patient_id,
                extra_data=extra_data,
            )

        except Exception:
            return None

    def _parse_csv_line(self, line: str) -> Optional[ParsedLogEntry]:
        """
        解析CSV格式日志行

        Args:
            line: 日志行

        Returns:
            ParsedLogEntry 或 None
        """
        try:
            # 尝试解析CSV
            if '"' in line:
                reader = csv.reader([line], delimiter=self.csv_delimiter, quotechar='"')
            else:
                reader = csv.reader([line], delimiter=self.csv_delimiter)

            fields = next(reader)

            # 获取字段值
            record_id = self._get_field(fields, "record_id")
            event_type_raw = self._get_field(fields, "event_type")
            timestamp_str = self._get_field(fields, "timestamp")
            operator = self._get_field(fields, "operator")
            department = self._get_field(fields, "department")
            patient_id = self._get_field(fields, "patient_id")

            # 规范化事件类型
            event_type = self._normalize_event_type(event_type_raw)
            if event_type is None:
                return None

            # 解析时间戳
            timestamp = self.parse_timestamp(timestamp_str)
            if timestamp is None:
                return None

            # 转换科室代码为名称
            if department in self.department_code_map:
                department = self.department_code_map[department]

            # 构建额外数据
            extra_data = {}
            if len(fields) > 6:
                extra_data["raw_fields"] = fields[6:]

            return ParsedLogEntry(
                record_id=record_id,
                event_type=event_type,
                timestamp=timestamp,
                operator=operator,
                department=department or "未知科室",
                patient_id=patient_id,
                extra_data=extra_data,
            )

        except Exception:
            return None

    def _get_field(self, fields: List[str], mapping_key: str) -> str:
        """
        根据字段映射获取字段值

        Args:
            fields: 字段列表
            mapping_key: 映射键

        Returns:
            字段值
        """
        index = (
            list(self.field_mapping.values()).index(mapping_key)
            if mapping_key in self.field_mapping.values()
            else -1
        )
        if index >= 0 and index < len(fields):
            return fields[index].strip()
        return ""

    def parse_file(self, file_path: str) -> List[ParsedLogEntry]:
        """
        解析EMR日志文件

        Args:
            file_path: 文件路径

        Returns:
            解析后的日志条目列表
        """
        entries = []

        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"文件不存在: {file_path}")

        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                entry = self.parse_line(line)
                if entry is not None:
                    entries.append(entry)

        # 过滤无效条目
        return self.filter_invalid_entries(entries)

    def parse_multiple_files(self, file_paths: List[str]) -> List[ParsedLogEntry]:
        """
        解析多个EMR日志文件

        Args:
            file_paths: 文件路径列表

        Returns:
            合并后的日志条目列表
        """
        all_entries = []
        for file_path in file_paths:
            try:
                entries = self.parse_file(file_path)
                all_entries.extend(entries)
            except Exception as e:
                print(f"解析文件 {file_path} 时出错: {e}")
        return all_entries

    def set_department_code_map(self, code_map: Dict[str, str]) -> None:
        """
        设置科室代码映射

        Args:
            code_map: 科室代码->名称映射
        """
        self.department_code_map = code_map

    def set_record_type_map(self, type_map: Dict[str, str]) -> None:
        """
        设置病历类型映射

        Args:
            type_map: 病历类型映射
        """
        self.record_type_map = type_map
