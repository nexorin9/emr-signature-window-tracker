"""
导出器模块单元测试
"""

import csv
import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from models import MedicalRecord, Statistics, WindowAnalysis, RiskLevel, SignatureStatus
from exporters import CSVExporter, JSONExporter


@pytest.fixture
def sample_records():
    """创建示例病历记录"""
    records = []
    base_time = datetime(2025, 5, 1, 8, 0, 0)

    # 正常记录
    records.append(
        MedicalRecord(
            record_id="R001",
            patient_id="P001",
            patient_name="张三",
            record_type="入院记录",
            department="心内科",
            attending_doctor="李医生",
            qc_inspector="王质控",
            doctor_sign_time=base_time,
            qc_sign_time=base_time + timedelta(hours=2),
            current_status=SignatureStatus.QC_SIGNED,
        )
    )

    # 医生已签，质控未签（高风险）
    records.append(
        MedicalRecord(
            record_id="R002",
            patient_id="P002",
            patient_name="李四",
            record_type="病程记录",
            department="呼吸科",
            attending_doctor="赵医生",
            qc_inspector="王质控",
            doctor_sign_time=base_time - timedelta(hours=48),
            qc_sign_time=None,
            current_status=SignatureStatus.DOCTOR_SIGNED,
        )
    )

    # 待签名
    records.append(
        MedicalRecord(
            record_id="R003",
            patient_id="P003",
            patient_name="王五",
            record_type="出院记录",
            department="消化科",
            attending_doctor="孙医生",
            qc_inspector=None,
            doctor_sign_time=None,
            qc_sign_time=None,
            current_status=SignatureStatus.PENDING,
        )
    )

    return records


@pytest.fixture
def sample_analyses(sample_records):
    """创建示例分析结果"""
    analyses = []

    analyses.append(
        WindowAnalysis(
            record=sample_records[0], window_duration=2.0, risk_level=RiskLevel.LOW
        )
    )

    analyses.append(
        WindowAnalysis(
            record=sample_records[1],
            window_duration=52.0,
            risk_level=RiskLevel.CRITICAL,
            notes="超时严重",
        )
    )

    return analyses


@pytest.fixture
def sample_statistics(sample_records):
    """创建示例统计数据"""
    stats = Statistics()
    stats.total_records = len(sample_records)
    stats.pending_count = 1
    stats.doctor_signed_count = 1
    stats.qc_signed_count = 1
    stats.archived_count = 0
    stats.avg_window_duration = 27.0
    stats.max_window_duration = 52.0
    stats.min_window_duration = 2.0
    stats.high_risk_count = 1
    stats.department_stats = {
        "心内科": {"count": 1, "avg_duration": 2.0, "high_risk_count": 0},
        "呼吸科": {"count": 1, "avg_duration": 52.0, "high_risk_count": 1},
        "消化科": {"count": 1, "avg_duration": 0.0, "high_risk_count": 0},
    }
    stats.doctor_stats = {
        "李医生": {
            "department": "心内科",
            "count": 1,
            "avg_duration": 2.0,
            "high_risk_count": 0,
        },
        "赵医生": {
            "department": "呼吸科",
            "count": 1,
            "avg_duration": 52.0,
            "high_risk_count": 1,
        },
    }
    stats.record_type_stats = {
        "入院记录": {"count": 1, "avg_duration": 2.0, "high_risk_count": 0},
        "病程记录": {"count": 1, "avg_duration": 52.0, "high_risk_count": 1},
    }
    stats.time_distribution = {"08:00-12:00": 2, "12:00-18:00": 1}
    return stats


