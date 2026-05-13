"""
签名事件提取引擎
从解析后的日志数据中提取医生签名和质控师签章事件
构建病历签名状态序列，支持多数据源关联
"""

from datetime import datetime
from typing import List, Optional, Dict, Tuple
from collections import defaultdict

from models import SignatureEvent, MedicalRecord, SignatureStatus
from parsers import ParsedLogEntry


class SignatureEventExtractor:
    """
    签名事件提取引擎

    从HIS/EMR日志中提取签名事件，支持多数据源关联和去重
    """

    def __init__(self):
        """初始化提取引擎"""
        self.events: List[SignatureEvent] = []
        self.records: Dict[str, MedicalRecord] = {}
        self.source_systems = ["HIS", "EMR", "QC"]

    def extract_from_entries(
        self, entries: List[ParsedLogEntry], source_system: str = "HIS"
    ) -> List[SignatureEvent]:
        """
        从解析后的日志条目中提取签名事件

        Args:
            entries: 解析后的日志条目列表
            source_system: 来源系统标识

        Returns:
            提取的签名事件列表
        """
        events = []

        for entry in entries:
            event = self._create_event_from_entry(entry, source_system)
            if event:
                events.append(event)

        return events

    def _create_event_from_entry(
        self, entry: ParsedLogEntry, source_system: str
    ) -> Optional[SignatureEvent]:
        """
        从日志条目创建签名事件

        Args:
            entry: 解析后的日志条目
            source_system: 来源系统

        Returns:
            SignatureEvent 或 None
        """
        event_type = entry.event_type
        if event_type not in ("doctor_sign", "qc_sign", "archive"):
            return None

        event_id = self._generate_event_id(entry.record_id, event_type, entry.timestamp)

        return SignatureEvent(
            event_id=event_id,
            record_id=entry.record_id,
            event_type=event_type,
            timestamp=entry.timestamp,
            operator=entry.operator,
            department=entry.department,
            source_system=source_system,
            extra_data=entry.extra_data or {},
        )

    def _generate_event_id(
        self, record_id: str, event_type: str, timestamp: datetime
    ) -> str:
        """
        生成事件唯一ID

        Args:
            record_id: 病历ID
            event_type: 事件类型
            timestamp: 时间戳

        Returns:
            事件ID
        """
        unique_str = f"{record_id}_{event_type}_{timestamp.isoformat()}"
        return f"evt_{abs(hash(unique_str)) % 100000:05d}"

    def add_events(self, events: List[SignatureEvent]) -> None:
        """
        添加事件列表到引擎

        Args:
            events: 签名事件列表
        """
        self.events.extend(events)

    def merge_multiple_sources(
        self,
        his_events: List[SignatureEvent] = None,
        emr_events: List[SignatureEvent] = None,
        qc_events: List[SignatureEvent] = None,
    ) -> List[SignatureEvent]:
        """
        合并多个数据源的事件

        Args:
            his_events: HIS系统事件列表
            emr_events: EMR系统事件列表
            qc_events: QC系统事件列表

        Returns:
            合并后的事件列表
        """
        all_events = []

        if his_events:
            all_events.extend(his_events)
        if emr_events:
            all_events.extend(emr_events)
        if qc_events:
            all_events.extend(qc_events)

        # 去重
        return self._deduplicate_events(all_events)

    def _deduplicate_events(self, events: List[SignatureEvent]) -> List[SignatureEvent]:
        """
        对事件列表进行去重

        同一病历的同一类型事件，如果时间戳相同或相近，认为是重复

        Args:
            events: 事件列表

        Returns:
            去重后的事件列表
        """
        seen_keys = set()
        unique_events = []

        for event in events:
            # 使用 (record_id, event_type, timestamp) 作为去重键
            # 时间戳精确到分钟来去重
            timestamp_minute = event.timestamp.replace(second=0, microsecond=0)
            key = (event.record_id, event.event_type, timestamp_minute)

            if key not in seen_keys:
                seen_keys.add(key)
                unique_events.append(event)

        return unique_events

    def build_records_from_events(
        self, events: List[SignatureEvent]
    ) -> Dict[str, MedicalRecord]:
        """
        从事件列表构建病历记录字典

        Args:
            events: 签名事件列表

        Returns:
            病历ID到MedicalRecord的映射
        """
        records: Dict[str, MedicalRecord] = {}

        # 按病历ID分组事件
        events_by_record = defaultdict(list)
        for event in events:
            events_by_record[event.record_id].append(event)

        # 构建每条病历的记录
        for record_id, record_events in events_by_record.items():
            record = self._build_record_from_events(record_id, record_events)
            if record:
                records[record_id] = record

        return records

    def _build_record_from_events(
        self, record_id: str, events: List[SignatureEvent]
    ) -> Optional[MedicalRecord]:
        """
        从事件列表构建单条病历记录

        Args:
            record_id: 病历ID
            events: 该病历的所有事件

        Returns:
            MedicalRecord 或 None
        """
        if not events:
            return None

        # 按时间排序事件
        sorted_events = sorted(events, key=lambda e: e.timestamp)

        # 提取基本信息（从第一条事件）
        first_event = sorted_events[0]
        department = first_event.department
        patient_id = first_event.extra_data.get("patient_id", f"P{record_id}")
        patient_name = first_event.extra_data.get("patient_name", "")

        # 初始化时间字段
        doctor_sign_time: Optional[datetime] = None
        qc_sign_time: Optional[datetime] = None
        archive_time: Optional[datetime] = None
        attending_doctor: Optional[str] = None
        qc_inspector: Optional[str] = None

        # 遍历事件，确定各个时间点和操作人
        for event in sorted_events:
            if event.event_type == "doctor_sign":
                doctor_sign_time = event.timestamp
                if not attending_doctor:
                    attending_doctor = event.operator
            elif event.event_type == "qc_sign":
                qc_sign_time = event.timestamp
                if not qc_inspector:
                    qc_inspector = event.operator
            elif event.event_type == "archive":
                archive_time = event.timestamp

        # 确定病历类型（从事件中推断或默认）
        record_type = first_event.extra_data.get("record_type", "入院记录")

        # 创建病历记录
        record = MedicalRecord(
            record_id=record_id,
            patient_id=patient_id,
            patient_name=patient_name,
            record_type=record_type,
            department=department,
            attending_doctor=attending_doctor or "未知医生",
            qc_inspector=qc_inspector,
            doctor_sign_time=doctor_sign_time,
            qc_sign_time=qc_sign_time,
            archive_time=archive_time,
        )

        # 更新状态
        record.update_status()

        return record

    def build_signature_sequence(
        self, record: MedicalRecord
    ) -> List[Tuple[str, datetime, str]]:
        """
        构建病历的签名状态序列

        Args:
            record: 病历记录

        Returns:
            签名状态序列 [(状态描述, 时间, 操作人), ...]
        """
        sequence = []

        if record.created_at:
            sequence.append(("待签", record.created_at, "系统"))

        if record.doctor_sign_time:
            sequence.append(
                ("医生已签", record.doctor_sign_time, record.attending_doctor)
            )

        if record.qc_sign_time:
            sequence.append(
                ("质控已签", record.qc_sign_time, record.qc_inspector or "未知")
            )

        if record.archive_time:
            sequence.append(("归档完成", record.archive_time, "系统"))

        return sequence

    def get_records_with_status(self, status: SignatureStatus) -> List[MedicalRecord]:
        """
        获取指定状态的病历记录

        Args:
            status: 签名状态

        Returns:
            匹配状态的病历记录列表
        """
        return [r for r in self.records.values() if r.current_status == status]

    def get_doctor_signed_qc_pending_records(self) -> List[MedicalRecord]:
        """
        获取医生已签但质控未签的病历（漏签风险）

        Returns:
            漏签风险病历列表
        """
        return self.get_records_with_status(SignatureStatus.DOCTOR_SIGNED)

    def get_records_by_department(self, department: str) -> List[MedicalRecord]:
        """
        按科室获取病历记录

        Args:
            department: 科室名称

        Returns:
            该科室的病历记录列表
        """
        return [r for r in self.records.values() if r.department == department]

    def get_records_by_doctor(self, doctor_name: str) -> List[MedicalRecord]:
        """
        按医生获取病历记录

        Args:
            doctor_name: 医生姓名

        Returns:
            该医生的病历记录列表
        """
        return [r for r in self.records.values() if r.attending_doctor == doctor_name]

    def set_records(self, records: Dict[str, MedicalRecord]) -> None:
        """
        设置病历记录字典

        Args:
            records: 病历ID到MedicalRecord的映射
        """
        self.records = records

    def get_all_records(self) -> Dict[str, MedicalRecord]:
        """
        获取所有病历记录

        Returns:
            病历记录字典
        """
        return self.records

    def get_event_count(self) -> int:
        """
        获取事件总数

        Returns:
            事件数量
        """
        return len(self.events)

    def clear(self) -> None:
        """清空所有数据"""
        self.events.clear()
        self.records.clear()


