"""
数据模型定义模块
定义核心数据模型：SignatureEvent、MedicalRecord、WindowAnalysis
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


class SignatureStatus(Enum):
    """病历签名状态枚举"""

    PENDING = "待签"  # 初始状态，还未签名
    DOCTOR_SIGNED = "医生已签"  # 医生已电子签名
    QC_SIGNED = "质控已签"  # 质控师已签章
    ARCHIVED = "归档完成"  # 归档完成


class RiskLevel(Enum):
    """风险等级枚举"""

    LOW = "低"
    MEDIUM = "中"
    HIGH = "高"
    CRITICAL = "危急"  # 超长未签，需要立即处理


@dataclass
class SignatureEvent:
    """
    签名事件数据模型

    Attributes:
        event_id: 事件唯一标识
        record_id: 病历记录ID
        event_type: 事件类型（doctor_sign/qc_sign/archive）
        timestamp: 事件时间戳
        operator: 操作人
        department: 科室
        source_system: 来源系统（HIS/EMR/QC）
    """

    event_id: str
    record_id: str
    event_type: str  # 'doctor_sign', 'qc_sign', 'archive'
    timestamp: datetime
    operator: str
    department: str
    source_system: str = "HIS"  # 默认来源系统
    extra_data: dict = field(default_factory=dict)


@dataclass
class MedicalRecord:
    """
    病历记录数据模型

    Attributes:
        record_id: 病历记录唯一ID
        patient_id: 患者ID
        patient_name: 患者姓名
        record_type: 病历类型（入院记录/病程记录/出院记录等）
        department: 科室
        attending_doctor: 主治医生
        qc_inspector: 质控师
        doctor_sign_time: 医生电子签名时间
        qc_sign_time: 质控师签章时间
        archive_time: 归档时间
        current_status: 当前签名状态
        created_at: 记录创建时间
        updated_at: 记录更新时间
    """

    record_id: str
    patient_id: str
    patient_name: str
    record_type: str
    department: str
    attending_doctor: str
    qc_inspector: Optional[str] = None
    doctor_sign_time: Optional[datetime] = None
    qc_sign_time: Optional[datetime] = None
    archive_time: Optional[datetime] = None
    current_status: SignatureStatus = SignatureStatus.PENDING
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)

    def get_window_duration(self) -> Optional[float]:
        """
        获取当前窗口持续时长（小时）

        Returns:
            窗口持续时长（小时），如果医生未签返回None
        """
        if self.doctor_sign_time is None:
            return None

        end_time = self.qc_sign_time or self.archive_time or datetime.now()
        duration = (end_time - self.doctor_sign_time).total_seconds() / 3600
        return round(duration, 2)

    def is_doctor_signed(self) -> bool:
        """医生是否已签名"""
        return self.doctor_sign_time is not None

    def is_qc_signed(self) -> bool:
        """质控师是否已签章"""
        return self.qc_sign_time is not None

    def is_archived(self) -> bool:
        """是否已归档"""
        return self.archive_time is not None

    def update_status(self) -> None:
        """根据签名时间更新当前状态"""
        self.updated_at = datetime.now()
        if self.archive_time is not None:
            self.current_status = SignatureStatus.ARCHIVED
        elif self.qc_sign_time is not None:
            self.current_status = SignatureStatus.QC_SIGNED
        elif self.doctor_sign_time is not None:
            self.current_status = SignatureStatus.DOCTOR_SIGNED
        else:
            self.current_status = SignatureStatus.PENDING


@dataclass
class WindowAnalysis:
    """
    窗口分析结果数据模型

    Attributes:
        record: 关联的病历记录
        window_duration: 窗口持续时长（小时）
        risk_level: 风险等级
        risk_factors: 风险因素列表
        suggestions: 整改建议列表
        analysis_time: 分析时间
        notes: 备注信息
    """

    record: MedicalRecord
    window_duration: float
    risk_level: RiskLevel
    risk_factors: list = field(default_factory=list)
    suggestions: list = field(default_factory=list)
    analysis_time: datetime = field(default_factory=datetime.now)
    notes: str = ""

    def __post_init__(self):
        """自动生成风险因素和建议"""
        self._generate_risk_factors()
        self._generate_suggestions()

    def _generate_risk_factors(self) -> None:
        """根据窗口时长生成风险因素"""
        if self.window_duration > 72:
            self.risk_factors.append("超过72小时未质控签章")
        elif self.window_duration > 48:
            self.risk_factors.append("超过48小时未质控签章")
        elif self.window_duration > 24:
            self.risk_factors.append("超过24小时未质控签章")

        if self.record.current_status == SignatureStatus.DOCTOR_SIGNED:
            self.risk_factors.append("医生已签，质控未签")

        if not self.record.qc_inspector:
            self.risk_factors.append("未指定质控师")

    def _generate_suggestions(self) -> None:
        """根据风险因素生成整改建议"""
        if self.risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL):
            self.suggestions.append("请立即联系质控师进行签章")
        if self.window_duration > 48:
            self.suggestions.append("建议病案室优先处理")
        if not self.record.qc_inspector:
            self.suggestions.append("请联系科室主任指定质控师")
        if self.risk_factors:
            self.suggestions.append(f"风险因素: {'; '.join(self.risk_factors)}")


@dataclass
class Statistics:
    """
    统计数据模型

    Attributes:
        total_records: 总病历数
        pending_count: 待签名数量
        doctor_signed_count: 医生已签数量
        qc_signed_count: 质控已签数量
        archived_count: 已归档数量
        avg_window_duration: 平均窗口时长（小时）
        max_window_duration: 最大窗口时长（小时）
        min_window_duration: 最小窗口时长（小时）
        high_risk_count: 高风险数量
        department_stats: 按科室统计
        doctor_stats: 按医生统计
        record_type_stats: 按病历类型统计
    """

    total_records: int = 0
    pending_count: int = 0
    doctor_signed_count: int = 0
    qc_signed_count: int = 0
    archived_count: int = 0
    avg_window_duration: float = 0.0
    max_window_duration: float = 0.0
    min_window_duration: float = 0.0
    high_risk_count: int = 0
    department_stats: dict = field(default_factory=dict)
    doctor_stats: dict = field(default_factory=dict)
    record_type_stats: dict = field(default_factory=dict)
    time_distribution: dict = field(default_factory=dict)  # 时间段分布


@dataclass
class ConfigRule:
    """
    配置规则数据模型

    Attributes:
        rule_id: 规则ID
        department: 适用科室（None表示全院）
        doctor: 适用医生（None表示科室全体）
        record_type: 适用病历类型（None表示全部）
        threshold_hours: 阈值小时数
        risk_level: 超过阈值后的风险等级
        enabled: 是否启用
    """

    rule_id: str
    department: Optional[str] = None
    doctor: Optional[str] = None
    record_type: Optional[str] = None
    threshold_hours: float = 4.0  # 默认4小时
    risk_level: RiskLevel = RiskLevel.MEDIUM
    enabled: bool = True

    def matches(self, record: MedicalRecord) -> bool:
        """检查规则是否匹配给定病历"""
        if not self.enabled:
            return False
        if self.department and self.department != record.department:
            return False
        if self.doctor and self.doctor != record.attending_doctor:
            return False
        if self.record_type and self.record_type != record.record_type:
            return False
        return True
