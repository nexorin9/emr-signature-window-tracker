"""
配置管理模块单元测试
"""

import pytest
import yaml
from pathlib import Path
import tempfile

from config_manager import ConfigManager, ConfigManagerConfig, ConfigValidationError


class TestConfigManager:
    """配置管理器测试"""

    @pytest.fixture
    def temp_dir(self):
        """创建临时目录"""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield Path(tmpdir)

    @pytest.fixture
    def valid_config(self, temp_dir):
        """创建有效配置"""
        config_path = temp_dir / "test_config.yaml"
        config_data = {
            "rules": [
                {
                    "rule_id": "default",
                    "department": None,
                    "doctor": None,
                    "record_type": None,
                    "threshold_hours": 4.0,
                    "risk_level": "中",
                    "enabled": True,
                },
                {
                    "rule_id": "dept_emergency",
                    "department": "急诊科",
                    "doctor": None,
                    "record_type": None,
                    "threshold_hours": 2.0,
                    "risk_level": "危急",
                    "enabled": True,
                },
            ]
        }
        with open(config_path, "w", encoding="utf-8") as f:
            yaml.dump(config_data, f)
        return str(config_path)

    @pytest.fixture
    def invalid_config_no_rules(self, temp_dir):
        """创建无效配置（缺少rules字段）"""
        config_path = temp_dir / "invalid_config.yaml"
        config_data = {"thresholds": [1, 2, 3]}
        with open(config_path, "w", encoding="utf-8") as f:
            yaml.dump(config_data, f)
        return str(config_path)

    @pytest.fixture
    def invalid_config_bad_level(self, temp_dir):
        """创建无效配置（错误的risk_level）"""
        config_path = temp_dir / "invalid_config.yaml"
        config_data = {
            "rules": [
                {
                    "rule_id": "bad_level",
                    "department": None,
                    "doctor": None,
                    "record_type": None,
                    "threshold_hours": 4.0,
                    "risk_level": "INVALID_LEVEL",
                    "enabled": True,
                }
            ]
        }
        with open(config_path, "w", encoding="utf-8") as f:
            yaml.dump(config_data, f)
        return str(config_path)

    @pytest.fixture
    def invalid_config_negative_threshold(self, temp_dir):
        """创建无效配置（负数阈值）"""
        config_path = temp_dir / "invalid_config.yaml"
        config_data = {
            "rules": [
                {
                    "rule_id": "negative",
                    "department": None,
                    "doctor": None,
                    "record_type": None,
                    "threshold_hours": -1.0,
                    "risk_level": "中",
                    "enabled": True,
                }
            ]
        }
        with open(config_path, "w", encoding="utf-8") as f:
            yaml.dump(config_data, f)
        return str(config_path)

    # === load() 测试 ===

    def test_load_valid_config(self, valid_config):
        """测试加载有效配置"""
        manager = ConfigManager(ConfigManagerConfig(config_path=valid_config))
        data = manager.load()
        assert "rules" in data
        assert len(data["rules"]) == 2

    def test_load_file_not_found(self):
        """测试加载不存在的文件"""
        manager = ConfigManager(ConfigManagerConfig(config_path="not_exist.yaml"))
        with pytest.raises(FileNotFoundError):
            manager.load()

    def test_load_invalid_format(self, temp_dir):
        """测试加载无效YAML格式"""
        config_path = temp_dir / "invalid.yaml"
        with open(config_path, "w") as f:
            f.write("invalid: yaml: content: [}")
        manager = ConfigManager(ConfigManagerConfig(config_path=str(config_path)))
        with pytest.raises(ConfigValidationError):
            manager.load()

    def test_load_missing_rules_field(self, invalid_config_no_rules):
        """测试加载缺少rules字段的配置"""
        manager = ConfigManager(
            ConfigManagerConfig(config_path=invalid_config_no_rules)
        )
        with pytest.raises(ConfigValidationError) as exc_info:
            manager.load()
        assert "缺少 'rules' 字段" in str(exc_info.value)

    def test_load_invalid_risk_level(self, invalid_config_bad_level):
        """测试加载无效risk_level的配置"""
        manager = ConfigManager(
            ConfigManagerConfig(config_path=invalid_config_bad_level)
        )
        with pytest.raises(ConfigValidationError) as exc_info:
            manager.load()
        assert "risk_level" in str(exc_info.value)

    def test_load_negative_threshold(self, invalid_config_negative_threshold):
        """测试加载负数阈值"""
        manager = ConfigManager(
            ConfigManagerConfig(config_path=invalid_config_negative_threshold)
        )
        with pytest.raises(ConfigValidationError) as exc_info:
            manager.load()
        assert "threshold_hours" in str(exc_info.value)

    # === validate() 测试 ===

    def test_validate_valid_data(self, valid_config):
        """测试验证有效数据"""
        manager = ConfigManager(ConfigManagerConfig(config_path=valid_config))
        manager.load()
        # 不应抛出异常
        manager.validate(manager._config_data)

    def test_validate_missing_rules(self):
        """测试验证缺少rules字段"""
        manager = ConfigManager()
        with pytest.raises(ConfigValidationError):
            manager.validate({"thresholds": []})

    def test_validate_rules_not_list(self):
        """测试验证rules不是列表"""
        manager = ConfigManager()
        with pytest.raises(ConfigValidationError):
            manager.validate({"rules": "not a list"})

    def test_validate_rule_not_dict(self):
        """测试验证规则不是字典"""
        manager = ConfigManager()
        with pytest.raises(ConfigValidationError):
            manager.validate({"rules": ["not a dict", 123]})

    # === save() 测试 ===

    def test_save_config(self, temp_dir):
        """测试保存配置"""
        config_path = temp_dir / "save_test.yaml"
        manager = ConfigManager(
            ConfigManagerConfig(config_path=str(config_path), auto_backup=False)
        )

        config_data = {
            "rules": [
                {
                    "rule_id": "test_rule",
                    "department": "内科",
                    "doctor": None,
                    "record_type": None,
                    "threshold_hours": 5.0,
                    "risk_level": "高",
                    "enabled": True,
                }
            ]
        }

        manager.save(config_data)

        # 验证文件已创建
        assert config_path.exists()

        # 验证内容
        with open(config_path, "r", encoding="utf-8") as f:
            saved_data = yaml.safe_load(f)
        assert len(saved_data["rules"]) == 1
        assert saved_data["rules"][0]["rule_id"] == "test_rule"

    def test_save_with_backup(self, temp_dir, valid_config):
        """测试带备份的保存"""
        config_path = temp_dir / "backup_test.yaml"

        # 先复制有效配置
        import shutil

        shutil.copy2(valid_config, config_path)

        manager = ConfigManager(
            ConfigManagerConfig(
                config_path=str(config_path),
                auto_backup=True,
                backup_dir=str(temp_dir / "backups"),
            )
        )
        manager.load()

        # 保存修改后的配置（应触发备份）
        new_data = {
            "rules": [
                {
                    "rule_id": "new_rule",
                    "department": "外科",
                    "doctor": None,
                    "record_type": None,
                    "threshold_hours": 3.0,
                    "risk_level": "中",
                    "enabled": True,
                }
            ]
        }
        manager.save(new_data)

        # 验证备份目录存在
        backup_dir = temp_dir / "backups"
        assert backup_dir.exists()
        backups = list(backup_dir.glob("config_backup_*.yaml"))
        assert len(backups) >= 1

    # === backup() 测试 ===

    def test_backup_creates_file(self, valid_config, temp_dir):
        """测试备份创建文件"""
        backup_dir = temp_dir / "backups"
        manager = ConfigManager(
            ConfigManagerConfig(config_path=valid_config, backup_dir=str(backup_dir))
        )

        backup_path = manager.backup()

        assert Path(backup_path).exists()
        assert "config_backup_" in Path(backup_path).name

    def test_backup_nonexistent_file(self):
        """测试备份不存在的文件"""
        manager = ConfigManager(ConfigManagerConfig(config_path="not_exist.yaml"))
        with pytest.raises(FileNotFoundError):
            manager.backup()

    # === restore() 测试 ===

    def test_restore_from_backup(self, valid_config, temp_dir):
        """测试从备份恢复配置"""
        backup_dir = temp_dir / "backups"

        # 创建并加载配置
        manager = ConfigManager(
            ConfigManagerConfig(config_path=valid_config, backup_dir=str(backup_dir))
        )
        manager.load()

        # 创建备份
        backup_path = manager.backup()

        # 修改原配置
        modified_config = {
            "rules": [
                {
                    "rule_id": "modified_rule",
                    "department": "儿科",
                    "doctor": None,
                    "record_type": None,
                    "threshold_hours": 2.0,
                    "risk_level": "高",
                    "enabled": True,
                }
            ]
        }
        manager.save(modified_config)

        # 从备份恢复
        manager.restore(backup_path)

        # 验证已恢复
        data = manager.load()
        assert data["rules"][0]["rule_id"] == "default"

    def test_restore_nonexistent_backup(self, temp_dir):
        """测试从不存在备份恢复"""
        manager = ConfigManager(
            ConfigManagerConfig(config_path=str(temp_dir / "config.yaml"))
        )
        with pytest.raises(FileNotFoundError):
            manager.restore(str(temp_dir / "nonexistent_backup.yaml"))

    # === create_default_config() 测试 ===

    def test_create_default_config(self, temp_dir):
        """测试创建默认配置"""
        output_path = temp_dir / "default_config.yaml"
        manager = ConfigManager(ConfigManagerConfig(config_path=str(output_path)))

        result_path = manager.create_default_config()

        assert Path(result_path).exists()

        # 验证内容
        with open(result_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        assert "rules" in data
        assert len(data["rules"]) == 5  # 应该有5条默认规则

        # 验证默认规则存在
        rule_ids = [r["rule_id"] for r in data["rules"]]
        assert "default" in rule_ids
        assert "dept_emergency" in rule_ids
        assert "dept_icu" in rule_ids

    # === export/import 测试 ===

    def test_export_import_roundtrip(self, valid_config, temp_dir):
        """测试导出导入往返"""
        manager = ConfigManager(ConfigManagerConfig(config_path=valid_config))
        manager.load()

        export_path = temp_dir / "exported.yaml"
        manager.export_config(str(export_path))

        # 创建新管理器并导入
        new_manager = ConfigManager(
            ConfigManagerConfig(config_path=str(temp_dir / "new_config.yaml"))
        )
        new_manager.import_config(str(export_path))

        # 验证数据一致
        assert len(new_manager._config_data["rules"]) == len(
            manager._config_data["rules"]
        )

    # === get_config_summary() 测试 ===

    def test_get_config_summary(self, valid_config):
        """测试获取配置摘要"""
        manager = ConfigManager(ConfigManagerConfig(config_path=valid_config))
        manager.load()

        summary = manager.get_config_summary()

        assert summary["total_rules"] == 2
        assert summary["enabled_rules"] == 2
        assert summary["by_department"] == 1  # 只有一条有科室
        assert "急诊科" in summary["departments"]

    # === 自动备份清理测试 ===

    def test_backup_cleanup(self, temp_dir, valid_config):
        """测试备份清理（超过最大数量）"""
        backup_dir = temp_dir / "backups"
        manager = ConfigManager(
            ConfigManagerConfig(
                config_path=valid_config, backup_dir=str(backup_dir), max_backups=3
            )
        )
        manager.load()

        # 创建多个备份，验证清理后不超过max_backups
        for _ in range(5):
            manager.backup()

        # 验证只保留不超过3个（清理后）
        backups = list(backup_dir.glob("config_backup_*.yaml"))
        assert len(backups) <= 3

    # === 错误处理测试 ===

    def test_save_invalid_config(self, temp_dir):
        """测试保存无效配置"""
        config_path = temp_dir / "invalid_save.yaml"
        manager = ConfigManager(ConfigManagerConfig(config_path=str(config_path)))

        invalid_data = {"rules": "not a list"}

        with pytest.raises(ConfigValidationError):
            manager.save(invalid_data)

    def test_import_nonexistent_file(self, temp_dir):
        """测试导入不存在的文件"""
        manager = ConfigManager(
            ConfigManagerConfig(config_path=str(temp_dir / "config.yaml"))
        )
        with pytest.raises(FileNotFoundError):
            manager.import_config(str(temp_dir / "nonexistent.yaml"))

    def test_import_invalid_file(self, temp_dir):
        """测试导入无效格式文件"""
        config_path = temp_dir / "invalid.yaml"
        with open(config_path, "w", encoding="utf-8") as f:
            f.write("rules:\n  - rule_id: test\n    threshold_hours: not_a_number\n")

        manager = ConfigManager(
            ConfigManagerConfig(config_path=str(temp_dir / "config.yaml"))
        )
        with pytest.raises((yaml.scanner.ScannerError, ConfigValidationError)):
            manager.import_config(str(config_path))


class TestConfigValidationError:
    """配置验证错误测试"""

    def test_error_message(self):
        """测试错误消息"""
        error = ConfigValidationError("测试错误消息")
        assert str(error) == "测试错误消息"
        assert isinstance(error, Exception)
