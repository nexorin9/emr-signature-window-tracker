"""
日志解析器单元测试
测试 HIS 和 EMR 日志解析器的正确性
"""

import pytest
from datetime import datetime

from parsers import HisLogParser, EmrLogParser, ParsedLogEntry


class TestHisLogParser:
    """测试 HisLogParser 类"""

    def setup_method(self):
        """测试前准备"""
        self.parser = HisLogParser()

    def test_parse_doctor_sign_line(self):
        """测试解析医生签名行"""
        line = "R001,doctor_sign,2025-05-08 10:30:00,张医生,内科,P001"

        entry = self.parser.parse_line(line)

        assert entry is not None
        assert entry.record_id == "R001"
        assert entry.event_type == "doctor_sign"
        assert entry.timestamp == datetime(2025, 5, 8, 10, 30, 0)
        assert entry.operator == "张医生"
        assert entry.department == "内科"
        assert entry.patient_id == "P001"

    def test_parse_qc_sign_line(self):
        """测试解析质控签名行"""
        line = "R001,qc_sign,2025-05-08 14:30:00,李质控,内科,P001"

        entry = self.parser.parse_line(line)

        assert entry is not None
        assert entry.event_type == "qc_sign"
        assert entry.operator == "李质控"

    def test_parse_archive_line(self):
        """测试解析归档行"""
        line = "R001,archive,2025-05-08 16:00:00,系统,内科,P001"

        entry = self.parser.parse_line(line)

        assert entry is not None
        assert entry.event_type == "archive"

    def test_parse_with_chinese_alias(self):
        """测试解析带中文别名的事件类型"""
        line = "R001,医生签名,2025-05-08 10:30:00,张医生,内科,P001"

        entry = self.parser.parse_line(line)

        assert entry is not None
        assert entry.event_type == "doctor_sign"

    def test_parse_with_电子签名_alias(self):
        """测试解析电子签名别名"""
        line = "R001,电子签名,2025-05-08 10:30:00,张医生,内科,P001"

        entry = self.parser.parse_line(line)

        assert entry is not None
        assert entry.event_type == "doctor_sign"

    def test_skip_invalid_event_type(self):
        """测试跳过无效事件类型"""
        line = "R001,login,2025-05-08 10:30:00,张医生,内科,P001"

        entry = self.parser.parse_line(line)

        assert entry is None

    def test_skip_empty_line(self):
        """测试跳过空行"""
        entry = self.parser.parse_line("")

        assert entry is None

    def test_skip_comment_line(self):
        """测试跳过注释行"""
        entry = self.parser.parse_line("# 这是一条注释")

        assert entry is None

    def test_parse_line_with_quotes(self):
        """测试解析带引号的字段"""
        line = '"R001","doctor_sign","2025-05-08 10:30:00","张医生","内科","P001"'

        entry = self.parser.parse_line(line)

        assert entry is not None
        assert entry.record_id == "R001"
        assert entry.event_type == "doctor_sign"

    def test_parse_invalid_timestamp(self):
        """测试解析无效时间戳"""
        line = "R001,doctor_sign,invalid_timestamp,张医生,内科,P001"

        entry = self.parser.parse_line(line)

        assert entry is None

    def test_parse_missing_fields(self):
        """测试解析字段缺失的行"""
        line = "R001,doctor_sign"

        entry = self.parser.parse_line(line)

        assert entry is None

    def test_parse_with_custom_delimiter(self):
        """测试解析自定义分隔符"""
        parser = HisLogParser(config={"csv_delimiter": ";"})
        line = "R001;doctor_sign;2025-05-08 10:30:00;张医生;内科;P001"

        entry = parser.parse_line(line)

        assert entry is not None
        assert entry.record_id == "R001"

    def test_parse_with_department_code_map(self):
        """测试科室代码映射"""
        parser = HisLogParser(
            config={"department_code_map": {"D01": "内科", "D02": "外科"}}
        )
        line = "R001,doctor_sign,2025-05-08 10:30:00,张医生,D01,P001"

        entry = parser.parse_line(line)

        assert entry is not None
        assert entry.department == "内科"

    def test_parse_multiple_timestamp_formats(self):
        """测试多种时间戳格式"""
        test_cases = [
            (
                "R001,doctor_sign,2025-05-08 10:30:00,张医生,内科,P001",
                datetime(2025, 5, 8, 10, 30, 0),
            ),
            (
                "R001,doctor_sign,2025/05/08 10:30:00,张医生,内科,P001",
                datetime(2025, 5, 8, 10, 30, 0),
            ),
            (
                "R001,doctor_sign,2025-05-08T10:30:00,张医生,内科,P001",
                datetime(2025, 5, 8, 10, 30, 0),
            ),
        ]

        for line, expected_time in test_cases:
            entry = self.parser.parse_line(line)
            assert entry is not None
            assert entry.timestamp == expected_time

    def test_filter_invalid_entries(self):
        """测试过滤无效条目"""
        entries = [
            ParsedLogEntry(
                record_id="R001",
                event_type="doctor_sign",
                timestamp=datetime(2025, 5, 8, 10, 30, 0),
                operator="张医生",
                department="内科",
                patient_id="P001",
            ),
            ParsedLogEntry(
                record_id="",  # 无效：空record_id
                event_type="doctor_sign",
                timestamp=datetime(2025, 5, 8, 10, 30, 0),
                operator="张医生",
                department="内科",
                patient_id="P001",
            ),
            ParsedLogEntry(
                record_id="R002",
                event_type="doctor_sign",
                timestamp=None,  # 无效：空timestamp
                operator="张医生",
                department="内科",
                patient_id="P001",
            ),
        ]

        valid = self.parser.filter_invalid_entries(entries)

        assert len(valid) == 1
        assert valid[0].record_id == "R001"

    def test_normalize_event_type(self):
        """测试事件类型规范化"""
        assert self.parser._normalize_event_type("doctor_sign") == "doctor_sign"
        assert self.parser._normalize_event_type("doctor_signature") == "doctor_sign"
        assert self.parser._normalize_event_type("医生签名") == "doctor_sign"
        assert self.parser._normalize_event_type("电子签名") == "doctor_sign"
        assert self.parser._normalize_event_type("qc_sign") == "qc_sign"
        assert self.parser._normalize_event_type("质控签章") == "qc_sign"
        assert self.parser._normalize_event_type("归档") == "archive"
        assert self.parser._normalize_event_type("invalid") is None


