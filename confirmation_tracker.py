"""
整改确认追踪模块
记录病历漏签整改确认信息
"""

import json
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict
from enum import Enum


class ConfirmationStatus(Enum):
    """确认状态"""
    PENDING = "pending"  # 待确认
    CONFIRMED = "confirmed"  # 已确认整改
    REJECTED = "rejected"  # 整改不合格


@dataclass
class RectificationConfirmation:
    """
    整改确认记录

    Attributes:
        record_id: 病历记录ID
        confirmed_at: 确认时间
        confirmed_by: 确认人
        status: 确认状态
        notes: 备注说明
        original_risk_level: 整改前风险等级
    """
    record_id: str
    confirmed_at: datetime = field(default_factory=datetime.now)
    confirmed_by: str = "系统用户"
    status: ConfirmationStatus = ConfirmationStatus.CONFIRMED
    notes: str = ""
    original_risk_level: str = ""


class ConfirmationTracker:
    """
    整改确认追踪器

    管理病历整改确认记录，支持：
    - 添加整改确认
    - 查询确认状态
    - 列出所有确认记录
    - 导出确认报告
    """

    def __init__(self, data_dir: str = "data"):
        """
        初始化追踪器

        Args:
            data_dir: 数据存储目录
        """
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.confirmations_file = self.data_dir / "confirmations.json"
        self._confirmations: Dict[str, RectificationConfirmation] = {}
        self._load()

    def _load(self) -> None:
        """从文件加载确认记录"""
        if self.confirmations_file.exists():
            try:
                with open(self.confirmations_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    for item in data:
                        # 转换 confirmed_at 字符串回 datetime
                        if isinstance(item.get("confirmed_at"), str):
                            item["confirmed_at"] = datetime.fromisoformat(item["confirmed_at"])
                        # 转换 status 字符串回枚举
                        if isinstance(item.get("status"), str):
                            item["status"] = ConfirmationStatus[item["status"].upper()]
                        conf = RectificationConfirmation(**item)
                        self._confirmations[conf.record_id] = conf
            except (json.JSONDecodeError, KeyError, TypeError):
                # 数据损坏时使用空字典
                self._confirmations = {}

    def _save(self) -> bool:
        """保存确认记录到文件"""
        try:
            data = []
            for conf in self._confirmations.values():
                item = asdict(conf)
                # 将枚举转换为字符串
                item["status"] = item["status"].name
                # 将 datetime 转换为字符串
                if isinstance(item["confirmed_at"], datetime):
                    item["confirmed_at"] = item["confirmed_at"].isoformat()
                data.append(item)

            with open(self.confirmations_file, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            return True
        except Exception:
            return False

    def add_confirmation(
        self,
        record_id: str,
        confirmed_by: str = "系统用户",
        notes: str = "",
        original_risk_level: str = ""
    ) -> RectificationConfirmation:
        """
        添加整改确认记录

        Args:
            record_id: 病历记录ID
            confirmed_by: 确认人
            notes: 备注说明
            original_risk_level: 整改前风险等级

        Returns:
            确认记录对象
        """
        confirmation = RectificationConfirmation(
            record_id=record_id,
            confirmed_at=datetime.now(),
            confirmed_by=confirmed_by,
            status=ConfirmationStatus.CONFIRMED,
            notes=notes,
            original_risk_level=original_risk_level
        )
        self._confirmations[record_id] = confirmation
        self._save()
        return confirmation

    def get_confirmation(self, record_id: str) -> Optional[RectificationConfirmation]:
        """
        获取指定记录的确认信息

        Args:
            record_id: 病历记录ID

        Returns:
            确认记录对象，如果不存在返回None
        """
        return self._confirmations.get(record_id)

    def is_confirmed(self, record_id: str) -> bool:
        """
        检查记录是否已确认整改

        Args:
            record_id: 病历记录ID

        Returns:
            是否已确认
        """
        conf = self._confirmations.get(record_id)
        return conf is not None and conf.status == ConfirmationStatus.CONFIRMED

    def list_confirmations(
        self,
        status: Optional[ConfirmationStatus] = None,
        since: Optional[datetime] = None
    ) -> List[RectificationConfirmation]:
        """
        列出确认记录

        Args:
            status: 按状态过滤
            since: 只返回指定时间之后的记录

        Returns:
            确认记录列表
        """
        results = list(self._confirmations.values())

        if status is not None:
            results = [r for r in results if r.status == status]

        if since is not None:
            results = [r for r in results if r.confirmed_at >= since]

        return sorted(results, key=lambda r: r.confirmed_at, reverse=True)

    def remove_confirmation(self, record_id: str) -> bool:
        """
        删除确认记录

        Args:
            record_id: 病历记录ID

        Returns:
            是否成功删除
        """
        if record_id in self._confirmations:
            del self._confirmations[record_id]
            return self._save()
        return False

    def get_statistics(self) -> Dict:
        """
        获取确认统计信息

        Returns:
            统计信息字典
        """
        confirmations = list(self._confirmations.values())
        total = len(confirmations)

        by_status = {}
        for conf in confirmations:
            status_name = conf.status.value
            by_status[status_name] = by_status.get(status_name, 0) + 1

        return {
            "total": total,
            "by_status": by_status,
            "last_confirmation": (
                max(c.confirmed_at for c in confirmations).isoformat()
                if confirmations else None
            )
        }

    def export_to_dict(self) -> List[Dict]:
        """
        导出所有确认记录为字典列表

        Returns:
            确认记录字典列表
        """
        results = []
        for conf in self._confirmations.values():
            item = asdict(conf)
            item["status"] = item["status"].value
            item["confirmed_at"] = item["confirmed_at"].isoformat()
            results.append(item)
        return results