"""
配置管理模块
支持通过YAML文件配置告警阈值、科室映射、医生映射等
提供命令行工具修改配置
"""

import shutil
import yaml
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any

from models import RiskLevel, ConfigRule


@dataclass
class ConfigManagerConfig:
    """配置管理器配置"""

    # 配置文件路径
    config_path: str
    # 是否启用自动备份
    auto_backup: bool = True
    # 备份目录
    backup_dir: str = "backups"
    # 最大备份保留数量
    max_backups: int = 10


class ConfigValidationError(Exception):
    """配置验证错误"""

    pass


class ConfigManager:
    """
    配置管理模块

    功能：
    - 加载YAML配置文件
    - 验证配置有效性
    - 保存配置
    - 配置备份与恢复
    - 生成默认配置文件
    """

    def __init__(self, config: Optional[ConfigManagerConfig] = None):
        """
        初始化配置管理器

        Args:
            config: 配置管理器配置
        """
        self.config = config or ConfigManagerConfig(config_path="config.yaml")
        self._config_data: Dict[str, Any] = {}
        self._rules: List[ConfigRule] = []

    def load(self, config_path: Optional[str] = None) -> Dict[str, Any]:
        """
        加载配置文件

        Args:
            config_path: 配置文件路径，如果为None则使用默认路径

        Returns:
            配置数据字典

        Raises:
            FileNotFoundError: 配置文件不存在
            ConfigValidationError: 配置格式错误
        """
        path = config_path or self.config.config_path

        if not Path(path).exists():
            raise FileNotFoundError(f"配置文件不存在: {path}")

        try:
            with open(path, "r", encoding="utf-8") as f:
                self._config_data = yaml.safe_load(f) or {}
        except yaml.YAMLError as e:
            raise ConfigValidationError(f"YAML格式错误: {e}")

        # 验证配置
        self.validate(self._config_data)

        return self._config_data

    def validate(self, config_data: Dict[str, Any]) -> None:
        """
        验证配置有效性

        Args:
            config_data: 配置数据字典

        Raises:
            ConfigValidationError: 配置验证失败
        """
        if "rules" not in config_data:
            raise ConfigValidationError("配置缺少 'rules' 字段")

        if not isinstance(config_data["rules"], list):
            raise ConfigValidationError("'rules' 必须是列表")

        for i, rule in enumerate(config_data["rules"]):
            if not isinstance(rule, dict):
                raise ConfigValidationError(f"规则 #{i+1} 必须是字典")

            # 检查必要字段
            required_fields = ["rule_id", "threshold_hours", "risk_level"]
            for field in required_fields:
                if field not in rule:
                    raise ConfigValidationError(f"规则 #{i+1} 缺少必要字段 '{field}'")

            # 验证 risk_level
            valid_levels = [level.value for level in RiskLevel]
            if rule["risk_level"] not in valid_levels:
                raise ConfigValidationError(
                    f"规则 #{i+1} 的 risk_level '{rule['risk_level']}' 无效，"
                    f"必须是: {valid_levels}"
                )

            # 验证 threshold_hours
            if not isinstance(rule["threshold_hours"], (int, float)):
                raise ConfigValidationError(
                    f"规则 #{i+1} 的 threshold_hours 必须是数字"
                )
            if rule["threshold_hours"] < 0:
                raise ConfigValidationError(
                    f"规则 #{i+1} 的 threshold_hours 不能为负数"
                )

    def save(
        self,
        config_data: Optional[Dict[str, Any]] = None,
        config_path: Optional[str] = None,
    ) -> None:
        """
        保存配置到文件

        Args:
            config_data: 配置数据字典，如果为None则使用当前加载的配置
            config_path: 保存路径，如果为None则使用默认路径

        Raises:
            ConfigValidationError: 配置验证失败
        """
        path = config_path or self.config.config_path
        data = config_data or self._config_data

        # 验证配置
        self.validate(data)

        # 自动备份
        if self.config.auto_backup and Path(path).exists():
            self.backup(path)

        # 保存配置
        with open(path, "w", encoding="utf-8") as f:
            yaml.dump(data, f, allow_unicode=True, default_flow_style=False)

    def backup(self, config_path: Optional[str] = None) -> str:
        """
        备份配置文件

        Args:
            config_path: 要备份的配置文件路径

        Returns:
            备份文件路径
        """
        path = config_path or self.config.config_path

        if not Path(path).exists():
            raise FileNotFoundError(f"配置文件不存在: {path}")

        # 创建备份目录
        backup_dir = Path(self.config.backup_dir)
        backup_dir.mkdir(parents=True, exist_ok=True)

        # 生成备份文件名
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = backup_dir / f"config_backup_{timestamp}.yaml"

        # 复制文件
        shutil.copy2(path, backup_path)

        # 清理旧备份
        self._cleanup_old_backups(backup_dir)

        return str(backup_path)

    def _cleanup_old_backups(self, backup_dir: Path) -> None:
        """清理旧备份文件"""
        backups = sorted(
            backup_dir.glob("config_backup_*.yaml"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )

        # 删除超过最大数量的备份
        for backup in backups[self.config.max_backups :]:
            backup.unlink()

    def restore(self, backup_path: str, target_path: Optional[str] = None) -> None:
        """
        从备份恢复配置

        Args:
            backup_path: 备份文件路径
            target_path: 目标路径，如果为None则使用默认配置路径

        Raises:
            FileNotFoundError: 备份文件不存在
        """
        if not Path(backup_path).exists():
            raise FileNotFoundError(f"备份文件不存在: {backup_path}")

        path = target_path or self.config.config_path

        # 验证备份文件
        with open(backup_path, "r", encoding="utf-8") as f:
            backup_data = yaml.safe_load(f) or {}
        self.validate(backup_data)

        # 复制文件
        shutil.copy2(backup_path, path)

        # 重新加载
        self.load(path)

    def get_rules(self) -> List[ConfigRule]:
        """获取规则列表"""
        return self._rules

    def set_rules(self, rules: List[ConfigRule]) -> None:
        """设置规则列表"""
        self._rules = rules
        self._config_data["rules"] = [
            {
                "rule_id": r.rule_id,
                "department": r.department,
                "doctor": r.doctor,
                "record_type": r.record_type,
                "threshold_hours": r.threshold_hours,
                "risk_level": r.risk_level.value,
                "enabled": r.enabled,
            }
            for r in rules
        ]

    def create_default_config(self, output_path: Optional[str] = None) -> str:
        """
        创建默认配置文件

        Args:
            output_path: 输出路径，如果为None则保存到配置路径

        Returns:
            创建的文件路径
        """
        default_config = {
            "rules": [
                {
                    "rule_id": "default",
                    "department": None,
                    "doctor": None,
                    "record_type": None,
                    "threshold_hours": 4.0,
                    "risk_level": "MEDIUM",
                    "enabled": True,
                },
                {
                    "rule_id": "dept_emergency",
                    "department": "急诊科",
                    "doctor": None,
                    "record_type": None,
                    "threshold_hours": 2.0,
                    "risk_level": "CRITICAL",
                    "enabled": True,
                },
                {
                    "rule_id": "dept_icu",
                    "department": "重症医学科",
                    "doctor": None,
                    "record_type": None,
                    "threshold_hours": 1.0,
                    "risk_level": "CRITICAL",
                    "enabled": True,
                },
                {
                    "rule_id": "type_death",
                    "department": None,
                    "doctor": None,
                    "record_type": "死亡病例",
                    "threshold_hours": 0.5,
                    "risk_level": "CRITICAL",
                    "enabled": True,
                },
                {
                    "rule_id": "type_discharge",
                    "department": None,
                    "doctor": None,
                    "record_type": "出院记录",
                    "threshold_hours": 2.0,
                    "risk_level": "HIGH",
                    "enabled": True,
                },
            ]
        }

        path = output_path or self.config.config_path
        self._config_data = default_config

        with open(path, "w", encoding="utf-8") as f:
            yaml.dump(default_config, f, allow_unicode=True, default_flow_style=False)

        return path

    def export_config(self, output_path: str) -> None:
        """
        导出当前配置到指定路径

        Args:
            output_path: 导出路径
        """
        with open(output_path, "w", encoding="utf-8") as f:
            yaml.dump(
                self._config_data, f, allow_unicode=True, default_flow_style=False
            )

    def import_config(self, input_path: str) -> None:
        """
        从指定路径导入配置

        Args:
            input_path: 导入路径

        Raises:
            FileNotFoundError: 文件不存在
            ConfigValidationError: 配置格式错误
        """
        if not Path(input_path).exists():
            raise FileNotFoundError(f"文件不存在: {input_path}")

        with open(input_path, "r", encoding="utf-8") as f:
            imported_data = yaml.safe_load(f) or {}

        self.validate(imported_data)
        self._config_data = imported_data

    def get_config_summary(self) -> Dict[str, Any]:
        """
        获取配置摘要

        Returns:
            配置摘要信息
        """
        rules = self._config_data.get("rules", [])

        return {
            "total_rules": len(rules),
            "enabled_rules": len([r for r in rules if r.get("enabled", True)]),
            "by_department": len([r for r in rules if r.get("department")]),
            "by_doctor": len([r for r in rules if r.get("doctor")]),
            "by_record_type": len([r for r in rules if r.get("record_type")]),
            "departments": list(
                set(
                    r.get("department")
                    for r in rules
                    if r.get("department") and r.get("enabled", True)
                )
                or []
            ),
            "record_types": list(
                set(
                    r.get("record_type")
                    for r in rules
                    if r.get("record_type") and r.get("enabled", True)
                )
                or []
            ),
        }