class TestEmrLogParser:
    """测试 EmrLogParser 类"""

    def setup_method(self):
        """测试前准备"""
        self.parser = EmrLogParser()

    def test_parse_csv_doctor_sign_line(self):
        """测试解析CSV格式医生签名行"""
        line = "R001,doctor_sign,2025-05-08 10:30:00,张医生,内科,P001,入院记录"

        entry = self.parser.parse_line(line)

        assert entry is not None
        assert entry.record_id == "R001"
        assert entry.event_type == "doctor_sign"
        assert entry.timestamp == datetime(2025, 5, 8, 10, 30, 0)
        assert entry.operator == "张医生"

    def test_parse_csv_qc_sign_line(self):
        """测试解析CSV格式质控签名行"""
        line = "R001,qc_sign,2025-05-08 14:30:00,李质控,内科,P001,入院记录"

        entry = self.parser.parse_line(line)

        assert entry is not None
        assert entry.event_type == "qc_sign"
        assert entry.operator == "李质控"

    def test_parse_json_format(self):
        """测试解析JSON格式日志行"""
        line = '{"record_id":"R001","event_type":"doctor_sign","timestamp":"2025-05-08 10:30:00","operator":"张医生","department":"内科","patient_id":"P001"}'

        entry = self.parser.parse_line(line)

        assert entry is not None
        assert entry.record_id == "R001"
        assert entry.event_type == "doctor_sign"
        assert entry.timestamp == datetime(2025, 5, 8, 10, 30, 0)
        assert entry.operator == "张医生"
        assert entry.department == "内科"
        assert entry.patient_id == "P001"

    def test_parse_json_with_different_field_names(self):
        """测试解析JSON格式（不同字段名）"""
        line = '{"record_id":"R001","event_type":"qc_sign","timestamp":"2025-05-08 14:00:00","user":"李质控","dept":"内科","patient":"P001"}'

        entry = self.parser.parse_line(line)

        assert entry is not None
        assert entry.record_id == "R001"
        assert entry.event_type == "qc_sign"
        assert entry.operator == "李质控"  # user字段
        assert entry.department == "内科"  # dept字段
        assert entry.patient_id == "P001"  # patient字段

    def test_parse_json_with_extra_data(self):
        """测试解析JSON格式（含额外数据）"""
        line = '{"record_id":"R001","event_type":"doctor_sign","timestamp":"2025-05-08 10:30:00","operator":"张医生","department":"内科","patient_id":"P001","record_type":"入院记录","diagnosis":"肺炎"}'

        entry = self.parser.parse_line(line)

        assert entry is not None
        assert "record_type" in entry.extra_data
        assert entry.extra_data["record_type"] == "入院记录"
        assert "diagnosis" in entry.extra_data
        assert entry.extra_data["diagnosis"] == "肺炎"

    def test_parse_with_aliases(self):
        """测试解析各种别名"""
        aliases = [
            ("physician_sign", "doctor_sign"),
            ("attending_sign", "doctor_sign"),
            ("main_doctor_sign", "doctor_sign"),
            ("quality_sign", "qc_sign"),
            ("review_sign", "qc_sign"),
            ("audit_sign", "qc_sign"),
            ("filed", "archive"),
            ("completed", "archive"),
        ]

        for alias, expected_type in aliases:
            line = f"R001,{alias},2025-05-08 10:30:00,张医生,内科,P001"
            entry = self.parser.parse_line(line)
            assert entry is not None, f"Failed for alias: {alias}"
            assert entry.event_type == expected_type

    def test_skip_invalid_json(self):
        """测试跳过无效JSON"""
        line = '{"record_id":"R001","event_type":"invalid","timestamp":"2025-05-08 10:30:00"}'

        entry = self.parser.parse_line(line)

        assert entry is None

    def test_skip_empty_json_event_type(self):
        """测试跳过空事件类型JSON"""
        line = '{"record_id":"R001","event_type":"","timestamp":"2025-05-08 10:30:00"}'

        entry = self.parser.parse_line(line)

        assert entry is None

    def test_skip_invalid_json_timestamp(self):
        """测试跳过无效时间戳JSON"""
        line = '{"record_id":"R001","event_type":"doctor_sign","timestamp":"invalid"}'

        entry = self.parser.parse_line(line)

        assert entry is None

    def test_parse_multiple_timestamp_formats(self):
        """测试多种时间戳格式"""
        test_cases = [
            (
                "R001,doctor_sign,2025-05-08 10:30:00,张医生,内科,P001",
                datetime(2025, 5, 8, 10, 30, 0),
            ),
            (
                "R001,doctor_sign,2025/05/08 10:30:00,张医生,内科,P001",
                datetime(2025, 5, 8, 10, 30, 0),
            ),
            (
                "R001,doctor_sign,2025-05-08T10:30:00,张医生,内科,P001",
                datetime(2025, 5, 8, 10, 30, 0),
            ),
        ]

        for line, expected_time in test_cases:
            entry = self.parser.parse_line(line)
            assert entry is not None
            assert entry.timestamp == expected_time

    def test_skip_comment_line(self):
        """测试跳过注释行"""
        entry = self.parser.parse_line("# 注释行")

        assert entry is None

    def test_skip_empty_line(self):
        """测试跳过空行"""
        entry = self.parser.parse_line("")

        assert entry is None

    def test_set_department_code_map(self):
        """测试设置科室代码映射"""
        self.parser.set_department_code_map({"D01": "心内科", "D02": "神经科"})

        line = "R001,doctor_sign,2025-05-08 10:30:00,张医生,D01,P001"
        entry = self.parser.parse_line(line)

        assert entry is not None
        assert entry.department == "心内科"

    def test_set_record_type_map(self):
        """测试设置病历类型映射（CSV格式下字段在raw_fields中）"""
        self.parser.set_record_type_map({"TYPE01": "入院记录", "TYPE02": "出院记录"})

        line = "R001,doctor_sign,2025-05-08 10:30:00,张医生,内科,P001,TYPE01"
        entry = self.parser.parse_line(line)

        assert entry is not None
        # CSV格式下，额外的字段会在raw_fields中
        assert "raw_fields" in entry.extra_data
        assert "TYPE01" in entry.extra_data["raw_fields"]

    def test_normalize_event_type(self):
        """测试事件类型规范化"""
        assert self.parser._normalize_event_type("doctor_sign") == "doctor_sign"
        assert self.parser._normalize_event_type("physician_sign") == "doctor_sign"
        assert self.parser._normalize_event_type("医生签名") == "doctor_sign"
        assert self.parser._normalize_event_type("qc_sign") == "qc_sign"
        assert self.parser._normalize_event_type("quality_sign") == "qc_sign"
        assert self.parser._normalize_event_type("质控签名") == "qc_sign"
        assert self.parser._normalize_event_type("archive") == "archive"
        assert self.parser._normalize_event_type("filed") == "archive"
        assert self.parser._normalize_event_type("invalid") is None


