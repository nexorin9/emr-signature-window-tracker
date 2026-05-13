"""
数据适配器层单元测试
"""

import pytest
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from adapters import (
    AdapterConfig,
    StandardHisAdapter,
    StandardEmrAdapter,
    AdaptedRecord,
)
from models import SignatureEvent


class TestAdapterConfig:
    """AdapterConfig测试"""

    def test_default_config(self):
        """测试默认配置"""
        config = AdapterConfig()
        assert config.system_name == "UNKNOWN"
        assert config.default_department == "未知科室"
        assert config.default_operator == "未知操作人"
        assert config.encoding == "utf-8"
        assert len(config.timestamp_formats) > 0

    def test_custom_config(self):
        """测试自定义配置"""
        config = AdapterConfig(
            system_name="TEST_HIS",
            default_department="测试科室",
            department_code_map={"D001": "内科", "D002": "外科"},
        )
        assert config.system_name == "TEST_HIS"
        assert config.default_department == "测试科室"
        assert config.department_code_map["D001"] == "内科"


class TestAdaptedRecord:
    """AdaptedRecord测试"""

    def test_to_signature_event(self):
        """测试转换为SignatureEvent"""
        adapted = AdaptedRecord(
            record_id="MR001",
            patient_id="PAT001",
            department="内科",
            attending_doctor="张三",
            doctor_sign_time=datetime(2025, 5, 8, 14, 30, 0),
            source_system="HIS",
        )

        event = adapted.to_signature_event(
            event_type="doctor_sign",
            timestamp=datetime(2025, 5, 8, 14, 30, 0),
            operator="张三",
        )

        assert event.record_id == "MR001"
        assert event.event_type == "doctor_sign"
        assert event.operator == "张三"
        assert event.department == "内科"

    def test_to_medical_record(self):
        """测试转换为MedicalRecord"""
        adapted = AdaptedRecord(
            record_id="MR001",
            patient_id="PAT001",
            patient_name="李四",
            department="内科",
            attending_doctor="张三",
            doctor_sign_time=datetime(2025, 5, 8, 14, 30, 0),
            qc_sign_time=datetime(2025, 5, 8, 16, 30, 0),
            source_system="HIS",
        )

        record = adapted.to_medical_record()

        assert record.record_id == "MR001"
        assert record.patient_id == "PAT001"
        assert record.department == "内科"
        assert record.doctor_sign_time == datetime(2025, 5, 8, 14, 30, 0)
        assert record.qc_sign_time == datetime(2025, 5, 8, 16, 30, 0)


class TestBaseAdapter:
    """BaseAdapter测试"""

    def test_parse_timestamp_formats(self):
        """测试时间戳解析"""
        config = AdapterConfig()
        adapter = StandardHisAdapter(config)

        # 测试多种时间格式
        ts1 = adapter.parse_timestamp("2025-05-08 14:30:00")
        assert ts1 == datetime(2025, 5, 8, 14, 30, 0)

        ts2 = adapter.parse_timestamp("2025/05/08 14:30:00")
        assert ts2 == datetime(2025, 5, 8, 14, 30, 0)

        ts3 = adapter.parse_timestamp("2025-05-08T14:30:00")
        assert ts3 == datetime(2025, 5, 8, 14, 30, 0)

    def test_map_department(self):
        """测试科室映射"""
        config = AdapterConfig(department_code_map={"D001": "内科", "D002": "外科"})
        adapter = StandardHisAdapter(config)

        assert adapter.map_department("D001") == "内科"
        assert adapter.map_department("内科") == "内科"
        assert adapter.map_department("") == "未知科室"

    def test_map_doctor(self):
        """测试医生映射"""
        config = AdapterConfig(doctor_code_map={"D001": "张三", "D002": "李四"})
        adapter = StandardHisAdapter(config)

        assert adapter.map_doctor("D001") == "张三"
        assert adapter.map_doctor("张三") == "张三"
        assert adapter.map_doctor("") == "未知操作人"

    def test_normalize_event_type(self):
        """测试事件类型规范化"""
        adapter = StandardHisAdapter()

        assert adapter.normalize_event_type("doctor_sign") == "doctor_sign"
        assert adapter.normalize_event_type("医生签名") == "doctor_sign"
        assert adapter.normalize_event_type("电子签名") == "doctor_sign"
        assert adapter.normalize_event_type("qc_sign") == "qc_sign"
        assert adapter.normalize_event_type("质控签章") == "qc_sign"
        assert adapter.normalize_event_type("归档") == "archive"
        assert adapter.normalize_event_type("unknown") is None


