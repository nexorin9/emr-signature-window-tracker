"""
analytics 模块单元测试
"""

import pytest
from datetime import datetime, timedelta

from models import MedicalRecord, SignatureStatus, RiskLevel, WindowAnalysis
from analytics import WindowAnalytics


def create_test_record(
    record_id: str,
    status: SignatureStatus,
    doctor_sign_hours_ago: float = None,
    department: str = "内科",
    doctor: str = "张三",
    record_type: str = "入院记录",
) -> MedicalRecord:
    """创建测试用病历记录"""
    now = datetime.now()
    doctor_sign_time = None
    qc_sign_time = None

    if doctor_sign_hours_ago is not None:
        doctor_sign_time = now - timedelta(hours=doctor_sign_hours_ago)

    if status in (SignatureStatus.QC_SIGNED, SignatureStatus.ARCHIVED):
        qc_sign_time = doctor_sign_time + timedelta(hours=1)

    record = MedicalRecord(
        record_id=record_id,
        patient_id=f"P{record_id}",
        patient_name=f"患者{record_id}",
        record_type=record_type,
        department=department,
        attending_doctor=doctor,
        qc_inspector="质控师李四",
        doctor_sign_time=doctor_sign_time,
        qc_sign_time=qc_sign_time,
        archive_time=now if status == SignatureStatus.ARCHIVED else None,
        current_status=status,
        created_at=now - timedelta(days=1),
    )
    return record


def create_test_analysis(
    record: MedicalRecord, risk_level: RiskLevel
) -> WindowAnalysis:
    """创建测试用窗口分析结果"""
    window_duration = record.get_window_duration() or 0.0
    return WindowAnalysis(
        record=record,
        window_duration=window_duration,
        risk_level=risk_level,
        risk_factors=(
            ["医生已签，质控未签"]
            if record.current_status == SignatureStatus.DOCTOR_SIGNED
            else []
        ),
        suggestions=["请立即联系质控师进行签章"],
    )


