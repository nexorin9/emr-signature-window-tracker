"""
数据适配器基类
定义统一接口，用于适配不同医院HIS/EMR系统的日志格式差异
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional, Dict, Any, TypeVar, Generic

from models import SignatureEvent, MedicalRecord

T = TypeVar("T")


@dataclass
class AdapterConfig:
    """
    适配器配置

    Attributes:
        system_name: 系统名称（如 HIS/EMR/QC）
        field_mapping: 字段映射配置
        timestamp_formats: 支持的时间戳格式列表
        department_code_map: 科室代码映射（代码 -> 名称）
        doctor_code_map: 医生代码映射（代码 -> 姓名）
        default_department: 默认科室名称
        encoding: 文件编码（默认utf-8）
        csv_delimiter: CSV分隔符（默认,）
    """

    system_name: str = "UNKNOWN"
    field_mapping: Dict[str, str] = field(default_factory=dict)
    timestamp_formats: List[str] = field(
        default_factory=lambda: [
            "%Y-%m-%d %H:%M:%S",
            "%Y/%m/%d %H:%M:%S",
            "%Y-%m-%d %H:%M",
            "%Y/%m/%d %H:%M",
            "%Y-%m-%dT%H:%M:%S",
        ]
    )
    department_code_map: Dict[str, str] = field(default_factory=dict)
    doctor_code_map: Dict[str, str] = field(default_factory=dict)
    default_department: str = "未知科室"
    default_operator: str = "未知操作人"
    encoding: str = "utf-8"
    csv_delimiter: str = ","


class BaseAdapter(ABC, Generic[T]):
    """
    数据适配器基类

    提供统一接口，将不同格式的原始日志数据转换为内部数据模型
    """

    def __init__(self, config: Optional[AdapterConfig] = None):
        """
        初始化适配器

        Args:
            config: 适配器配置
        """
        self.config = config or AdapterConfig()
        self._init_field_mapping()

    def _init_field_mapping(self) -> None:
        """初始化字段映射"""
        if not self.config.field_mapping:
            self.config.field_mapping = self._get_default_field_mapping()

    @abstractmethod
    def _get_default_field_mapping(self) -> Dict[str, str]:
        """
        获取默认字段映射（子类实现）

        Returns:
            字段映射字典 {目标字段: 源字段}
        """
        pass

    @abstractmethod
    def parse_raw_line(self, line: str) -> Optional[T]:
        """
        解析单行原始数据（子类实现）

        Args:
            line: 原始数据行

        Returns:
            解析后的对象或None
        """
        pass

    @abstractmethod
    def parse_raw_file(self, file_path: str) -> List[T]:
        """
        解析原始数据文件（子类实现）

        Args:
            file_path: 文件路径

        Returns:
            解析后的对象列表
        """
        pass

    def parse_timestamp(self, timestamp_str: str) -> Optional[datetime]:
        """
        解析时间戳字符串

        Args:
            timestamp_str: 时间戳字符串

        Returns:
            datetime对象或None
        """
        if not timestamp_str:
            return None

        timestamp_str = timestamp_str.strip()

        for fmt in self.config.timestamp_formats:
            try:
                return datetime.strptime(timestamp_str, fmt)
            except ValueError:
                continue

        # 尝试ISO格式
        try:
            return datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))
        except ValueError:
            pass

        return None

    def map_department(self, code_or_name: str) -> str:
        """
        映射科室代码到科室名称

        Args:
            code_or_name: 科室代码或名称

        Returns:
            科室名称
        """
        if not code_or_name:
            return self.config.default_department

        code_or_name = code_or_name.strip()
        return self.config.department_code_map.get(code_or_name, code_or_name)

    def map_doctor(self, code_or_name: str) -> str:
        """
        映射医生代码到医生姓名

        Args:
            code_or_name: 医生代码或姓名

        Returns:
            医生姓名
        """
        if not code_or_name:
            return self.config.default_operator

        code_or_name = code_or_name.strip()
        return self.config.doctor_code_map.get(code_or_name, code_or_name)

    def normalize_event_type(self, event_type: str) -> Optional[str]:
        """
        规范化事件类型

        Args:
            event_type: 原始事件类型

        Returns:
            规范化后的事件类型或None
        """
        if not event_type:
            return None

        event_type_lower = event_type.lower().strip()

        # 标准事件类型映射
        event_type_map = {
            "doctor_sign": [
                "doctor_sign",
                "doctor_signature",
                "医生签名",
                "电子签名",
                "d_sign",
                "dsign",
                "doctorsign",
                "doctor-sign",
                "doctorSign",
                "DoctorSign",
                "DOCTOR_SIGN",
            ],
            "qc_sign": [
                "qc_sign",
                "qc_signature",
                "质控签名",
                "质控签章",
                "q_sign",
                "qsign",
                "qcsign",
                "qc-sign",
                "qcSign",
                "QCSign",
                "QC_SIGN",
                "qcCheck",
            ],
            "archive": [
                "archive",
                "归档",
                "归档完成",
                "archiving",
                "archived",
                "archiveSign",
                "ARCHIVE",
            ],
        }

        for standard_type, aliases in event_type_map.items():
            if event_type_lower in aliases or event_type_lower == standard_type:
                return standard_type

        return None

    def to_signature_event(self, parsed: T) -> SignatureEvent:
        """
        将解析后的对象转换为SignatureEvent（子类实现）

        Args:
            parsed: 解析后的对象

        Returns:
            SignatureEvent对象
        """
        raise NotImplementedError("子类必须实现to_signature_event方法")

    def to_medical_record(self, parsed: T) -> MedicalRecord:
        """
        将解析后的对象转换为MedicalRecord（子类实现）

        Args:
            parsed: 解析后的对象

        Returns:
            MedicalRecord对象
        """
        raise NotImplementedError("子类必须实现to_medical_record方法")

    def adapt_file(self, file_path: str) -> List[SignatureEvent]:
        """
        适配文件并转换为SignatureEvent列表

        Args:
            file_path: 文件路径

        Returns:
            SignatureEvent列表
        """
        parsed_items = self.parse_raw_file(file_path)
        return [
            self.to_signature_event(item) for item in parsed_items if item is not None
        ]

    def adapt_files(self, file_paths: List[str]) -> List[SignatureEvent]:
        """
        适配多个文件并合并结果

        Args:
            file_paths: 文件路径列表

        Returns:
            合并后的SignatureEvent列表
        """
        all_events = []
        for file_path in file_paths:
            try:
                events = self.adapt_file(file_path)
                all_events.extend(events)
            except Exception as e:
                print(f"适配文件 {file_path} 时出错: {e}")
        return all_events


@dataclass
class AdaptedRecord:
    """
    适配后的记录数据（中间格式）

    Attributes:
        record_id: 病历记录ID
        patient_id: 患者ID
        patient_name: 患者姓名
        record_type: 病历类型
        department: 科室
        attending_doctor: 主治医生
        qc_inspector: 质控师
        doctor_sign_time: 医生签名时间
        qc_sign_time: 质控签名时间
        archive_time: 归档时间
        source_system: 来源系统
        extra_data: 额外数据
    """

    record_id: str
    patient_id: Optional[str] = None
    patient_name: Optional[str] = None
    record_type: Optional[str] = None
    department: str = "未知科室"
    attending_doctor: str = "未知医生"
    qc_inspector: Optional[str] = None
    doctor_sign_time: Optional[datetime] = None
    qc_sign_time: Optional[datetime] = None
    archive_time: Optional[datetime] = None
    source_system: str = "UNKNOWN"
    extra_data: Dict[str, Any] = field(default_factory=dict)

    def to_signature_event(
        self, event_type: str, timestamp: datetime, operator: str
    ) -> SignatureEvent:
        """
        转换为SignatureEvent

        Args:
            event_type: 事件类型
            timestamp: 事件时间戳
            operator: 操作人

        Returns:
            SignatureEvent对象
        """
        return SignatureEvent(
            event_id=f"{self.record_id}_{event_type}_{timestamp.strftime('%Y%m%d%H%M%S')}",
            record_id=self.record_id,
            event_type=event_type,
            timestamp=timestamp,
            operator=operator,
            department=self.department,
            source_system=self.source_system,
            extra_data=self.extra_data,
        )

    def to_medical_record(self) -> MedicalRecord:
        """
        转换为MedicalRecord

        Returns:
            MedicalRecord对象
        """
        record = MedicalRecord(
            record_id=self.record_id,
            patient_id=self.patient_id or "",
            patient_name=self.patient_name or "",
            record_type=self.record_type or "通用病历",
            department=self.department,
            attending_doctor=self.attending_doctor,
            qc_inspector=self.qc_inspector,
            doctor_sign_time=self.doctor_sign_time,
            qc_sign_time=self.qc_sign_time,
            archive_time=self.archive_time,
        )
        record.update_status()
        return record
