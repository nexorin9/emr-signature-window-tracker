"""
可视化组件单元测试
测试热力图、排行榜、时间分布生成器
"""

import pytest
from datetime import datetime, timedelta
from collections import defaultdict

from models import MedicalRecord, WindowAnalysis, RiskLevel, SignatureStatus
from visualizations.risk_heatmap import RiskHeatmapGenerator
from visualizations.doctor_ranking import DoctorRankingGenerator
from visualizations.time_distribution import TimeDistributionGenerator


@pytest.fixture
def sample_medical_records():
    """创建示例病历记录"""
    records = []
    base_time = datetime(2025, 5, 1, 10, 0, 0)

    # 创建不同科室的记录
    for i, dept in enumerate(["内科", "外科", "儿科"]):
        for j in range(5):
            record = MedicalRecord(
                record_id=f"REC{i*5+j}",
                patient_id=f"P{i*5+j}",
                patient_name=f"患者{i*5+j}",
                record_type="入院记录",
                department=dept,
                attending_doctor=f"医生{i+1}",
                doctor_sign_time=base_time + timedelta(hours=i + j),
                qc_sign_time=(
                    base_time + timedelta(hours=i + j + 2) if i % 2 == 0 else None
                ),
                current_status=(
                    SignatureStatus.DOCTOR_SIGNED
                    if i % 2 == 0
                    else SignatureStatus.QC_SIGNED
                ),
            )
            records.append(record)

    return records


@pytest.fixture
def sample_analyses(sample_medical_records):
    """创建示例窗口分析结果"""
    analyses = []
    for i, record in enumerate(sample_medical_records):
        risk_level = RiskLevel.HIGH if i % 3 == 0 else RiskLevel.MEDIUM
        analysis = WindowAnalysis(
            record=record, window_duration=4.0 + i, risk_level=risk_level
        )
        analyses.append(analysis)
    return analyses


class TestRiskHeatmapGenerator:
    """测试科室漏签热力图生成器"""

    def test_init(self):
        """测试初始化"""
        generator = RiskHeatmapGenerator()
        assert generator.data == []

    def test_generate_department_recordtype_matrix(self):
        """测试科室-病历类型矩阵生成"""
        generator = RiskHeatmapGenerator()
        department_stats = {
            "内科": {"total": 10, "pending": 2},
            "外科": {"total": 8, "pending": 1},
        }
        record_type_stats = {"入院记录": {"total": 10}, "病程记录": {"total": 8}}

        result = generator.generate_department_recordtype_matrix(
            department_stats, record_type_stats
        )

        assert "departments" in result
        assert "record_types" in result
        assert "matrix" in result
        assert len(result["departments"]) == 2
        assert len(result["record_types"]) == 2

    def test_generate_department_risk_matrix(self, sample_analyses):
        """测试科室-风险等级矩阵生成"""
        generator = RiskHeatmapGenerator()
        result = generator.generate_department_risk_matrix(sample_analyses)

        assert "departments" in result
        assert "risk_levels" in result
        assert "matrix" in result
        assert result["risk_levels"] == ["低", "中", "高", "危急"]

    def test_generate_time_risk_heatmap(self, sample_analyses):
        """测试时段-风险等级热力图生成"""
        generator = RiskHeatmapGenerator()
        result = generator.generate_time_risk_heatmap(sample_analyses)

        assert "time_slots" in result
        assert "risk_levels" in result
        assert "matrix" in result
        assert len(result["time_slots"]) == 24

    def test_generate_department_summary(self):
        """测试科室汇总数据生成"""
        generator = RiskHeatmapGenerator()
        department_stats = {
            "内科": {"total": 10, "pending": 2, "high_risk": 3},
            "外科": {"total": 8, "pending": 1, "high_risk": 5},
        }

        result = generator.generate_department_summary(department_stats)

        assert len(result) == 2
        assert result[0]["department"] == "外科"  # 高风险数量降序
        assert result[0]["high_risk"] == 5
        assert result[0]["risk_rate"] == 62.5