class TestCSVExporter:
    """CSV导出器测试"""

    def test_init(self):
        """测试初始化"""
        exporter = CSVExporter()
        assert exporter.output_dir == Path("output")

        exporter = CSVExporter(output_dir="/tmp/exports")
        assert exporter.output_dir == Path("/tmp/exports")

    def test_export_risk_records(self, sample_analyses, tmp_path):
        """测试导出漏签风险记录"""
        exporter = CSVExporter(output_dir=str(tmp_path))
        output_path = exporter.export_risk_records(sample_analyses)

        assert Path(output_path).exists()

        with open(output_path, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        assert len(rows) == 2
        assert rows[0]["record_id"] == "R001"
        assert rows[0]["risk_level"] == "低"
        assert rows[1]["record_id"] == "R002"
        assert rows[1]["risk_level"] == "危急"

    def test_export_statistics(self, sample_statistics, tmp_path):
        """测试导出统计数据"""
        exporter = CSVExporter(output_dir=str(tmp_path))
        output_path = exporter.export_statistics(sample_statistics)

        assert Path(output_path).exists()

        with open(output_path, "r", encoding="utf-8-sig") as f:
            content = f.read()

        assert "总病历数" in content
        assert "3" in content
        assert "心内科" in content

    def test_export_records(self, sample_records, tmp_path):
        """测试导出病历记录"""
        exporter = CSVExporter(output_dir=str(tmp_path))
        output_path = exporter.export_records(sample_records)

        assert Path(output_path).exists()

        with open(output_path, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        assert len(rows) == 3
        assert rows[0]["record_id"] == "R001"

    def test_custom_output_path(self, sample_analyses, tmp_path):
        """测试自定义输出路径"""
        exporter = CSVExporter(output_dir=str(tmp_path))
        custom_path = tmp_path / "custom" / "risk.csv"
        output_path = exporter.export_risk_records(sample_analyses, str(custom_path))

        assert output_path == str(custom_path)
        assert Path(output_path).exists()


class TestJSONExporter:
    """JSON导出器测试"""

    def test_init(self):
        """测试初始化"""
        exporter = JSONExporter()
        assert exporter.output_dir == Path("output")

        exporter = JSONExporter(output_dir="/tmp/exports")
        assert exporter.output_dir == Path("/tmp/exports")

    def test_export_full_analysis(
        self, sample_records, sample_analyses, sample_statistics, tmp_path
    ):
        """测试导出完整分析结果"""
        exporter = JSONExporter(output_dir=str(tmp_path))
        output_path = exporter.export_full_analysis(
            sample_records, sample_analyses, sample_statistics
        )

        assert Path(output_path).exists()

        with open(output_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        assert "export_time" in data
        assert data["summary"]["total_records"] == 3
        assert len(data["risk_records"]) == 2
        assert len(data["records"]) == 3

    def test_export_analyses(self, sample_analyses, tmp_path):
        """测试导出分析结果"""
        exporter = JSONExporter(output_dir=str(tmp_path))
        output_path = exporter.export_analyses(sample_analyses)

        assert Path(output_path).exists()

        with open(output_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        assert data["total_count"] == 2
        assert len(data["analyses"]) == 2
        assert data["analyses"][0]["risk_level"] == "低"

    def test_export_records(self, sample_records, tmp_path):
        """测试导出病历记录"""
        exporter = JSONExporter(output_dir=str(tmp_path))
        output_path = exporter.export_records(sample_records)

        assert Path(output_path).exists()

        with open(output_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        assert data["total_count"] == 3
        assert len(data["records"]) == 3
        assert data["records"][0]["record_id"] == "R001"

    def test_export_statistics(self, sample_statistics, tmp_path):
        """测试导出统计数据"""
        exporter = JSONExporter(output_dir=str(tmp_path))
        output_path = exporter.export_statistics(sample_statistics)

        assert Path(output_path).exists()

        with open(output_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        assert "export_time" in data
        assert data["statistics"]["total_records"] == 3
        assert data["statistics"]["high_risk_count"] == 1

    def test_custom_output_path(self, sample_analyses, tmp_path):
        """测试自定义输出路径"""
        exporter = JSONExporter(output_dir=str(tmp_path))
        custom_path = tmp_path / "custom" / "analysis.json"
        output_path = exporter.export_analyses(sample_analyses, str(custom_path))

        assert output_path == str(custom_path)
        assert Path(output_path).exists()

    def test_datetime_formatting(self, sample_records, tmp_path):
        """测试日期时间格式化"""
        exporter = JSONExporter(output_dir=str(tmp_path))
        output_path = exporter.export_records(sample_records)

        with open(output_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        # 检查日期时间格式
        for record in data["records"]:
            if record["doctor_sign_time"]:
                assert (
                    "T" in record["doctor_sign_time"]
                    or " " in record["doctor_sign_time"]
                )


class TestExportIntegration:
    """导出集成测试"""

    def test_csv_and_json_produce_same_data(
        self, sample_records, sample_analyses, sample_statistics, tmp_path
    ):
        """测试CSV和JSON导出数据一致性"""
        csv_exporter = CSVExporter(output_dir=str(tmp_path / "csv"))
        json_exporter = JSONExporter(output_dir=str(tmp_path / "json"))

        # 导出到CSV
        csv_risk_path = csv_exporter.export_risk_records(sample_analyses)
        csv_stats_path = csv_exporter.export_statistics(sample_statistics)

        # 导出到JSON
        json_path = json_exporter.export_full_analysis(
            sample_records, sample_analyses, sample_statistics
        )

        # 验证文件存在
        assert Path(csv_risk_path).exists()
        assert Path(csv_stats_path).exists()
        assert Path(json_path).exists()

        # 验证JSON数据
        with open(json_path, "r", encoding="utf-8") as f:
            json_data = json.load(f)

        assert json_data["summary"]["total_records"] == 3
        assert len(json_data["risk_records"]) == 2