class TestWindowAnalytics:
    """WindowAnalytics 单元测试"""

    def setup_method(self):
        """每个测试方法前初始化"""
        self.analytics = WindowAnalytics()

    def test_set_records(self):
        """测试设置病历记录"""
        records = [
            create_test_record("R001", SignatureStatus.PENDING),
            create_test_record(
                "R002", SignatureStatus.DOCTOR_SIGNED, doctor_sign_hours_ago=5
            ),
        ]
        self.analytics.set_records(records)
        assert len(self.analytics.records) == 2

    def test_set_analyses(self):
        """测试设置分析结果"""
        record = create_test_record(
            "R001", SignatureStatus.DOCTOR_SIGNED, doctor_sign_hours_ago=5
        )
        analysis = create_test_analysis(record, RiskLevel.MEDIUM)
        self.analytics.set_analyses([analysis])
        assert len(self.analytics.analyses) == 1

    def test_calculate_statistics_empty(self):
        """测试空数据统计"""
        stats = self.analytics.calculate_statistics()
        assert stats.total_records == 0
        assert stats.pending_count == 0

    def test_calculate_statistics_basic(self):
        """测试基本统计"""
        records = [
            create_test_record("R001", SignatureStatus.PENDING),
            create_test_record(
                "R002", SignatureStatus.DOCTOR_SIGNED, doctor_sign_hours_ago=5
            ),
            create_test_record(
                "R003", SignatureStatus.QC_SIGNED, doctor_sign_hours_ago=5
            ),
            create_test_record(
                "R004", SignatureStatus.ARCHIVED, doctor_sign_hours_ago=5
            ),
        ]
        self.analytics.set_records(records)
        stats = self.analytics.calculate_statistics()

        assert stats.total_records == 4
        # PENDING: R001 only (no doctor_sign_time)
        assert stats.pending_count == 1
        # doctor_signed: R002, R003, R004 all have doctor_sign_time
        assert stats.doctor_signed_count == 3
        # qc_signed: R003, R004 have qc_sign_time (R002 does not)
        assert stats.qc_signed_count == 2
        # archived: R004 only
        assert stats.archived_count == 1

    def test_calculate_window_duration_stats(self):
        """测试窗口时长统计"""
        records = [
            create_test_record(
                "R001", SignatureStatus.DOCTOR_SIGNED, doctor_sign_hours_ago=3
            ),
            create_test_record(
                "R002", SignatureStatus.DOCTOR_SIGNED, doctor_sign_hours_ago=5
            ),
            create_test_record(
                "R003", SignatureStatus.DOCTOR_SIGNED, doctor_sign_hours_ago=7
            ),
        ]
        self.analytics.set_records(records)
        stats = self.analytics.calculate_statistics()

        assert stats.avg_window_duration > 0
        assert stats.max_window_duration > stats.min_window_duration

    def test_department_stats(self):
        """测试科室统计"""
        records = [
            create_test_record(
                "R001",
                SignatureStatus.DOCTOR_SIGNED,
                doctor_sign_hours_ago=5,
                department="内科",
            ),
            create_test_record(
                "R002",
                SignatureStatus.DOCTOR_SIGNED,
                doctor_sign_hours_ago=6,
                department="外科",
            ),
            create_test_record(
                "R003",
                SignatureStatus.DOCTOR_SIGNED,
                doctor_sign_hours_ago=7,
                department="内科",
            ),
        ]
        self.analytics.set_records(records)
        stats = self.analytics.calculate_statistics()

        assert "内科" in stats.department_stats
        assert "外科" in stats.department_stats
        assert stats.department_stats["内科"]["total"] == 2
        assert stats.department_stats["外科"]["total"] == 1

    def test_doctor_stats(self):
        """测试医生统计"""
        records = [
            create_test_record(
                "R001",
                SignatureStatus.DOCTOR_SIGNED,
                doctor_sign_hours_ago=5,
                doctor="张三",
            ),
            create_test_record(
                "R002",
                SignatureStatus.DOCTOR_SIGNED,
                doctor_sign_hours_ago=6,
                doctor="李四",
            ),
            create_test_record(
                "R003",
                SignatureStatus.DOCTOR_SIGNED,
                doctor_sign_hours_ago=7,
                doctor="张三",
            ),
        ]
        self.analytics.set_records(records)
        stats = self.analytics.calculate_statistics()

        assert "张三" in stats.doctor_stats
        assert "李四" in stats.doctor_stats
        assert stats.doctor_stats["张三"]["total"] == 2
        assert stats.doctor_stats["李四"]["total"] == 1

    def test_record_type_stats(self):
        """测试病历类型统计"""
        records = [
            create_test_record(
                "R001",
                SignatureStatus.DOCTOR_SIGNED,
                doctor_sign_hours_ago=5,
                record_type="入院记录",
            ),
            create_test_record(
                "R002",
                SignatureStatus.DOCTOR_SIGNED,
                doctor_sign_hours_ago=6,
                record_type="病程记录",
            ),
            create_test_record(
                "R003",
                SignatureStatus.DOCTOR_SIGNED,
                doctor_sign_hours_ago=7,
                record_type="入院记录",
            ),
        ]
        self.analytics.set_records(records)
        stats = self.analytics.calculate_statistics()

        assert "入院记录" in stats.record_type_stats
        assert "病程记录" in stats.record_type_stats
        assert stats.record_type_stats["入院记录"]["total"] == 2

    def test_high_risk_count_from_analyses(self):
        """测试高风险统计（来自分析结果）"""
        records = [
            create_test_record(
                "R001", SignatureStatus.DOCTOR_SIGNED, doctor_sign_hours_ago=5
            ),
            create_test_record(
                "R002", SignatureStatus.DOCTOR_SIGNED, doctor_sign_hours_ago=30
            ),
        ]
        analyses = [
            create_test_analysis(records[0], RiskLevel.MEDIUM),
            create_test_analysis(records[1], RiskLevel.CRITICAL),
        ]
        self.analytics.set_records(records)
        self.analytics.set_analyses(analyses)
        stats = self.analytics.calculate_statistics()

        assert stats.high_risk_count == 1

    def test_get_high_risk_records(self):
        """测试获取高风险分析结果"""
        records = [
            create_test_record(
                "R001", SignatureStatus.DOCTOR_SIGNED, doctor_sign_hours_ago=5
            ),
            create_test_record(
                "R002", SignatureStatus.DOCTOR_SIGNED, doctor_sign_hours_ago=30
            ),
            create_test_record(
                "R003", SignatureStatus.DOCTOR_SIGNED, doctor_sign_hours_ago=10
            ),
        ]
        analyses = [
            create_test_analysis(records[0], RiskLevel.LOW),
            create_test_analysis(records[1], RiskLevel.CRITICAL),
            create_test_analysis(records[2], RiskLevel.HIGH),
        ]
        self.analytics.set_analyses(analyses)

        high_risk = self.analytics.get_high_risk_records(RiskLevel.HIGH)
        assert len(high_risk) == 2

        critical_only = self.analytics.get_high_risk_records(RiskLevel.CRITICAL)
        assert len(critical_only) == 1

    def test_get_doctor_leaderboard(self):
        """测试医生排行榜"""
        records = [
            create_test_record(
                "R001",
                SignatureStatus.DOCTOR_SIGNED,
                doctor_sign_hours_ago=30,
                doctor="张三",
            ),
            create_test_record(
                "R002",
                SignatureStatus.DOCTOR_SIGNED,
                doctor_sign_hours_ago=30,
                doctor="张三",
            ),
            create_test_record(
                "R003",
                SignatureStatus.DOCTOR_SIGNED,
                doctor_sign_hours_ago=30,
                doctor="李四",
            ),
        ]
        analyses = [
            create_test_analysis(records[0], RiskLevel.HIGH),
            create_test_analysis(records[1], RiskLevel.CRITICAL),
            create_test_analysis(records[2], RiskLevel.MEDIUM),
        ]
        self.analytics.set_analyses(analyses)

        leaderboard = self.analytics.get_doctor_leaderboard(sort_by="high_risk")
        assert leaderboard[0][0] == "张三"
        assert leaderboard[0][1] == 2

    def test_get_department_leaderboard(self):
        """测试科室排行榜"""
        records = [
            create_test_record(
                "R001",
                SignatureStatus.DOCTOR_SIGNED,
                doctor_sign_hours_ago=30,
                department="内科",
            ),
            create_test_record(
                "R002",
                SignatureStatus.DOCTOR_SIGNED,
                doctor_sign_hours_ago=30,
                department="内科",
            ),
            create_test_record(
                "R003",
                SignatureStatus.DOCTOR_SIGNED,
                doctor_sign_hours_ago=30,
                department="外科",
            ),
        ]
        analyses = [
            create_test_analysis(records[0], RiskLevel.HIGH),
            create_test_analysis(records[1], RiskLevel.CRITICAL),
            create_test_analysis(records[2], RiskLevel.LOW),
        ]
        self.analytics.set_analyses(analyses)

        leaderboard = self.analytics.get_department_leaderboard()
        assert leaderboard[0][0] == "内科"
        assert leaderboard[0][1] == 2

    def test_get_peak_hours(self):
        """测试高发时段分析"""
        now = datetime.now()
        records = [
            create_test_record(
                "R001", SignatureStatus.DOCTOR_SIGNED, doctor_sign_hours_ago=2
            ),
            create_test_record(
                "R002", SignatureStatus.DOCTOR_SIGNED, doctor_sign_hours_ago=26
            ),
            create_test_record(
                "R003", SignatureStatus.DOCTOR_SIGNED, doctor_sign_hours_ago=50
            ),
        ]
        # 手动设置签名时间到特定小时
        records[0].doctor_sign_time = now.replace(hour=9, minute=0, second=0)
        records[1].doctor_sign_time = now.replace(hour=14, minute=0, second=0)
        records[2].doctor_sign_time = now.replace(hour=9, minute=0, second=0)

        analyses = [
            create_test_analysis(records[0], RiskLevel.HIGH),
            create_test_analysis(records[1], RiskLevel.CRITICAL),
            create_test_analysis(records[2], RiskLevel.HIGH),
        ]
        self.analytics.set_analyses(analyses)

        peak_hours = self.analytics.get_peak_hours()
        assert len(peak_hours) >= 1
        # 9点的风险记录最多
        assert peak_hours[0][0] in ["09:00", "14:00"]

    def test_get_status_distribution(self):
        """测试状态分布"""
        records = [
            create_test_record("R001", SignatureStatus.PENDING),
            create_test_record(
                "R002", SignatureStatus.DOCTOR_SIGNED, doctor_sign_hours_ago=5
            ),
            create_test_record(
                "R003", SignatureStatus.QC_SIGNED, doctor_sign_hours_ago=5
            ),
            create_test_record(
                "R004", SignatureStatus.ARCHIVED, doctor_sign_hours_ago=5
            ),
        ]
        self.analytics.set_records(records)

        dist = self.analytics.get_status_distribution()
        assert dist["pending"] == 1
        assert dist["doctor_signed"] == 1
        assert dist["qc_signed"] == 1
        assert dist["archived"] == 1

    def test_calculate_trend(self):
        """测试趋势分析"""
        now = datetime.now()
        records = [
            create_test_record(
                "R001", SignatureStatus.DOCTOR_SIGNED, doctor_sign_hours_ago=5
            ),
            create_test_record(
                "R002", SignatureStatus.DOCTOR_SIGNED, doctor_sign_hours_ago=5
            ),
        ]
        records[0].created_at = now - timedelta(days=1)
        records[1].created_at = now - timedelta(days=2)

        trend = self.analytics.calculate_trend(records)
        assert len(trend) >= 1

    def test_get_record_type_distribution(self):
        """测试病历类型分布"""
        records = [
            create_test_record("R001", SignatureStatus.PENDING, record_type="入院记录"),
            create_test_record("R002", SignatureStatus.PENDING, record_type="病程记录"),
            create_test_record("R003", SignatureStatus.PENDING, record_type="入院记录"),
        ]
        self.analytics.set_records(records)

        dist = self.analytics.get_record_type_distribution()
        assert dist["入院记录"] == 2
        assert dist["病程记录"] == 1


