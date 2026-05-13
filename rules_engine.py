"""
窗口期检测规则引擎
定义「医生已签但质控未签」的告警阈值
支持按科室、按医生、按病历类型配置不同阈值
输出漏签风险记录
"""

from dataclasses import dataclass
from typing import Optional, List
import yaml
from pathlib import Path

from models import SignatureStatus, MedicalRecord, RiskLevel, ConfigRule, WindowAnalysis


@dataclass
class RulesEngineConfig:
    """规则引擎配置"""

    # 默认告警阈值（小时）
    default_threshold: float = 4.0
    # 危急阈值（小时）
    critical_threshold: float = 24.0
    # 是否启用规则引擎
    enabled: bool = True
    # 配置文件路径
    config_path: Optional[str] = None


class RulesEngine:
    """
    窗口期检测规则引擎

    功能：
    - 定义「医生已签但质控未签」的告警阈值
    - 支持按科室、按医生、按病历类型配置不同阈值
    - 输出漏签风险记录
    """

    def __init__(self, config: Optional[RulesEngineConfig] = None):
        """
        初始化规则引擎

        Args:
            config: 规则引擎配置
        """
        self.config = config or RulesEngineConfig()
        self.rules: List[ConfigRule] = []
        self._default_rule: Optional[ConfigRule] = None

        # 加载默认规则
        self._init_default_rule()

        # 加载配置文件
        if self.config.config_path:
            self.load_config(self.config.config_path)
        elif self.config.config_path is None:
            # 使用内置默认配置
            self._init_builtin_rules()

    def _init_default_rule(self) -> None:
        """初始化默认规则"""
        self._default_rule = ConfigRule(
            rule_id="default",
            department=None,
            doctor=None,
            record_type=None,
            threshold_hours=self.config.default_threshold,
            risk_level=RiskLevel.MEDIUM,
            enabled=True,
        )

    def _init_builtin_rules(self) -> None:
        """初始化内置规则"""
        self.rules = [
            ConfigRule(
                rule_id="default",
                department=None,
                doctor=None,
                record_type=None,
                threshold_hours=4.0,
                risk_level=RiskLevel.MEDIUM,
                enabled=True,
            ),
            ConfigRule(
                rule_id="icu_special",
                department="ICU",
                doctor=None,
                record_type=None,
                threshold_hours=2.0,  # ICU更紧急，2小时
                risk_level=RiskLevel.HIGH,
                enabled=True,
            ),
            ConfigRule(
                rule_id="emergency_special",
                department=None,
                doctor=None,
                record_type="急诊记录",
                threshold_hours=1.0,  # 急诊1小时
                risk_level=RiskLevel.CRITICAL,
                enabled=True,
            ),
            ConfigRule(
                rule_id="surgery_record",
                department=None,
                doctor=None,
                record_type="手术记录",
                threshold_hours=6.0,  # 手术记录6小时
                risk_level=RiskLevel.MEDIUM,
                enabled=True,
            ),
        ]

    def load_config(self, config_path: str) -> bool:
        """
        从YAML文件加载规则配置

        Args:
            config_path: 配置文件路径

        Returns:
            是否加载成功
        """
        try:
            path = Path(config_path)
            if not path.exists():
                return False

            with open(path, "r", encoding="utf-8") as f:
                config_data = yaml.safe_load(f)

            if not config_data:
                return False

            # 解析规则
            self.rules = []
            for rule_data in config_data.get("rules", []):
                rule = ConfigRule(
                    rule_id=rule_data.get("rule_id", f"rule_{len(self.rules)}"),
                    department=rule_data.get("department"),
                    doctor=rule_data.get("doctor"),
                    record_type=rule_data.get("record_type"),
                    threshold_hours=rule_data.get("threshold_hours", 4.0),
                    risk_level=self._parse_risk_level(
                        rule_data.get("risk_level", "MEDIUM")
                    ),
                    enabled=rule_data.get("enabled", True),
                )
                self.rules.append(rule)

            # 添加默认规则
            if not any(r.rule_id == "default" for r in self.rules):
                self.rules.insert(0, self._default_rule)

            return True

        except Exception:
            return False

    def _parse_risk_level(self, level_str: str) -> RiskLevel:
        """解析风险等级字符串"""
        mapping = {
            "LOW": RiskLevel.LOW,
            "MEDIUM": RiskLevel.MEDIUM,
            "HIGH": RiskLevel.HIGH,
            "CRITICAL": RiskLevel.CRITICAL,
        }
        return mapping.get(level_str.upper(), RiskLevel.MEDIUM)

    def save_config(self, config_path: str) -> bool:
        """
        保存规则配置到YAML文件

        Args:
            config_path: 配置文件路径

        Returns:
            是否保存成功
        """
        try:
            config_data = {"rules": []}

            for rule in self.rules:
                config_data["rules"].append(
                    {
                        "rule_id": rule.rule_id,
                        "department": rule.department,
                        "doctor": rule.doctor,
                        "record_type": rule.record_type,
                        "threshold_hours": rule.threshold_hours,
                        "risk_level": rule.risk_level.name,
                        "enabled": rule.enabled,
                    }
                )

            with open(config_path, "w", encoding="utf-8") as f:
                yaml.dump(config_data, f, allow_unicode=True)

            return True

        except Exception:
            return False

    def get_applicable_rule(self, record: MedicalRecord) -> ConfigRule:
        """
        获取适用于病历记录的规则

        匹配优先级：
        1. 科室+医生+病历类型（最具体）
        2. 科室+医生
        3. 科室+病历类型
        4. 医生+病历类型
        5. 科室
        6. 医生
        7. 病历类型
        8. 默认规则

        Args:
            record: 病历记录

        Returns:
            适用的规则
        """
        best_match: Optional[ConfigRule] = None
        best_specificity = -1

        for rule in self.rules:
            if not rule.enabled:
                continue

            # 计算特异性分数
            specificity = 0
            if rule.department and rule.department == record.department:
                specificity += 4
            elif rule.department and rule.department != record.department:
                continue

            if rule.doctor and rule.doctor == record.attending_doctor:
                specificity += 3
            elif rule.doctor and rule.doctor != record.attending_doctor:
                continue

            if rule.record_type and rule.record_type == record.record_type:
                specificity += 2
            elif rule.record_type and rule.record_type != record.record_type:
                continue

            if (
                rule.department is None
                and rule.doctor is None
                and rule.record_type is None
            ):
                # 默认规则，特异性最低
                specificity = 0

            if specificity > best_specificity:
                best_specificity = specificity
                best_match = rule

        return best_match or self._default_rule

    def check_threshold(self, record: MedicalRecord) -> bool:
        """
        检查病历是否超过阈值

        Args:
            record: 病历记录

        Returns:
            是否超过阈值
        """
        if not self.config.enabled:
            return False

        # 只检查医生已签但质控未签的情况
        if record.current_status != SignatureStatus.DOCTOR_SIGNED:
            return False

        rule = self.get_applicable_rule(record)
        window_duration = record.get_window_duration()

        if window_duration is None:
            return False

        return window_duration > rule.threshold_hours

    def calculate_risk_level(self, record: MedicalRecord) -> RiskLevel:
        """
        计算病历的风险等级

        Args:
            record: 病历记录

        Returns:
            风险等级
        """
        if record.current_status != SignatureStatus.DOCTOR_SIGNED:
            return RiskLevel.LOW

        rule = self.get_applicable_rule(record)
        window_duration = record.get_window_duration() or 0.0

        # 计算超过阈值的倍数
        ratio = (
            window_duration / rule.threshold_hours
            if rule.threshold_hours > 0
            else float("inf")
        )

        # 根据倍数和规则配置的风险等级综合判断
        if ratio > 6 or window_duration > self.config.critical_threshold:
            return RiskLevel.CRITICAL
        elif ratio > 3:
            return RiskLevel.HIGH
        elif ratio > 1:
            return RiskLevel.MEDIUM
        else:
            return RiskLevel.LOW

    def analyze_record(self, record: MedicalRecord) -> WindowAnalysis:
        """
        分析病历记录，生成窗口分析结果

        Args:
            record: 病历记录

        Returns:
            窗口分析结果
        """
        rule = self.get_applicable_rule(record)
        window_duration = record.get_window_duration() or 0.0
        risk_level = self.calculate_risk_level(record)

        # 生成风险因素
        risk_factors = []
        if record.current_status == SignatureStatus.DOCTOR_SIGNED:
            risk_factors.append("医生已签，质控未签")

            if window_duration > rule.threshold_hours:
                overdue_hours = window_duration - rule.threshold_hours
                risk_factors.append(f"超过阈值{int(overdue_hours)}小时")

        if not record.qc_inspector:
            risk_factors.append("未指定质控师")

        if window_duration > 72:
            risk_factors.append("超过72小时未质控签章")
        elif window_duration > 48:
            risk_factors.append("超过48小时未质控签章")
        elif window_duration > 24:
            risk_factors.append("超过24小时未质控签章")

        # 生成整改建议
        suggestions = []
        if risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL):
            suggestions.append("请立即联系质控师进行签章")

        if window_duration > 48:
            suggestions.append("建议病案室优先处理")

        if not record.qc_inspector:
            suggestions.append("请联系科室主任指定质控师")

        if risk_factors:
            suggestions.append(f"风险因素: {'; '.join(risk_factors)}")

        return WindowAnalysis(
            record=record,
            window_duration=window_duration,
            risk_level=risk_level,
            risk_factors=risk_factors,
            suggestions=suggestions,
            notes=f"适用规则: {rule.rule_id}",
        )

    def get_pending_records(self, records: List[MedicalRecord]) -> List[MedicalRecord]:
        """
        获取超过阈值的待处理病历

        Args:
            records: 病历列表

        Returns:
            超过阈值的病历列表
        """
        return [r for r in records if self.check_threshold(r)]

    def add_rule(self, rule: ConfigRule) -> None:
        """
        添加规则

        Args:
            rule: 规则配置
        """
        # 移除同ID规则
        self.rules = [r for r in self.rules if r.rule_id != rule.rule_id]
        self.rules.append(rule)

    def remove_rule(self, rule_id: str) -> bool:
        """
        移除规则

        Args:
            rule_id: 规则ID

        Returns:
            是否移除成功
        """
        original_count = len(self.rules)
        self.rules = [r for r in self.rules if r.rule_id != rule_id]
        return len(self.rules) < original_count

    def get_rules_by_department(self, department: str) -> List[ConfigRule]:
        """获取指定科室的所有规则"""
        return [r for r in self.rules if r.department == department]

    def get_all_rules(self) -> List[ConfigRule]:
        """获取所有规则"""
        return self.rules.copy()


def create_default_rules_engine() -> RulesEngine:
    """
    创建默认规则引擎

    Returns:
        默认规则引擎实例
    """
    config = RulesEngineConfig(
        default_threshold=4.0, critical_threshold=24.0, enabled=True
    )
    return RulesEngine(config)


def load_rules_engine_from_config(config_path: str) -> Optional[RulesEngine]:
    """
    从配置文件加载规则引擎

    Args:
        config_path: 配置文件路径

    Returns:
        规则引擎实例，加载失败返回None
    """
    config = RulesEngineConfig(config_path=config_path)
    engine = RulesEngine(config)
    if not engine.rules:
        return None
    return engine