class TestStandardHisAdapter:
    """StandardHisAdapter测试"""

    def test_parse_valid_csv_line(self):
        """测试解析有效CSV行"""
        adapter = StandardHisAdapter()

        line = "MR001,doctor_sign,2025-05-08 14:30:00,张三,内科,PAT001,李四,入院记录,D001,Q001"

        result = adapter.parse_raw_line(line)

        assert result is not None
        assert result.record_id == "MR001"
        assert result.department == "内科"
        assert result.attending_doctor == "张三"
        assert result.patient_id == "PAT001"
        assert result.record_type == "入院记录"
        assert result.doctor_sign_time == datetime(2025, 5, 8, 14, 30, 0)

    def test_parse_csv_line_with_department_mapping(self):
        """测试带科室映射的CSV解析"""
        config = AdapterConfig(department_code_map={"D001": "内科"})
        adapter = StandardHisAdapter(config)

        line = "MR001,doctor_sign,2025-05-08 14:30:00,张三,D001,PAT001,李四,入院记录,D001,Q001"

        result = adapter.parse_raw_line(line)

        assert result is not None
        assert result.department == "内科"

    def test_parse_qc_sign_event(self):
        """测试解析质控签章事件"""
        adapter = StandardHisAdapter()

        line = (
            "MR001,qc_sign,2025-05-08 16:30:00,王五,内科,PAT001,李四,入院记录,D001,Q001"
        )

        result = adapter.parse_raw_line(line)

        assert result is not None
        assert result.qc_sign_time == datetime(2025, 5, 8, 16, 30, 0)

    def test_parse_archive_event(self):
        """测试解析归档事件"""
        adapter = StandardHisAdapter()

        line = (
            "MR001,archive,2025-05-08 18:30:00,系统,内科,PAT001,李四,入院记录,D001,Q001"
        )

        result = adapter.parse_raw_line(line)

        assert result is not None
        assert result.archive_time == datetime(2025, 5, 8, 18, 30, 0)

    def test_skip_invalid_lines(self):
        """测试跳过无效行"""
        adapter = StandardHisAdapter()

        # 空行
        assert adapter.parse_raw_line("") is None
        # 注释行
        assert adapter.parse_raw_line("# comment") is None
        # 缺少record_id
        assert (
            adapter.parse_raw_line(",doctor_sign,2025-05-08 14:30:00,张三,内科") is None
        )

    def test_parse_csv_file(self):
        """测试解析CSV文件"""
        adapter = StandardHisAdapter()

        with TemporaryDirectory() as tmpdir:
            csv_file = Path(tmpdir) / "test_his.csv"
            csv_file.write_text(
                "MR001,doctor_sign,2025-05-08 14:30:00,张三,内科,PAT001,李四,入院记录,D001,Q001\n"
                "MR002,qc_sign,2025-05-08 16:30:00,王五,外科,PAT002,王六,出院记录,D002,Q002\n",
                encoding="utf-8",
            )

            results = adapter.parse_raw_file(str(csv_file))

            assert len(results) == 2
            assert results[0].record_id == "MR001"
            assert results[1].record_id == "MR002"

    def test_to_signature_event(self):
        """测试转换为SignatureEvent"""
        adapter = StandardHisAdapter()

        adapted = AdaptedRecord(
            record_id="MR001",
            department="内科",
            attending_doctor="张三",
            doctor_sign_time=datetime(2025, 5, 8, 14, 30, 0),
            source_system="HIS",
        )

        event = adapter.to_signature_event(adapted)

        assert event.record_id == "MR001"
        assert event.event_type == "doctor_sign"
        assert event.operator == "张三"
        assert event.department == "内科"

    def test_merge_records(self):
        """测试合并同一病历的多条记录"""
        adapter = StandardHisAdapter()

        records = [
            AdaptedRecord(
                record_id="MR001",
                department="内科",
                doctor_sign_time=datetime(2025, 5, 8, 14, 30, 0),
            ),
            AdaptedRecord(
                record_id="MR001",
                department="内科",
                qc_sign_time=datetime(2025, 5, 8, 16, 30, 0),
            ),
        ]

        merged = adapter.merge_records(records)

        assert len(merged) == 1
        assert merged[0].doctor_sign_time == datetime(2025, 5, 8, 14, 30, 0)
        assert merged[0].qc_sign_time == datetime(2025, 5, 8, 16, 30, 0)