class TestWindowAnalyticsEdgeCases:
    """边界情况测试"""

    def setup_method(self):
        """每个测试方法前初始化"""
        self.analytics = WindowAnalytics()

    def test_empty_records_calculate(self):
        """测试空记录列表时的统计"""
        self.analytics.set_records([])
        stats = self.analytics.calculate_statistics()
        assert stats.total_records == 0
        assert stats.avg_window_duration == 0.0

    def test_records_without_window_duration(self):
        """测试没有窗口时长的记录（医生未签）"""
        records = [
            create_test_record("R001", SignatureStatus.PENDING),
            create_test_record("R002", SignatureStatus.PENDING),
        ]
        self.analytics.set_records(records)
        stats = self.analytics.calculate_statistics()

        # 待签状态不应该有时长
        assert stats.avg_window_duration == 0.0

    def test_very_large_window_duration(self):
        """测试超大窗口时长"""
        # 模拟超过72小时的情况
        record = create_test_record(
            "R001", SignatureStatus.DOCTOR_SIGNED, doctor_sign_hours_ago=100
        )
        self.analytics.set_records([record])
        stats = self.analytics.calculate_statistics()

        assert stats.max_window_duration >= 100

    def test_special_characters_in_data(self):
        """测试特殊字符数据"""
        records = [
            create_test_record("R001", SignatureStatus.PENDING, department="内科/急诊"),
            create_test_record("R002", SignatureStatus.PENDING, doctor="张&王"),
        ]
        self.analytics.set_records(records)
        stats = self.analytics.calculate_statistics()

        assert stats.department_stats.get("内科/急诊", {}).get("total", 0) == 1
        assert stats.doctor_stats.get("张&王", {}).get("total", 0) == 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