class TestParserIntegration:
    """测试解析器集成功能"""

    def test_his_parser_with_config(self):
        """测试HIS解析器带配置"""
        config = {
            "department_code_map": {"D01": "内科", "D02": "外科"},
            "csv_delimiter": ",",
            "timestamp_formats": ["%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S"],
        }
        parser = HisLogParser(config=config)

        assert parser.department_code_map == {"D01": "内科", "D02": "外科"}
        assert parser.csv_delimiter == ","

    def test_emr_parser_with_config(self):
        """测试EMR解析器带配置"""
        config = {
            "department_code_map": {"D01": "内科"},
            "record_type_map": {"TYPE1": "入院记录"},
            "csv_delimiter": ",",
        }
        parser = EmrLogParser(config=config)

        assert parser.department_code_map == {"D01": "内科"}
        assert parser.record_type_map == {"TYPE1": "入院记录"}

    def test_timestamp_parsing_edge_cases(self):
        """测试时间戳解析边界情况"""
        parser = HisLogParser()

        # 空时间戳
        assert parser.parse_timestamp("") is None

        # 无效格式
        assert parser.parse_timestamp("not-a-date") is None

        # 有效格式
        result = parser.parse_timestamp("2025-05-08 10:30:00")
        assert result == datetime(2025, 5, 8, 10, 30, 0)

        result = parser.parse_timestamp("2025/05/08 10:30")
        assert result == datetime(2025, 5, 8, 10, 30, 0)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
