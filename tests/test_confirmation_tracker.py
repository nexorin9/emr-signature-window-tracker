"""
整改确认追踪器单元测试
"""

import pytest
import tempfile
import shutil
from pathlib import Path
from datetime import datetime, timedelta

from confirmation_tracker import (
    ConfirmationTracker,
    RectificationConfirmation,
    ConfirmationStatus
)


class TestRectificationConfirmation:
    """测试 RectificationConfirmation 数据类"""

    def test_default_values(self):
        """测试默认值"""
        conf = RectificationConfirmation(record_id="TEST001")
        assert conf.record_id == "TEST001"
        assert conf.confirmed_by == "系统用户"
        assert conf.status == ConfirmationStatus.CONFIRMED
        assert conf.notes == ""
        assert conf.original_risk_level == ""

    def test_custom_values(self):
        """测试自定义值"""
        now = datetime.now()
        conf = RectificationConfirmation(
            record_id="TEST002",
            confirmed_at=now,
            confirmed_by="张三",
            status=ConfirmationStatus.CONFIRMED,
            notes="已完成整改",
            original_risk_level="HIGH"
        )
        assert conf.record_id == "TEST002"
        assert conf.confirmed_at == now
        assert conf.confirmed_by == "张三"
        assert conf.status == ConfirmationStatus.CONFIRMED
        assert conf.notes == "已完成整改"
        assert conf.original_risk_level == "HIGH"


class TestConfirmationTracker:
    """测试 ConfirmationTracker 类"""

    @pytest.fixture
    def temp_dir(self):
        """创建临时目录用于测试"""
        temp = tempfile.mkdtemp()
        yield temp
        shutil.rmtree(temp, ignore_errors=True)

    @pytest.fixture
    def tracker(self, temp_dir):
        """创建测试用追踪器"""
        return ConfirmationTracker(data_dir=temp_dir)

    def test_add_confirmation(self, tracker):
        """测试添加确认"""
        conf = tracker.add_confirmation(
            record_id="MR001",
            confirmed_by="李四",
            notes="医生已补签",
            original_risk_level="HIGH"
        )

        assert conf.record_id == "MR001"
        assert conf.confirmed_by == "李四"
        assert conf.notes == "医生已补签"
        assert conf.original_risk_level == "HIGH"
        assert tracker.is_confirmed("MR001")

    def test_get_confirmation(self, tracker):
        """测试获取确认"""
        tracker.add_confirmation(record_id="MR002")
        conf = tracker.get_confirmation("MR002")

        assert conf is not None
        assert conf.record_id == "MR002"

    def test_get_confirmation_not_exists(self, tracker):
        """测试获取不存在的确认"""
        conf = tracker.get_confirmation("NOTEXIST")
        assert conf is None

    def test_is_confirmed(self, tracker):
        """测试确认状态检查"""
        assert not tracker.is_confirmed("MR003")
        tracker.add_confirmation(record_id="MR003")
        assert tracker.is_confirmed("MR003")

    def test_list_confirmations(self, tracker):
        """测试列出确认"""
        tracker.add_confirmation(record_id="MR004")
        tracker.add_confirmation(record_id="MR005")
        tracker.add_confirmation(record_id="MR006")

        confs = tracker.list_confirmations()
        assert len(confs) == 3
        record_ids = [c.record_id for c in confs]
        assert "MR004" in record_ids
        assert "MR005" in record_ids
        assert "MR006" in record_ids

    def test_list_confirmations_by_status(self, tracker):
        """测试按状态过滤"""
        tracker.add_confirmation(record_id="MR007")

        confs = tracker.list_confirmations(status=ConfirmationStatus.CONFIRMED)
        assert len(confs) == 1
        assert confs[0].record_id == "MR007"

    def test_list_confirmations_since(self, tracker):
        """测试时间过滤"""
        old_time = datetime.now() - timedelta(days=1)
        conf = tracker.add_confirmation(record_id="MR008")

        # 只获取今天的确认
        confs = tracker.list_confirmations(since=old_time)
        assert len(confs) == 1

    def test_remove_confirmation(self, tracker):
        """测试删除确认"""
        tracker.add_confirmation(record_id="MR009")
        assert tracker.is_confirmed("MR009")

        result = tracker.remove_confirmation("MR009")
        assert result is True
        assert not tracker.is_confirmed("MR009")

    def test_remove_confirmation_not_exists(self, tracker):
        """测试删除不存在的确认"""
        result = tracker.remove_confirmation("NOTEXIST")
        assert result is False

    def test_persistence(self, temp_dir):
        """测试数据持久化"""
        tracker1 = ConfirmationTracker(data_dir=temp_dir)
        tracker1.add_confirmation(
            record_id="MR010",
            confirmed_by="王五",
            notes="测试持久化"
        )

        # 创建新追踪器实例，应该能读取之前的数据
        tracker2 = ConfirmationTracker(data_dir=temp_dir)
        assert tracker2.is_confirmed("MR010")
        conf = tracker2.get_confirmation("MR010")
        assert conf.confirmed_by == "王五"
        assert conf.notes == "测试持久化"

    def test_get_statistics(self, tracker):
        """测试统计信息"""
        tracker.add_confirmation(record_id="MR011")
        tracker.add_confirmation(record_id="MR012")

        stats = tracker.get_statistics()
        assert stats["total"] == 2
        assert stats["by_status"]["confirmed"] == 2
        assert stats["last_confirmation"] is not None

    def test_export_to_dict(self, tracker):
        """测试导出功能"""
        tracker.add_confirmation(
            record_id="MR013",
            confirmed_by="赵六",
            notes="测试导出"
        )

        data = tracker.export_to_dict()
        assert len(data) == 1
        assert data[0]["record_id"] == "MR013"
        assert data[0]["confirmed_by"] == "赵六"
        assert data[0]["status"] == "confirmed"

    def test_add_duplicate_record_id(self, tracker):
        """测试添加重复记录ID"""
        tracker.add_confirmation(record_id="MR014")
        tracker.add_confirmation(record_id="MR014")

        # 应该只有一条记录
        confs = tracker.list_confirmations()
        assert len(confs) == 1

    def test_empty_tracker_statistics(self, tracker):
        """测试空追踪器的统计"""
        stats = tracker.get_statistics()
        assert stats["total"] == 0
        assert stats["by_status"] == {}
        assert stats["last_confirmation"] is None