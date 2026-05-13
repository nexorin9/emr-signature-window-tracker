"""
备份模块单元测试
"""

import json
import os
import shutil
import tempfile
from datetime import datetime
from pathlib import Path

import pytest

from backup import (
    BackupError,
    BackupInfo,
    BackupManager,
    BackupMetadata,
)


@pytest.fixture
def temp_dir():
    """创建临时目录用于测试"""
    temp = tempfile.mkdtemp()
    yield temp
    shutil.rmtree(temp, ignore_errors=True)


@pytest.fixture
def backup_manager(temp_dir):
    """创建备份管理器实例"""
    backup_dir = os.path.join(temp_dir, "backups")
    config_path = os.path.join(temp_dir, "config.yaml")
    data_dir = os.path.join(temp_dir, "data")
    analysis_dir = os.path.join(temp_dir, "output")

    # 清理可能存在的旧备份目录
    if os.path.exists(backup_dir):
        shutil.rmtree(backup_dir)

    # 创建测试配置文件
    os.makedirs(data_dir, exist_ok=True)
    os.makedirs(analysis_dir, exist_ok=True)
    with open(config_path, "w", encoding="utf-8") as f:
        f.write("rules:\n  - rule_id: test\n    threshold_hours: 4\n    risk_level: MEDIUM\n")

    # 创建测试确认记录
    confirmation_file = os.path.join(data_dir, "confirmations.json")
    with open(confirmation_file, "w", encoding="utf-8") as f:
        json.dump([], f)

    # 创建测试分析结果
    with open(os.path.join(analysis_dir, "report.html"), "w") as f:
        f.write("<html>test</html>")
    with open(os.path.join(analysis_dir, "export.csv"), "w") as f:
        f.write("record_id,status\n")

    return BackupManager(
        backup_dir=backup_dir,
        config_path=config_path,
        data_dir=data_dir,
        analysis_dir=analysis_dir,
    )


class TestBackupMetadata:
    """测试备份元数据"""

    def test_create_metadata(self):
        """测试创建元数据"""
        metadata = BackupMetadata(
            backup_id="test_001",
            backup_time=datetime.now(),
            backup_type="full",
            description="test backup",
            file_count=5,
            total_size=1024,
        )

        assert metadata.backup_id == "test_001"
        assert metadata.backup_type == "full"
        assert metadata.file_count == 5
        assert metadata.total_size == 1024


