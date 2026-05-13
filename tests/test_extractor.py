"""
签名事件提取器单元测试
测试提取器的基本功能
"""

import pytest
from datetime import datetime
from extractor import SignatureEventExtractor, MultiSourceExtractor
from parsers import ParsedLogEntry
from models import SignatureEvent, MedicalRecord, SignatureStatus


class TestSignatureEventExtractor:
    """测试SignatureEventExtractor类"""

    def setup_method(self):
        """测试前准备"""
        self.extractor = SignatureEventExtractor()

    def test_extract_doctor_sign_event(self):
        """测试医生签名事件提取"""
        entries = [
            ParsedLogEntry(
                record_id="R001",
                event_type="doctor_sign",
                timestamp=datetime(2025, 5, 8, 10, 30, 0),
                operator="张医生",
                department="内科",
                patient_id="P001",
            )
        ]

        events = self.extractor.extract_from_entries(entries, "HIS")
        assert len(events) == 1
        assert events[0].event_type == "doctor_sign"
        assert events[0].operator == "张医生"

    def test_extract_qc_sign_event(self):
        """测试质控签名事件提取"""
        entries = [
            ParsedLogEntry(
                record_id="R001",
                event_type="qc_sign",
                timestamp=datetime(2025, 5, 8, 14, 30, 0),
                operator="李质控",
                department="内科",
                patient_id="P001",
            )
        ]

        events = self.extractor.extract_from_entries(entries, "EMR")
        assert len(events) == 1
        assert events[0].event_type == "qc_sign"
        assert events[0].operator == "李质控"

    def test_skip_invalid_event_type(self):
        """测试跳过无效事件类型"""
        entries = [
            ParsedLogEntry(
                record_id="R001",
                event_type="login",  # 无效类型
                timestamp=datetime(2025, 5, 8, 10, 30, 0),
                operator="张医生",
                department="内科",
                patient_id="P001",
            )
        ]

        events = self.extractor.extract_from_entries(entries, "HIS")
        assert len(events) == 0

    def test_deduplicate_events(self):
        """测试事件去重"""
        events = [
            SignatureEvent(
                event_id="e1",
                record_id="R001",
                event_type="doctor_sign",
                timestamp=datetime(2025, 5, 8, 10, 30, 0),
                operator="张医生",
                department="内科",
                source_system="HIS",
            ),
            SignatureEvent(
                event_id="e2",
                record_id="R001",
                event_type="doctor_sign",
                timestamp=datetime(2025, 5, 8, 10, 30, 30),  # 30秒后，同一分钟
                operator="张医生",
                department="内科",
                source_system="EMR",
            ),
        ]

        unique = self.extractor._deduplicate_events(events)
        # 同一分钟的事件应被去重
        assert len(unique) == 1

    def test_build_records_from_events(self):
        """测试从事件构建病历记录"""
        events = [
            SignatureEvent(
                event_id="e1",
                record_id="R001",
                event_type="doctor_sign",
                timestamp=datetime(2025, 5, 8, 10, 0, 0),
                operator="张医生",
                department="内科",
                source_system="HIS",
                extra_data={"patient_id": "P001", "patient_name": "王五"},
            ),
            SignatureEvent(
                event_id="e2",
                record_id="R001",
                event_type="qc_sign",
                timestamp=datetime(2025, 5, 8, 14, 0, 0),
                operator="李质控",
                department="内科",
                source_system="EMR",
            ),
        ]

        records = self.extractor.build_records_from_events(events)
        assert "R001" in records
        record = records["R001"]
        assert record.doctor_sign_time == datetime(2025, 5, 8, 10, 0, 0)
        assert record.qc_sign_time == datetime(2025, 5, 8, 14, 0, 0)
        assert record.attending_doctor == "张医生"
        assert record.qc_inspector == "李质控"

    def test_get_doctor_signed_qc_pending_records(self):
        """测试获取医生已签但质控未签的病历"""
        records = {
            "R001": MedicalRecord(
                record_id="R001",
                patient_id="P001",
                patient_name="王五",
                record_type="入院记录",
                department="内科",
                attending_doctor="张医生",
                doctor_sign_time=datetime(2025, 5, 8, 10, 0, 0),
                qc_sign_time=None,
                current_status=SignatureStatus.DOCTOR_SIGNED,
            ),
            "R002": MedicalRecord(
                record_id="R002",
                patient_id="P002",
                patient_name="赵六",
                record_type="入院记录",
                department="内科",
                attending_doctor="周医生",
                doctor_sign_time=datetime(2025, 5, 8, 10, 0, 0),
                qc_sign_time=datetime(2025, 5, 8, 12, 0, 0),
                current_status=SignatureStatus.QC_SIGNED,
            ),
        }

        self.extractor.set_records(records)
        pending = self.extractor.get_doctor_signed_qc_pending_records()
        assert len(pending) == 1
        assert pending[0].record_id == "R001"


