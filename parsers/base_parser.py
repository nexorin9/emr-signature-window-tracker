"""
日志解析器基础模块
定义公共接口和基类
"""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import List, Optional, Dict, Any
from dataclasses import dataclass


@dataclass
class ParsedLogEntry:
    """解析后的日志条目"""

    record_id: str
    event_type: str  # 'doctor_sign', 'qc_sign', 'archive'
    timestamp: datetime
    operator: str
    department: str
    patient_id: Optional[str] = None
    extra_data: Dict[str, Any] = None

    def __post_init__(self):
        if self.extra_data is None:
            self.extra_data = {}


class BaseParser(ABC):
    """日志解析器基类"""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        初始化解析器

        Args:
            config: 解析配置，包含字段映射等信息
        """
        self.config = config or {}
        self.field_mapping = self.config.get(
            "field_mapping", self._default_field_mapping()
        )
        self.timestamp_formats = self.config.get(
            "timestamp_formats",
            [
                "%Y-%m-%d %H:%M:%S",
                "%Y/%m/%d %H:%M:%S",
                "%Y-%m-%d %H:%M",
                "%Y/%m/%d %H:%M",
                "%Y-%m-%dT%H:%M:%S",
            ],
        )

    def _default_field_mapping(self) -> Dict[str, str]:
        """默认字段映射"""
        return {
            "record_id": "record_id",
            "event_type": "event_type",
            "timestamp": "timestamp",
            "operator": "operator",
            "department": "department",
            "patient_id": "patient_id",
        }

    @abstractmethod
    def parse_line(self, line: str) -> Optional[ParsedLogEntry]:
        """
        解析单行日志

        Args:
            line: 日志行

        Returns:
            ParsedLogEntry 或 None（如果是无效行）
        """
        pass

    @abstractmethod
    def parse_file(self, file_path: str) -> List[ParsedLogEntry]:
        """
        解析日志文件

        Args:
            file_path: 文件路径

        Returns:
            解析后的日志条目列表
        """
        pass

    def parse_timestamp(self, timestamp_str: str) -> Optional[datetime]:
        """
        解析时间戳字符串

        Args:
            timestamp_str: 时间戳字符串

        Returns:
            datetime 对象或 None
        """
        if not timestamp_str:
            return None

        timestamp_str = timestamp_str.strip()

        for fmt in self.timestamp_formats:
            try:
                return datetime.strptime(timestamp_str, fmt)
            except ValueError:
                continue

        # 尝试 ISO 格式
        try:
            return datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))
        except ValueError:
            pass

        return None

    def filter_invalid_entries(
        self, entries: List[ParsedLogEntry]
    ) -> List[ParsedLogEntry]:
        """
        过滤无效条目

        Args:
            entries: 条目列表

        Returns:
            过滤后的有效条目列表
        """
        valid_entries = []
        for entry in entries:
            if entry.timestamp is None:
                continue
            if not entry.record_id:
                continue
            valid_entries.append(entry)
        return valid_entries

    def validate_event_type(self, event_type: str) -> bool:
        """
        验证事件类型是否有效

        Args:
            event_type: 事件类型

        Returns:
            是否有效
        """
        valid_types = {
            "doctor_sign",
            "qc_sign",
            "archive",
            "doctor_signature",
            "qc_signature",
        }
        return event_type.lower() in valid_types or event_type in valid_types