class TestBackupManager:
    """测试备份管理器"""

    def test_init(self, backup_manager):
        """测试初始化"""
        assert backup_manager.backup_dir.exists()
        assert backup_manager.config_path.exists()
        assert backup_manager.data_dir.exists()
        assert backup_manager.analysis_dir.exists()

    def test_generate_backup_id(self, backup_manager):
        """测试生成备份ID"""
        backup_id = backup_manager._generate_backup_id("full")
        assert backup_id.startswith("full_backup_")
        # type, backup, YYYYMMDD, HHMMSS, sequence
        assert len(backup_id.split("_")) == 5

    def test_get_files_to_backup(self, backup_manager):
        """测试获取需要备份的文件"""
        files = backup_manager._get_files_to_backup(
            include_config=True,
            include_analysis=True,
            include_confirmation=True,
        )

        assert len(files["config"]) == 1
        assert len(files["analysis"]) == 2  # report.html, export.csv
        assert len(files["confirmation"]) == 1

    def test_create_full_backup(self, backup_manager):
        """测试创建全量备份"""
        backup_info = backup_manager.create_backup(
            backup_type="full",
            description="全量备份测试",
        )

        assert backup_info is not None
        assert backup_info.metadata.backup_type == "full"
        assert backup_info.metadata.file_count >= 4
        assert Path(backup_info.path).exists()

    def test_create_config_backup(self, backup_manager):
        """测试创建配置备份"""
        backup_info = backup_manager.create_backup(backup_type="config")

        assert backup_info.metadata.backup_type == "config"
        assert backup_info.metadata.file_count == 1

    def test_create_analysis_backup(self, backup_manager):
        """测试创建分析结果备份"""
        backup_info = backup_manager.create_backup(backup_type="analysis")

        assert backup_info.metadata.backup_type == "analysis"
        assert backup_info.metadata.file_count == 2

    def test_create_confirmation_backup(self, backup_manager):
        """测试创建确认记录备份"""
        backup_info = backup_manager.create_backup(backup_type="confirmation")

        assert backup_info.metadata.backup_type == "confirmation"
        assert backup_info.metadata.file_count == 1

    def test_create_backup_no_files(self, backup_manager):
        """测试无文件时创建备份失败"""
        # 删除所有文件
        os.remove(backup_manager.config_path)
        for f in Path(backup_manager.analysis_dir).iterdir():
            f.unlink()
        os.remove(backup_manager.data_dir / "confirmations.json")

        with pytest.raises(BackupError, match="没有找到需要备份的文件"):
            backup_manager.create_backup()

    def test_list_backups(self, backup_manager):
        """测试列出备份"""
        # 创建多个备份
        for _ in range(3):
            backup_manager.create_backup()

        backups = backup_manager.list_backups()
        assert len(backups) == 3

    def test_list_backups_sorted(self, backup_manager):
        """测试备份按时间排序（最新的在前）"""
        backup_manager.create_backup(description="first")
        backup_manager.create_backup(description="second")

        backups = backup_manager.list_backups()
        assert backups[0].metadata.description == "second"
        assert backups[1].metadata.description == "first"

    def test_delete_backup(self, backup_manager):
        """测试删除备份"""
        backup_info = backup_manager.create_backup()
        backup_path = backup_info.path

        assert Path(backup_path).exists()

        result = backup_manager.delete_backup(backup_path)
        assert result is True
        assert not Path(backup_path).exists()

    def test_delete_backup_not_exists(self, backup_manager):
        """测试删除不存在的备份"""
        result = backup_manager.delete_backup("/nonexistent/path")
        assert result is False

    def test_cleanup_old_backups(self, backup_manager):
        """测试清理旧备份"""
        # 创建10个备份
        for i in range(10):
            backup_manager.create_backup(description=f"backup_{i}")

        # 清理到只剩5个
        deleted = backup_manager.cleanup_old_backups(max_backups=5)
        assert deleted == 5

        backups = backup_manager.list_backups()
        assert len(backups) == 5

    def test_cleanup_old_backups_no_action(self, backup_manager):
        """测试清理时备份数量未超限"""
        for _ in range(3):
            backup_manager.create_backup()

        deleted = backup_manager.cleanup_old_backups(max_backups=5)
        assert deleted == 0

    def test_restore_backup(self, backup_manager):
        """测试恢复备份"""
        # 创建备份并修改原文件
        backup_info = backup_manager.create_backup()
        backup_path = backup_info.path

        # 修改原文件
        with open(backup_manager.config_path, "w") as f:
            f.write("rules: []")

        # 恢复备份
        restored = backup_manager.restore_backup(backup_path)

        assert restored["config"] == 1
        # 验证文件内容恢复
        with open(backup_manager.config_path, "r") as f:
            content = f.read()
            assert "test" in content

    def test_restore_backup_not_exists(self, backup_manager):
        """测试恢复不存在的备份"""
        with pytest.raises(BackupError, match="备份目录不存在"):
            backup_manager.restore_backup("/nonexistent")

    def test_get_backup_stats(self, backup_manager):
        """测试获取备份统计"""
        backup_manager.create_backup(backup_type="full")
        backup_manager.create_backup(backup_type="config")

        stats = backup_manager.get_backup_stats()

        assert stats["total_backups"] == 2
        assert stats["total_size"] > 0
        assert "full" in stats["by_type"]
        assert "config" in stats["by_type"]

    def test_get_backup_stats_empty(self, backup_manager):
        """测试空备份统计"""
        stats = backup_manager.get_backup_stats()

        assert stats["total_backups"] == 0
        assert stats["total_size"] == 0
        assert stats["latest_backup"] is None

    def test_export_backup_bundle(self, backup_manager):
        """测试导出备份压缩包"""
        backup_info = backup_manager.create_backup()
        backup_path = backup_info.path

        zip_path = backup_manager.export_backup_bundle(backup_path)

        assert Path(zip_path).exists()
        assert zip_path.endswith(".zip")

    def test_import_backup_bundle(self, backup_manager):
        """测试导入备份压缩包"""
        # 创建备份并导出
        backup_info = backup_manager.create_backup()
        backup_path = backup_info.path
        zip_path = backup_manager.export_backup_bundle(backup_path)

        # 删除原备份
        shutil.rmtree(backup_path)

        # 导入
        imported_path = backup_manager.import_backup_bundle(zip_path)

        assert Path(imported_path).exists()
        assert (Path(imported_path) / "metadata.json").exists()

    def test_import_backup_bundle_not_exists(self, backup_manager):
        """测试导入不存在的压缩包"""
        with pytest.raises(BackupError, match="备份压缩文件不存在"):
            backup_manager.import_backup_bundle("/nonexistent.zip")

    def test_import_backup_bundle_already_exists(self, backup_manager):
        """测试导入时备份已存在"""
        backup_info = backup_manager.create_backup()
        backup_path = backup_info.path
        zip_path = backup_manager.export_backup_bundle(backup_path)

        # 导入会失败因为同名备份已存在
        with pytest.raises(BackupError, match="备份已存在"):
            backup_manager.import_backup_bundle(zip_path)

    def test_backup_id_uniqueness(self, backup_manager):
        """测试备份ID唯一性"""
        ids = set()
        for _ in range(5):
            backup_id = backup_manager._generate_backup_id("test")
            assert backup_id not in ids
            ids.add(backup_id)


class TestBackupIntegration:
    """备份模块集成测试"""

    def test_full_backup_restore_cycle(self, backup_manager):
        """测试完整备份恢复周期"""
        # 1. 创建全量备份
        full_backup = backup_manager.create_backup(
            backup_type="full",
            description="定期全量备份",
        )

        # 2. 修改所有文件
        with open(backup_manager.config_path, "w") as f:
            f.write("rules:\n  - rule_id: modified\n")
        with open(backup_manager.data_dir / "confirmations.json", "w") as f:
            json.dump([{"record_id": "modified"}], f)

        # 3. 验证修改
        with open(backup_manager.config_path) as f:
            assert "modified" in f.read()

        # 4. 恢复备份
        restored = backup_manager.restore_backup(full_backup.path)

        # 5. 验证恢复
        with open(backup_manager.config_path) as f:
            assert "test" in f.read()

        assert restored["config"] >= 1

    def test_incremental_backup_strategy(self, backup_manager):
        """测试增量备份策略"""
        # 1. 全量备份
        full_backup = backup_manager.create_backup(
            backup_type="full",
            description="初始全量",
        )

        # 2. 仅配置备份
        config_backup = backup_manager.create_backup(
            backup_type="config",
            description="配置更新",
        )

        # 3. 仅分析结果备份
        analysis_backup = backup_manager.create_backup(
            backup_type="analysis",
            description="分析结果",
        )

        # 4. 验证备份类型
        backups = backup_manager.list_backups()
        assert len(backups) == 3

        # 最新的应该是analysis
        assert backups[0].metadata.backup_type == "analysis"
        assert backups[1].metadata.backup_type == "config"
        assert backups[2].metadata.backup_type == "full"
