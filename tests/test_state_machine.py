"""
状态机引擎单元测试
"""

import pytest
from datetime import datetime, timedelta
from state_machine import (
    SignatureStateMachine,
    StateMachineConfig,
    StateTransition,
    create_default_state_machine,
)
from models import MedicalRecord, SignatureStatus, RiskLevel


class TestSignatureStateMachine:
    """状态机引擎测试类"""

    def setup_method(self):
        """每个测试方法前的设置"""
        self.machine = create_default_state_machine()

    def _create_test_record(
        self,
        doctor_signed: bool = False,
        qc_signed: bool = False,
        archived: bool = False,
        hours_ago: int = 0,
    ) -> MedicalRecord:
        """创建测试病历记录"""
        record = MedicalRecord(
            record_id="TEST001",
            patient_id="P001",
            patient_name="测试患者",
            record_type="入院记录",
            department="内科",
            attending_doctor="张三",
            qc_inspector="李四",
        )

        now = datetime.now()

        if doctor_signed:
            record.doctor_sign_time = now - timedelta(hours=hours_ago)
        if qc_signed:
            record.qc_sign_time = now - timedelta(hours=max(0, hours_ago - 1))
        if archived:
            record.archive_time = now - timedelta(hours=max(0, hours_ago - 2))

        record.update_status()
        return record

    # ==================== 状态判断测试 ====================

    def test_get_current_status_pending(self):
        """测试获取待签状态"""
        record = self._create_test_record()
        assert self.machine.get_current_status(record) == SignatureStatus.PENDING

    def test_get_current_status_doctor_signed(self):
        """测试获取医生已签状态"""
        record = self._create_test_record(doctor_signed=True, hours_ago=1)
        assert self.machine.get_current_status(record) == SignatureStatus.DOCTOR_SIGNED

    def test_get_current_status_qc_signed(self):
        """测试获取质控已签状态"""
        record = self._create_test_record(
            doctor_signed=True, qc_signed=True, hours_ago=2
        )
        assert self.machine.get_current_status(record) == SignatureStatus.QC_SIGNED

    def test_get_current_status_archived(self):
        """测试获取归档完成状态"""
        record = self._create_test_record(
            doctor_signed=True, qc_signed=True, archived=True, hours_ago=3
        )
        assert self.machine.get_current_status(record) == SignatureStatus.ARCHIVED

    # ==================== 窗口时长计算测试 ====================

    def test_calculate_window_duration_no_sign(self):
        """测试医生未签时窗口时长为None"""
        record = self._create_test_record()
        assert self.machine.calculate_window_duration(record) is None

    def test_calculate_window_duration_with_sign(self):
        """测试计算窗口时长"""
        record = self._create_test_record(doctor_signed=True, hours_ago=5)
        duration = self.machine.calculate_window_duration(record)
        assert duration is not None
        assert 4.5 <= duration <= 5.5  # 允许一定误差

    def test_calculate_window_duration_with_qc_sign(self):
        """测试质控签章后窗口时长计算（到质控时间为止）"""
        record = self._create_test_record(
            doctor_signed=True, qc_signed=True, hours_ago=3
        )
        duration = self.machine.calculate_window_duration(record)
        assert duration is not None
        assert 0.5 <= duration <= 2.0  # 质控在医生签署1小时后

    # ==================== 窗口超时检测测试 ====================

    def test_is_window_expired_not_expired(self):
        """测试未超时"""
        record = self._create_test_record(doctor_signed=True, hours_ago=2)
        assert not self.machine.is_window_expired(record, threshold_hours=4.0)

    def test_is_window_expired_expired(self):
        """测试已超时"""
        record = self._create_test_record(doctor_signed=True, hours_ago=6)
        assert self.machine.is_window_expired(record, threshold_hours=4.0)

    def test_is_window_expired_no_sign(self):
        """测试医生未签时不判定为超时"""
        record = self._create_test_record()
        assert not self.machine.is_window_expired(record)

    # ==================== 风险等级计算测试 ====================

    def test_get_risk_level_pending(self):
        """测试待签状态风险等级为低"""
        record = self._create_test_record()
        assert self.machine.get_risk_level(record) == RiskLevel.LOW

    def test_get_risk_level_low(self):
        """测试短时间风险等级为低"""
        record = self._create_test_record(doctor_signed=True, hours_ago=2)
        assert self.machine.get_risk_level(record) == RiskLevel.LOW

    def test_get_risk_level_medium(self):
        """测试中等时间风险等级为中"""
        record = self._create_test_record(doctor_signed=True, hours_ago=8)
        assert self.machine.get_risk_level(record) == RiskLevel.MEDIUM

    def test_get_risk_level_high(self):
        """测试较长时间风险等级为高"""
        record = self._create_test_record(doctor_signed=True, hours_ago=20)
        assert self.machine.get_risk_level(record) == RiskLevel.HIGH

    def test_get_risk_level_critical(self):
        """测试超长时间风险等级为危急"""
        record = self._create_test_record(doctor_signed=True, hours_ago=30)
        assert self.machine.get_risk_level(record) == RiskLevel.CRITICAL

    # ==================== 状态异常检测测试 ====================

    def test_detect_anomalies_no_anomaly(self):
        """测试无异常情况"""
        record = self._create_test_record(
            doctor_signed=True, qc_signed=True, hours_ago=1
        )
        anomalies = self.machine.detect_anomalies(record)
        assert len(anomalies) == 0

    def test_detect_anomalies_pending_too_long(self):
        """测试待签时间过长"""
        record = self._create_test_record()
        record.created_at = datetime.now() - timedelta(hours=48)
        anomalies = self.machine.detect_anomalies(record)
        assert len(anomalies) > 0
        assert any("未开始签名流程" in a for a in anomalies)

    def test_detect_anomalies_doctor_signed_no_qc(self):
        """测试医生已签但质控未签"""
        record = self._create_test_record(doctor_signed=True, hours_ago=80)
        anomalies = self.machine.detect_anomalies(record)
        assert len(anomalies) > 0
        assert any("质控师仍未签章" in a for a in anomalies)

    def test_detect_anomalies_no_qc_inspector(self):
        """测试未指定质控师"""
        record = self._create_test_record(doctor_signed=True, hours_ago=5)
        record.qc_inspector = None
        anomalies = self.machine.detect_anomalies(record)
        assert any("未指定质控师" in a for a in anomalies)

    # ==================== 状态转换测试 ====================

    def test_can_transition_pending_to_doctor(self):
        """测试待签可以转换为医生已签"""
        assert self.machine.can_transition(
            SignatureStatus.PENDING, SignatureStatus.DOCTOR_SIGNED
        )

    def test_can_transition_doctor_to_qc(self):
        """测试医生已签可以转换为质控已签"""
        assert self.machine.can_transition(
            SignatureStatus.DOCTOR_SIGNED, SignatureStatus.QC_SIGNED
        )

    def test_can_transition_qc_to_archived(self):
        """测试质控已签可以转换为归档"""
        assert self.machine.can_transition(
            SignatureStatus.QC_SIGNED, SignatureStatus.ARCHIVED
        )

    def test_cannot_transition_pending_to_qc(self):
        """测试待签不能直接转换为质控已签"""
        assert not self.machine.can_transition(
            SignatureStatus.PENDING, SignatureStatus.QC_SIGNED
        )

    def test_cannot_transition_archived_to_any(self):
        """测试归档后不能转换到任何状态"""
        assert not self.machine.can_transition(
            SignatureStatus.ARCHIVED, SignatureStatus.PENDING
        )
        assert not self.machine.can_transition(
            SignatureStatus.ARCHIVED, SignatureStatus.DOCTOR_SIGNED
        )

    def test_transition_to_success(self):
        """测试成功执行状态转换"""
        record = self._create_test_record()
        now = datetime.now()

        success = self.machine.transition_to(
            record, SignatureStatus.DOCTOR_SIGNED, timestamp=now
        )

        assert success is True
        assert record.doctor_sign_time == now
        assert record.current_status == SignatureStatus.DOCTOR_SIGNED

    def test_transition_to_invalid(self):
        """测试无效状态转换"""
        record = self._create_test_record()

        success = self.machine.transition_to(record, SignatureStatus.ARCHIVED)

        assert success is False
        assert record.current_status == SignatureStatus.PENDING

    # ==================== 分析结果创建测试 ====================

    def test_create_analysis(self):
        """测试创建窗口分析结果"""
        record = self._create_test_record(doctor_signed=True, hours_ago=30)
        analysis = self.machine.create_analysis(record)

        assert analysis.record == record
        assert analysis.window_duration > 0
        assert analysis.risk_level in [RiskLevel.HIGH, RiskLevel.CRITICAL]

    # ==================== 按阈值筛选测试 ====================

    def test_get_pending_records_by_threshold(self):
        """测试按阈值筛选待处理病历"""
        records = [
            self._create_test_record(doctor_signed=True, hours_ago=2),  # 未超4小时
            self._create_test_record(doctor_signed=True, hours_ago=6),  # 超4小时
            self._create_test_record(doctor_signed=True, hours_ago=10),  # 超4小时
        ]

        result = self.machine.get_pending_records_by_threshold(records, 4.0)
        assert len(result) == 2

    # ==================== 配置测试 ====================

    def test_custom_config(self):
        """测试自定义配置"""
        config = StateMachineConfig(
            enable_window_check=True,
            default_warning_threshold=2.0,
            critical_threshold=12.0,
        )
        machine = SignatureStateMachine(config)

        record = self._create_test_record(doctor_signed=True, hours_ago=3)
        assert machine.is_window_expired(record)  # 3小时 > 2小时阈值

    def test_window_check_disabled(self):
        """测试禁用窗口检查"""
        config = StateMachineConfig(enable_window_check=False)
        machine = SignatureStateMachine(config)

        record = self._create_test_record(doctor_signed=True, hours_ago=100)
        assert not machine.is_window_expired(record)  # 禁用后不检查


class TestStateTransition:
    """状态转换记录测试"""

    def test_state_transition_creation(self):
        """测试状态转换记录创建"""
        transition = StateTransition(
            from_status=SignatureStatus.PENDING,
            to_status=SignatureStatus.DOCTOR_SIGNED,
            timestamp=datetime.now(),
            record_id="TEST001",
            operator="张三",
        )

        assert transition.from_status == SignatureStatus.PENDING
        assert transition.to_status == SignatureStatus.DOCTOR_SIGNED
        assert transition.record_id == "TEST001"
        assert transition.operator == "张三"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