class TestDoctorRankingGenerator:
    """测试医生漏签排行榜生成器"""

    def test_init(self):
        """测试初始化"""
        generator = DoctorRankingGenerator()
        assert generator.data == []

    def test_generate_risk_ranking(self, sample_analyses):
        """测试高风险排行榜生成"""
        generator = DoctorRankingGenerator()
        result = generator.generate_risk_ranking(sample_analyses, limit=5)

        assert "labels" in result
        assert "values" in result
        assert "title" in result
        assert len(result["labels"]) <= 5

    def test_generate_pending_ranking(self):
        """测试待签名排行榜生成"""
        generator = DoctorRankingGenerator()
        doctor_stats = {
            "医生A": {"pending": 5, "total": 10},
            "医生B": {"pending": 8, "total": 12},
            "医生C": {"pending": 3, "total": 8},
        }

        result = generator.generate_pending_ranking(doctor_stats, limit=3)

        assert len(result["labels"]) == 3
        assert result["labels"][0] == "医生B"  # 待签名最多

    def test_generate_risk_rate_ranking(self, sample_analyses):
        """测试漏签率排行榜生成"""
        generator = DoctorRankingGenerator()
        doctor_stats = {
            "医生0": {"total": 5, "pending": 1},
            "医生1": {"total": 3, "pending": 1},
            "医生2": {"total": 2, "pending": 1},
        }

        result = generator.generate_risk_rate_ranking(doctor_stats, sample_analyses)

        assert "labels" in result
        assert "values" in result
        assert "extra_data" in result

    def test_generate_doctor_detail_table(self, sample_analyses):
        """测试医生详细数据表生成"""
        generator = DoctorRankingGenerator()
        doctor_stats = {
            "医生0": {
                "total": 5,
                "pending": 1,
                "doctor_signed": 2,
                "qc_signed": 1,
                "archived": 1,
            },
            "医生1": {
                "total": 3,
                "pending": 0,
                "doctor_signed": 1,
                "qc_signed": 1,
                "archived": 1,
            },
        }

        result = generator.generate_doctor_detail_table(doctor_stats, sample_analyses)

        assert len(result) == 2
        assert "doctor" in result[0]
        assert "total" in result[0]
        assert "risk_rate" in result[0]


class TestTimeDistributionGenerator:
    """测试时间分布图生成器"""

    def test_init(self):
        """测试初始化"""
        generator = TimeDistributionGenerator()
        assert generator.data == []

    def test_generate_hourly_distribution(self, sample_analyses):
        """测试24小时分布生成"""
        generator = TimeDistributionGenerator()
        result = generator.generate_hourly_distribution(sample_analyses)

        assert len(result["labels"]) == 24
        assert len(result["values"]) == 24
        assert "title" in result

    def test_generate_hourly_distribution_with_risk_levels(self, sample_analyses):
        """测试带风险等级的24小时分布"""
        generator = TimeDistributionGenerator()
        result = generator.generate_hourly_distribution(
            sample_analyses, include_risk_levels=True
        )

        assert "values_低" in result
        assert "values_中" in result
        assert "values_高" in result
        assert "values_危急" in result

    def test_generate_weekly_distribution(self, sample_analyses):
        """测试星期分布生成"""
        generator = TimeDistributionGenerator()
        result = generator.generate_weekly_distribution(sample_analyses)

        assert len(result["labels"]) == 7
        assert result["labels"] == [
            "周一",
            "周二",
            "周三",
            "周四",
            "周五",
            "周六",
            "周日",
        ]

    def test_generate_daily_trend(self, sample_analyses):
        """测试日趋势生成"""
        generator = TimeDistributionGenerator()
        result = generator.generate_daily_trend(sample_analyses, days=7)

        assert len(result["labels"]) == 7
        assert len(result["values"]) == 7
        assert "title" in result

    def test_generate_peak_hours(self, sample_analyses):
        """测试高峰时段生成"""
        generator = TimeDistributionGenerator()
        result = generator.generate_peak_hours(sample_analyses, top_n=3)

        assert len(result) <= 3
        if result:
            assert "rank" in result[0]
            assert "hour" in result[0]
            assert "count" in result[0]

    def test_generate_time_distribution_summary(self, sample_analyses):
        """测试时间分布汇总生成"""
        generator = TimeDistributionGenerator()
        result = generator.generate_time_distribution_summary(sample_analyses)

        assert "total_count" in result
        assert "average_per_hour" in result
        assert "peak_hour" in result
        assert "peak_count" in result
        assert "peak_hours_detail" in result
        assert "hourly_data" in result


class TestVisualizationIntegration:
    """可视化组件集成测试"""

    def test_full_visualization_pipeline(self, sample_analyses, sample_medical_records):
        """测试完整可视化流程"""
        # 模拟统计数据
        department_stats = defaultdict(
            lambda: {"total": 0, "pending": 0, "high_risk": 0}
        )
        for record in sample_medical_records:
            department_stats[record.department]["total"] += 1
            if record.current_status == SignatureStatus.PENDING:
                department_stats[record.department]["pending"] += 1

        doctor_stats = defaultdict(lambda: {"total": 0, "pending": 0})
        for record in sample_medical_records:
            doctor_stats[record.attending_doctor]["total"] += 1
            if record.current_status == SignatureStatus.PENDING:
                doctor_stats[record.attending_doctor]["pending"] += 1

        # 生成各类可视化数据
        heatmap_gen = RiskHeatmapGenerator()
        heatmap_data = heatmap_gen.generate_department_risk_matrix(sample_analyses)

        ranking_gen = DoctorRankingGenerator()
        ranking_data = ranking_gen.generate_risk_ranking(sample_analyses)

        time_gen = TimeDistributionGenerator()
        time_data = time_gen.generate_hourly_distribution(sample_analyses)

        # 验证数据完整性
        assert heatmap_data is not None
        assert ranking_data is not None
        assert time_data is not None
        assert len(heatmap_data["matrix"]) > 0
        assert len(ranking_data["labels"]) > 0
        assert len(time_data["labels"]) == 24
