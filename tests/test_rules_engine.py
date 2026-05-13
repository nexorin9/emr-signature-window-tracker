"""
规则引擎单元测试
测试窗口期检测规则引擎的各种功能
"""

import pytest
from datetime import datetime, timedelta

from models import SignatureStatus, MedicalRecord, RiskLevel, ConfigRule
from rules_engine import RulesEngine, RulesEngineConfig, create_default_rules_engine


class TestRulesEngine:
    """规则引擎测试类"""

    def test_default_engine_created(self):
        """测试默认规则引擎创建"""
        engine = create_default_rules_engine()
        assert engine is not None
        assert len(engine.rules) > 0

    def test_get_applicable_rule_default(self):
        """测试获取默认规则"""
        engine = create_default_rules_engine()
        record = MedicalRecord(
            record_id="TEST001",
            patient_id="P001",
            patient_name="测试患者",
            record_type="入院记录",
            department="内科",
            attending_doctor="张三",
            current_status=SignatureStatus.DOCTOR_SIGNED,
            doctor_sign_time=datetime.now() - timedelta(hours=5),
        )

        rule = engine.get_applicable_rule(record)
        assert rule is not None
        assert rule.rule_id == "default"

    def test_get_applicable_rule_by_department(self):
        """测试按科室获取规则"""
        engine = create_default_rules_engine()
        record = MedicalRecord(
            record_id="TEST001",
            patient_id="P001",
            patient_name="测试患者",
            record_type="入院记录",
            department="ICU",
            attending_doctor="李四",
            current_status=SignatureStatus.DOCTOR_SIGNED,
            doctor_sign_time=datetime.now() - timedelta(hours=3),
        )

        rule = engine.get_applicable_rule(record)
        assert rule is not None
        assert rule.department == "ICU"

    def test_get_applicable_rule_by_record_type(self):
        """测试按病历类型获取规则"""
        engine = create_default_rules_engine()
        record = MedicalRecord(
            record_id="TEST001",
            patient_id="P001",
            patient_name="测试患者",
            record_type="急诊记录",
            department="急诊科",
            attending_doctor="王五",
            current_status=SignatureStatus.DOCTOR_SIGNED,
            doctor_sign_time=datetime.now() - timedelta(hours=2),
        )

        rule = engine.get_applicable_rule(record)
        assert rule is not None
        assert rule.record_type == "急诊记录"

    def test_check_threshold_not_expired(self):
        """测试阈值检查 - 未超时"""
        engine = create_default_rules_engine()
        record = MedicalRecord(
            record_id="TEST001",
            patient_id="P001",
            patient_name="测试患者",
            record_type="入院记录",
            department="内科",
            attending_doctor="张三",
            current_status=SignatureStatus.DOCTOR_SIGNED,
            doctor_sign_time=datetime.now()
            - timedelta(hours=2),  # 2小时，未超4小时阈值
        )

        assert engine.check_threshold(record) is False

    def test_check_threshold_expired(self):
        """测试阈值检查 - 已超时"""
        engine = create_default_rules_engine()
        record = MedicalRecord(
            record_id="TEST001",
            patient_id="P001",
            patient_name="测试患者",
            record_type="入院记录",
            department="内科",
            attending_doctor="张三",
            current_status=SignatureStatus.DOCTOR_SIGNED,
            doctor_sign_time=datetime.now()
            - timedelta(hours=6),  # 6小时，已超4小时阈值
        )

        assert engine.check_threshold(record) is True

    def test_check_threshold_pending_status(self):
        """测试阈值检查 - 待签状态不检查"""
        engine = create_default_rules_engine()
        record = MedicalRecord(
            record_id="TEST001",
            patient_id="P001",
            patient_name="测试患者",
            record_type="入院记录",
            department="内科",
            attending_doctor="张三",
            current_status=SignatureStatus.PENDING,
        )

        assert engine.check_threshold(record) is False

    def test_calculate_risk_level_low(self):
        """测试风险等级计算 - 低风险"""
        engine = create_default_rules_engine()
        record = MedicalRecord(
            record_id="TEST001",
            patient_id="P001",
            patient_name="测试患者",
            record_type="入院记录",
            department="内科",
            attending_doctor="张三",
            current_status=SignatureStatus.DOCTOR_SIGNED,
            doctor_sign_time=datetime.now()
            - timedelta(hours=2),  # 2小时，低于4小时阈值
        )

        risk_level = engine.calculate_risk_level(record)
        assert risk_level == RiskLevel.LOW

    def test_calculate_risk_level_medium(self):
        """测试风险等级计算 - 中风险"""
        engine = create_default_rules_engine()
        record = MedicalRecord(
            record_id="TEST001",
            patient_id="P001",
            patient_name="测试患者",
            record_type="入院记录",
            department="内科",
            attending_doctor="张三",
            current_status=SignatureStatus.DOCTOR_SIGNED,
            doctor_sign_time=datetime.now()
            - timedelta(hours=5),  # 5小时，超过4小时但不到3倍
        )

        risk_level = engine.calculate_risk_level(record)
        assert risk_level == RiskLevel.MEDIUM

    def test_calculate_risk_level_high(self):
        """测试风险等级计算 - 高风险"""
        engine = create_default_rules_engine()
        record = MedicalRecord(
            record_id="TEST001",
            patient_id="P001",
            patient_name="测试患者",
            record_type="入院记录",
            department="内科",
            attending_doctor="张三",
            current_status=SignatureStatus.DOCTOR_SIGNED,
            doctor_sign_time=datetime.now()
            - timedelta(hours=15),  # 15小时，超过4小时3倍以上
        )

        risk_level = engine.calculate_risk_level(record)
        assert risk_level == RiskLevel.HIGH

    def test_calculate_risk_level_critical(self):
        """测试风险等级计算 - 危急风险"""
        engine = create_default_rules_engine()
        record = MedicalRecord(
            record_id="TEST001",
            patient_id="P001",
            patient_name="测试患者",
            record_type="入院记录",
            department="内科",
            attending_doctor="张三",
            current_status=SignatureStatus.DOCTOR_SIGNED,
            doctor_sign_time=datetime.now()
            - timedelta(hours=30),  # 30小时，超过24小时危急阈值
        )

        risk_level = engine.calculate_risk_level(record)
        assert risk_level == RiskLevel.CRITICAL

    def test_analyze_record(self):
        """测试病历记录分析"""
        engine = create_default_rules_engine()
        record = MedicalRecord(
            record_id="TEST001",
            patient_id="P001",
            patient_name="测试患者",
            record_type="入院记录",
            department="内科",
            attending_doctor="张三",
            current_status=SignatureStatus.DOCTOR_SIGNED,
            doctor_sign_time=datetime.now() - timedelta(hours=6),
        )

        analysis = engine.analyze_record(record)
        assert analysis is not None
        assert analysis.window_duration > 0
        assert analysis.risk_level in [
            RiskLevel.MEDIUM,
            RiskLevel.HIGH,
            RiskLevel.CRITICAL,
        ]
        assert len(analysis.risk_factors) > 0

    def test_get_pending_records(self):
        """测试获取待处理病历"""
        engine = create_default_rules_engine()

        records = [
            MedicalRecord(
                record_id="TEST001",
                patient_id="P001",
                patient_name="测试患者1",
                record_type="入院记录",
                department="内科",
                attending_doctor="张三",
                current_status=SignatureStatus.DOCTOR_SIGNED,
                doctor_sign_time=datetime.now() - timedelta(hours=6),  # 超时
            ),
            MedicalRecord(
                record_id="TEST002",
                patient_id="P002",
                patient_name="测试患者2",
                record_type="入院记录",
                department="内科",
                attending_doctor="李四",
                current_status=SignatureStatus.DOCTOR_SIGNED,
                doctor_sign_time=datetime.now() - timedelta(hours=2),  # 未超时
            ),
            MedicalRecord(
                record_id="TEST003",
                patient_id="P003",
                patient_name="测试患者3",
                record_type="入院记录",
                department="内科",
                attending_doctor="王五",
                current_status=SignatureStatus.PENDING,  # 待签状态
            ),
        ]

        pending = engine.get_pending_records(records)
        assert len(pending) == 1
        assert pending[0].record_id == "TEST001"

    def test_add_rule(self):
        """测试添加规则"""
        engine = create_default_rules_engine()
        initial_count = len(engine.rules)

        new_rule = ConfigRule(
            rule_id="new_rule",
            department="外科",
            threshold_hours=3.0,
            risk_level=RiskLevel.HIGH,
            enabled=True,
        )
        engine.add_rule(new_rule)

        assert len(engine.rules) == initial_count + 1
        assert any(r.rule_id == "new_rule" for r in engine.rules)

    def test_remove_rule(self):
        """测试移除规则"""
        engine = create_default_rules_engine()

        new_rule = ConfigRule(
            rule_id="to_remove",
            department="外科",
            threshold_hours=3.0,
            risk_level=RiskLevel.HIGH,
            enabled=True,
        )
        engine.add_rule(new_rule)
        assert any(r.rule_id == "to_remove" for r in engine.rules)

        result = engine.remove_rule("to_remove")
        assert result is True
        assert not any(r.rule_id == "to_remove" for r in engine.rules)

    def test_remove_nonexistent_rule(self):
        """测试移除不存在的规则"""
        engine = create_default_rules_engine()
        result = engine.remove_rule("nonexistent_rule_id")
        assert result is False

    def test_icu_special_rule(self):
        """测试ICU特殊规则（2小时阈值）"""
        engine = create_default_rules_engine()
        record = MedicalRecord(
            record_id="TEST001",
            patient_id="P001",
            patient_name="测试患者",
            record_type="入院记录",
            department="ICU",
            attending_doctor="李四",
            current_status=SignatureStatus.DOCTOR_SIGNED,
            doctor_sign_time=datetime.now()
            - timedelta(hours=3),  # 3小时，ICU 2小时阈值已超，1.5倍应返回MEDIUM
        )

        assert engine.check_threshold(record) is True
        risk_level = engine.calculate_risk_level(record)
        # 3小时/2小时阈值=1.5倍，应为MEDIUM（非3倍以上HIGH或6倍以上CRITICAL）
        assert risk_level == RiskLevel.MEDIUM

    def test_emergency_special_rule(self):
        """测试急诊特殊规则（1小时阈值）"""
        engine = create_default_rules_engine()
        record = MedicalRecord(
            record_id="TEST001",
            patient_id="P001",
            patient_name="测试患者",
            record_type="急诊记录",
            department="急诊科",
            attending_doctor="王五",
            current_status=SignatureStatus.DOCTOR_SIGNED,
            doctor_sign_time=datetime.now()
            - timedelta(hours=2),  # 2小时，急诊1小时阈值已超
        )

        assert engine.check_threshold(record) is True

    def test_disabled_engine(self):
        """测试禁用的规则引擎"""
        config = RulesEngineConfig(enabled=False)
        engine = RulesEngine(config)

        record = MedicalRecord(
            record_id="TEST001",
            patient_id="P001",
            patient_name="测试患者",
            record_type="入院记录",
            department="内科",
            attending_doctor="张三",
            current_status=SignatureStatus.DOCTOR_SIGNED,
            doctor_sign_time=datetime.now() - timedelta(hours=10),
        )

        assert engine.check_threshold(record) is False

    def test_get_all_rules(self):
        """测试获取所有规则"""
        engine = create_default_rules_engine()
        rules = engine.get_all_rules()
        assert len(rules) > 0
        assert isinstance(rules, list)

    def test_get_rules_by_department(self):
        """测试按科室获取规则"""
        engine = create_default_rules_engine()
        rules = engine.get_rules_by_department("ICU")
        assert len(rules) > 0
        assert all(r.department == "ICU" for r in rules)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