class TestStandardEmrAdapter:
    """StandardEmrAdapter测试"""

    def test_parse_valid_csv_line(self):
        """测试解析有效CSV行"""
        adapter = StandardEmrAdapter()

        line = "MR001,doctorSign,2025-05-08 14:30:00,D001,张三,内科,V001,入院记录"

        result = adapter.parse_raw_line(line)

        assert result is not None
        assert result.record_id == "MR001"
        assert result.department == "内科"
        assert result.attending_doctor == "张三"

    def test_parse_json_line(self):
        """测试解析JSON格式行"""
        adapter = StandardEmrAdapter()

        line = '{"recordId":"MR001","actionType":"doctorSign","actionTime":"2025-05-08 14:30:00","userId":"D001","userName":"张三","deptName":"内科","visitId":"V001","docType":"入院记录"}'

        result = adapter.parse_raw_line(line)

        assert result is not None
        assert result.record_id == "MR001"
        assert result.record_type == "入院记录"
        assert result.doctor_sign_time == datetime(2025, 5, 8, 14, 30, 0)

    def test_parse_json_line_variant(self):
        """测试解析JSON格式行（camelCase变体）"""
        adapter = StandardEmrAdapter()

        line = '{"record_id":"MR001","action_type":"qc_sign","action_time":"2025-05-08 16:30:00","user_id":"Q001","user_name":"王五","dept_name":"内科"}'

        result = adapter.parse_raw_line(line)

        assert result is not None
        assert result.record_id == "MR001"
        assert result.qc_sign_time == datetime(2025, 5, 8, 16, 30, 0)

    def test_skip_invalid_json(self):
        """测试跳过无效JSON"""
        adapter = StandardEmrAdapter()

        assert adapter.parse_raw_line('{"invalid"}') is None
        assert adapter.parse_raw_line("{}") is None

    def test_parse_json_file(self):
        """测试解析JSON Lines文件"""
        adapter = StandardEmrAdapter()

        with TemporaryDirectory() as tmpdir:
            json_file = Path(tmpdir) / "test_emr.jsonl"
            json_file.write_text(
                '{"recordId":"MR001","actionType":"doctorSign","actionTime":"2025-05-08 14:30:00","userId":"D001","userName":"张三","deptName":"内科"}\n'
                '{"recordId":"MR002","actionType":"qcSign","actionTime":"2025-05-08 16:30:00","userId":"Q001","userName":"王五","deptName":"外科"}\n',
                encoding="utf-8",
            )

            results = adapter.parse_raw_file(str(json_file))

            assert len(results) == 2

    def test_to_signature_event_from_qc(self):
        """测试从质控事件转换"""
        adapter = StandardEmrAdapter()

        adapted = AdaptedRecord(
            record_id="MR001",
            department="内科",
            attending_doctor="张三",
            qc_inspector="王五",
            qc_sign_time=datetime(2025, 5, 8, 16, 30, 0),
            source_system="EMR",
        )

        event = adapter.to_signature_event(adapted)

        assert event.event_type == "qc_sign"
        assert event.timestamp == datetime(2025, 5, 8, 16, 30, 0)

    def test_adapt_file_csv(self):
        """测试适配CSV文件返回SignatureEvent列表"""
        adapter = StandardEmrAdapter()

        with TemporaryDirectory() as tmpdir:
            csv_file = Path(tmpdir) / "test.csv"
            csv_file.write_text(
                "MR001,doctorSign,2025-05-08 14:30:00,D001,张三,内科,V001,入院记录\n",
                encoding="utf-8",
            )

            events = adapter.adapt_file(str(csv_file))

            assert len(events) == 1
            assert isinstance(events[0], SignatureEvent)


class TestAdapterIntegration:
    """适配器集成测试"""

    def test_his_and_emr_adapters_different_outputs(self):
        """测试HIS和EMR适配器产生不同的source_system"""
        his_adapter = StandardHisAdapter()
        emr_adapter = StandardEmrAdapter()

        his_line = "MR001,doctor_sign,2025-05-08 14:30:00,张三,内科,PAT001,李四,入院记录,D001,Q001"
        emr_line = "MR001,doctorSign,2025-05-08 14:30:00,D001,张三,内科,V001,入院记录"

        his_result = his_adapter.parse_raw_line(his_line)
        emr_result = emr_adapter.parse_raw_line(emr_line)

        assert his_result.source_system == "HIS"
        assert emr_result.source_system == "EMR"

    def test_field_mapping_override(self):
        """测试字段映射覆盖"""
        config = AdapterConfig(
            field_mapping={
                "record_id": "record_id",
                "event_type": "action_type",
                "timestamp": "action_time",
                "operator": "user_name",
                "department": "dept_name",
            }
        )
        adapter = StandardHisAdapter(config)

        line = "MR001,doctor_sign,2025-05-08 14:30:00,张三,内科,PAT001"

        result = adapter.parse_raw_line(line)

        # 使用自定义字段映射后仍能正常解析（因为我们使用的是列索引）
        assert result is not None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
