"""
日志解析器模块
支持HIS和EMR系统日志解析
"""

from .base_parser import BaseParser, ParsedLogEntry
from .his_log_parser import HisLogParser
from .emr_log_parser import EmrLogParser

__all__ = [
    "BaseParser",
    "ParsedLogEntry",
    "HisLogParser",
    "EmrLogParser",
]
