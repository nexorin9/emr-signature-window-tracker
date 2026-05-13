"""
数据适配器层
提供统一接口，适配不同医院HIS/EMR系统的日志格式差异
"""

from .base_adapter import BaseAdapter, AdapterConfig, AdaptedRecord
from .standard_his_adapter import StandardHisAdapter
from .standard_emr_adapter import StandardEmrAdapter

__all__ = [
    "BaseAdapter",
    "AdapterConfig",
    "AdaptedRecord",
    "StandardHisAdapter",
    "StandardEmrAdapter",
]
