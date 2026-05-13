"""
病历签名状态机引擎
实现病历签名状态流转：待签 → 医生已签 → 质控已签 → 归档完成
负责状态判断、窗口持续时长计算、告警触发
"""

from datetime import datetime
from typing import Optional, List, Dict, Callable
from dataclasses import dataclass, field

from models import SignatureStatus, MedicalRecord, RiskLevel, WindowAnalysis


@dataclass
class StateTransition:
    """状态转换记录"""

    from_status: SignatureStatus
    to_status: SignatureStatus
    timestamp: datetime
    record_id: str
    operator: Optional[str] = None
    notes: str = ""


@dataclass
class StateMachineConfig:
    """状态机配置"""

    # 是否启用时间窗口检查
    enable_window_check: bool = True
    # 默认告警阈值（小时）
    default_warning_threshold: float = 4.0
    # 危急阈值（小时）
    critical_threshold: float = 24.0
    # 状态转换回调函数列表
    transition_callbacks: List[Callable] = field(default_factory=list)


class SignatureStateMachine:
    """
    病历签名状态机引擎

    状态流转：
    PENDING（待签）→ DOCTOR_SIGNED（医生已签）→ QC_SIGNED（质控已签）→ ARCHIVED（归档完成）

    状态判断逻辑：
    - 根据签名时间判断当前状态
    - 计算窗口持续时长
    - 检测状态异常（医生未签、质控未签等）
    """

    # 合法的状态转换映射
    VALID_TRANSITIONS: Dict[SignatureStatus, List[SignatureStatus]] = {
        SignatureStatus.PENDING: [SignatureStatus.DOCTOR_SIGNED],
        SignatureStatus.DOCTOR_SIGNED: [
            SignatureStatus.QC_SIGNED,
            SignatureStatus.PENDING,
        ],
        SignatureStatus.QC_SIGNED: [
            SignatureStatus.ARCHIVED,
            SignatureStatus.DOCTOR_SIGNED,
        ],
        SignatureStatus.ARCHIVED: [],
    }

    def __init__(self, config: Optional[StateMachineConfig] = None):
        """
        初始化状态机

        Args:
            config: 状态机配置，默认使用内置配置
        """
        self.config = config or StateMachineConfig()
        self.transition_history: List[StateTransition] = []

    def get_current_status(self, record: MedicalRecord) -> SignatureStatus:
        """
        获取病历当前状态

        Args:
            record: 病历记录

        Returns:
            当前签名状态
        """
        return record.current_status

    def calculate_window_duration(self, record: MedicalRecord) -> Optional[float]:
        """
        计算窗口持续时长（小时）

        Args:
            record: 病历记录

        Returns:
            窗口持续时长（小时），如果医生未签返回None
        """
        return record.get_window_duration()

    def is_window_expired(
        self, record: MedicalRecord, threshold_hours: Optional[float] = None
    ) -> bool:
        """
        检查窗口是否已超时

        Args:
            record: 病历记录
            threshold_hours: 超时阈值小时数，默认使用配置中的值

        Returns:
            是否超时
        """
        if not self.config.enable_window_check:
            return False

        duration = self.calculate_window_duration(record)
        if duration is None:
            return False

        threshold = threshold_hours or self.config.default_warning_threshold
        return duration > threshold

    def get_risk_level(self, record: MedicalRecord) -> RiskLevel:
        """
        根据窗口时长计算风险等级

        Args:
            record: 病历记录

        Returns:
            风险等级
        """
        duration = self.calculate_window_duration(record)

        # 未开始签名流程
        if duration is None:
            if record.current_status == SignatureStatus.PENDING:
                return RiskLevel.LOW
            return RiskLevel.MEDIUM

        # 根据窗口时长判断风险等级
        if duration > self.config.critical_threshold:
            return RiskLevel.CRITICAL
        elif duration > self.config.default_warning_threshold * 4:
            return RiskLevel.HIGH
        elif duration > self.config.default_warning_threshold:
            return RiskLevel.MEDIUM
        else:
            return RiskLevel.LOW

    def detect_anomalies(self, record: MedicalRecord) -> List[str]:
        """
        检测状态异常

        Args:
            record: 病历记录

        Returns:
            异常描述列表
        """
        anomalies = []
        current_status = record.current_status

        # 医生未签
        if current_status == SignatureStatus.PENDING:
            # 检查是否超过一定时间还未开始签名流程
            time_since_creation = (
                datetime.now() - record.created_at
            ).total_seconds() / 3600
            if time_since_creation > 24:
                anomalies.append(f"超过{int(time_since_creation)}小时还未开始签名流程")

        # 医生已签但质控未签
        if current_status == SignatureStatus.DOCTOR_SIGNED:
            duration = self.calculate_window_duration(record)
            if duration and duration > 72:
                anomalies.append(
                    f"医生已签后超过{int(duration)}小时质控师仍未签章（超过72小时）"
                )
            elif duration and duration > 48:
                anomalies.append(
                    f"医生已签后超过{int(duration)}小时质控师仍未签章（超过48小时）"
                )

        # 质控已签但未归档
        if current_status == SignatureStatus.QC_SIGNED:
            duration = self.calculate_window_duration(record)
            if duration and duration > 24:
                anomalies.append(f"质控签章后超过{int(duration)}小时仍未归档")

        # 未指定质控师
        if not record.qc_inspector and current_status in [
            SignatureStatus.DOCTOR_SIGNED,
            SignatureStatus.QC_SIGNED,
        ]:
            anomalies.append("未指定质控师")

        return anomalies

    def can_transition(
        self, from_status: SignatureStatus, to_status: SignatureStatus
    ) -> bool:
        """
        检查状态转换是否合法

        Args:
            from_status: 源状态
            to_status: 目标状态

        Returns:
            是否可以转换
        """
        valid_targets = self.VALID_TRANSITIONS.get(from_status, [])
        return to_status in valid_targets

    def transition_to(
        self,
        record: MedicalRecord,
        to_status: SignatureStatus,
        timestamp: Optional[datetime] = None,
        operator: Optional[str] = None,
    ) -> bool:
        """
        执行状态转换

        Args:
            record: 病历记录
            to_status: 目标状态
            timestamp: 转换时间，默认当前时间
            operator: 操作人

        Returns:
            是否转换成功
        """
        from_status = record.current_status

        if not self.can_transition(from_status, to_status):
            return False

        ts = timestamp or datetime.now()

        # 记录状态转换历史
        transition = StateTransition(
            from_status=from_status,
            to_status=to_status,
            timestamp=ts,
            record_id=record.record_id,
            operator=operator,
        )
        self.transition_history.append(transition)

        # 执行转换
        if to_status == SignatureStatus.DOCTOR_SIGNED:
            record.doctor_sign_time = ts
        elif to_status == SignatureStatus.QC_SIGNED:
            record.qc_sign_time = ts
        elif to_status == SignatureStatus.ARCHIVED:
            record.archive_time = ts

        record.update_status()

        # 触发回调
        self._trigger_callbacks(record, transition)

        return True

    def _trigger_callbacks(
        self, record: MedicalRecord, transition: StateTransition
    ) -> None:
        """触发状态转换回调函数"""
        for callback in self.config.transition_callbacks:
            try:
                callback(record, transition)
            except Exception:
                pass  # 回调异常不影响主流程

    def create_analysis(self, record: MedicalRecord) -> WindowAnalysis:
        """
        为病历创建窗口分析结果

        Args:
            record: 病历记录

        Returns:
            窗口分析结果
        """
        window_duration = self.calculate_window_duration(record) or 0.0
        risk_level = self.get_risk_level(record)
        anomalies = self.detect_anomalies(record)

        # 构建分析结果
        analysis = WindowAnalysis(
            record=record,
            window_duration=window_duration,
            risk_level=risk_level,
            risk_factors=anomalies,
            notes="",
        )

        return analysis

    def get_pending_records_by_threshold(
        self, records: List[MedicalRecord], threshold_hours: float
    ) -> List[MedicalRecord]:
        """
        获取超过阈值的待处理病历

        Args:
            records: 病历列表
            threshold_hours: 阈值小时数

        Returns:
            超过阈值的病历列表
        """
        result = []
        for record in records:
            if record.current_status == SignatureStatus.DOCTOR_SIGNED:
                if self.is_window_expired(record, threshold_hours):
                    result.append(record)
        return result

    def get_transition_history(
        self, record_id: Optional[str] = None
    ) -> List[StateTransition]:
        """
        获取状态转换历史

        Args:
            record_id: 可选，筛选特定病历的记录

        Returns:
            状态转换历史列表
        """
        if record_id:
            return [t for t in self.transition_history if t.record_id == record_id]
        return self.transition_history

    def clear_history(self) -> None:
        """清空转换历史"""
        self.transition_history.clear()


def create_default_state_machine() -> SignatureStateMachine:
    """
    创建默认配置的状态机

    Returns:
        默认状态机实例
    """
    config = StateMachineConfig(
        enable_window_check=True, default_warning_threshold=4.0, critical_threshold=24.0
    )
    return SignatureStateMachine(config)