class TestMultiSourceExtractor:
    """测试MultiSourceExtractor类"""

    def setup_method(self):
        """测试前准备"""
        self.extractor = MultiSourceExtractor()

    def test_extract_from_multiple_sources(self):
        """测试多数据源提取"""
        his_entries = [
            ParsedLogEntry(
                record_id="R001",
                event_type="doctor_sign",
                timestamp=datetime(2025, 5, 8, 10, 0, 0),
                operator="张医生",
                department="内科",
                patient_id="P001",
            )
        ]

        emr_entries = [
            ParsedLogEntry(
                record_id="R001",
                event_type="qc_sign",
                timestamp=datetime(2025, 5, 8, 14, 0, 0),
                operator="李质控",
                department="内科",
                patient_id="P001",
            )
        ]

        his_events = self.extractor.extract_his(his_entries)
        emr_events = self.extractor.extract_emr(emr_entries)

        assert len(his_events) == 1
        assert len(emr_events) == 1

    def test_merge_all_sources(self):
        """测试合并所有数据源"""
        his_events = [
            SignatureEvent(
                event_id="e1",
                record_id="R001",
                event_type="doctor_sign",
                timestamp=datetime(2025, 5, 8, 10, 0, 0),
                operator="张医生",
                department="内科",
                source_system="HIS",
            )
        ]

        emr_events = [
            SignatureEvent(
                event_id="e2",
                record_id="R001",
                event_type="qc_sign",
                timestamp=datetime(2025, 5, 8, 14, 0, 0),
                operator="李质控",
                department="内科",
                source_system="EMR",
            )
        ]

        merged = self.extractor.merge_all(his_events, emr_events)
        assert len(merged) == 2

    def test_build_merged_records(self):
        """测试从合并事件构建病历"""
        his_events = [
            SignatureEvent(
                event_id="e1",
                record_id="R001",
                event_type="doctor_sign",
                timestamp=datetime(2025, 5, 8, 10, 0, 0),
                operator="张医生",
                department="内科",
                source_system="HIS",
                extra_data={"patient_id": "P001", "patient_name": "王五"},
            )
        ]

        emr_events = [
            SignatureEvent(
                event_id="e2",
                record_id="R001",
                event_type="qc_sign",
                timestamp=datetime(2025, 5, 8, 14, 0, 0),
                operator="李质控",
                department="内科",
                source_system="EMR",
            )
        ]

        merged = self.extractor.merge_all(his_events, emr_events)
        records = self.extractor.build_merged_records(merged)

        assert "R001" in records
        record = records["R001"]
        assert record.is_doctor_signed()
        assert record.is_qc_signed()
        assert record.get_window_duration() == 4.0  # 4小时窗口

    def test_get_doctor_signed_qc_pending(self):
        """测试获取漏签风险病历"""
        records = {
            "R001": MedicalRecord(
                record_id="R001",
                patient_id="P001",
                patient_name="王五",
                record_type="入院记录",
                department="内科",
                attending_doctor="张医生",
                doctor_sign_time=datetime(2025, 5, 8, 10, 0, 0),
                current_status=SignatureStatus.DOCTOR_SIGNED,
            ),
        }

        self.extractor.merged_extractor.set_records(records)
        pending = self.extractor.get_doctor_signed_qc_pending()

        assert len(pending) == 1
        assert pending[0].record_id == "R001"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