class MultiSourceExtractor:
    """
    多数据源签名事件提取引擎
    支持从HIS、EMR、QC系统分别提取并关联
    """

    def __init__(self):
        """初始化多数据源提取引擎"""
        self.his_extractor = SignatureEventExtractor()
        self.emr_extractor = SignatureEventExtractor()
        self.qc_extractor = SignatureEventExtractor()
        self.merged_extractor = SignatureEventExtractor()

    def extract_his(self, entries: List[ParsedLogEntry]) -> List[SignatureEvent]:
        """
        从HIS日志提取事件

        Args:
            entries: HIS日志条目

        Returns:
            签名事件列表
        """
        return self.his_extractor.extract_from_entries(entries, "HIS")

    def extract_emr(self, entries: List[ParsedLogEntry]) -> List[SignatureEvent]:
        """
        从EMR日志提取事件

        Args:
            entries: EMR日志条目

        Returns:
            签名事件列表
        """
        return self.emr_extractor.extract_from_entries(entries, "EMR")

    def extract_qc(self, entries: List[ParsedLogEntry]) -> List[SignatureEvent]:
        """
        从QC日志提取事件

        Args:
            entries: QC日志条目

        Returns:
            签名事件列表
        """
        return self.qc_extractor.extract_from_entries(entries, "QC")

    def merge_all(
        self,
        his_events: List[SignatureEvent] = None,
        emr_events: List[SignatureEvent] = None,
        qc_events: List[SignatureEvent] = None,
    ) -> List[SignatureEvent]:
        """
        合并所有数据源的事件

        Args:
            his_events: HIS事件列表
            emr_events: EMR事件列表
            qc_events: QC事件列表

        Returns:
            合并后的事件列表
        """
        return self.merged_extractor.merge_multiple_sources(
            his_events, emr_events, qc_events
        )

    def build_merged_records(
        self, events: List[SignatureEvent]
    ) -> Dict[str, MedicalRecord]:
        """
        从合并后的事件构建病历记录

        Args:
            events: 合并后的事件列表

        Returns:
            病历记录字典
        """
        return self.merged_extractor.build_records_from_events(events)

    def get_doctor_signed_qc_pending(self) -> List[MedicalRecord]:
        """
        获取医生已签但质控未签的病历（所有数据源合并后）

        Returns:
            漏签风险病历列表
        """
        return self.merged_extractor.get_doctor_signed_qc_pending_records()
