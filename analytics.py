"""
数据分析模块
实现窗口期数据分析：统计各科室/医生/病历类型的漏签频次
计算平均窗口时长、分析高峰期分布
"""

from datetime import datetime
from typing import List, Dict, Tuple
from collections import defaultdict

from models import MedicalRecord, SignatureStatus, RiskLevel, WindowAnalysis, Statistics


class WindowAnalytics:
    """
    窗口期数据分析引擎

    功能：
    - 统计各科室/医生/病历类型的漏签频次
    - 计算平均窗口时长
    - 分析高峰期分布
    - 生成统计数据结构供报告生成器使用
    """

    def __init__(self):
        """初始化分析引擎"""
        self.records: List[MedicalRecord] = []
        self.analyses: List[WindowAnalysis] = []

    def set_records(self, records: List[MedicalRecord]) -> None:
        """
        设置待分析的病历记录列表

        Args:
            records: 病历记录列表
        """
        self.records = records

    def set_analyses(self, analyses: List[WindowAnalysis]) -> None:
        """
        设置窗口分析结果列表

        Args:
            analyses: 窗口分析结果列表
        """
        self.analyses = analyses

    def calculate_statistics(self) -> Statistics:
        """
        计算统计数据

        Returns:
            统计数据对象
        """
        stats = Statistics()

        if not self.records:
            return stats

        stats.total_records = len(self.records)

        # 按状态统计（注意：doctor_signed 和 qc_signed 不互斥，可同时统计）
        for record in self.records:
            # 医生已签：只要有 doctor_sign_time 就计数
            if record.doctor_sign_time is not None:
                stats.doctor_signed_count += 1
            # 质控已签：只要有 qc_sign_time 就计数
            if record.qc_sign_time is not None:
                stats.qc_signed_count += 1
            # 待签：既没有医生签名也没有质控签名
            if record.doctor_sign_time is None and record.qc_sign_time is None:
                stats.pending_count += 1
            # 归档完成
            if record.archive_time is not None:
                stats.archived_count += 1

        # 计算窗口时长统计
        durations = [
            r.get_window_duration()
            for r in self.records
            if r.get_window_duration() is not None
        ]
        if durations:
            stats.avg_window_duration = round(sum(durations) / len(durations), 2)
            stats.max_window_duration = round(max(durations), 2)
            stats.min_window_duration = round(min(durations), 2)

        # 科室统计
        stats.department_stats = self._calculate_department_stats()

        # 医生统计
        stats.doctor_stats = self._calculate_doctor_stats()

        # 病历类型统计
        stats.record_type_stats = self._calculate_record_type_stats()

        # 时间分布统计
        stats.time_distribution = self._calculate_time_distribution()

        # 高风险统计（来自 analyses）
        if self.analyses:
            stats.high_risk_count = sum(
                1
                for a in self.analyses
                if a.risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL)
            )

        return stats

    def _calculate_department_stats(self) -> Dict[str, Dict[str, int]]:
        """
        计算科室统计

        Returns:
            科室统计数据字典
        """
        dept_stats = defaultdict(
            lambda: {
                "total": 0,
                "pending": 0,
                "doctor_signed": 0,
                "qc_signed": 0,
                "archived": 0,
                "high_risk": 0,
            }
        )

        for record in self.records:
            dept = record.department
            dept_stats[dept]["total"] += 1

            if record.current_status == SignatureStatus.PENDING:
                dept_stats[dept]["pending"] += 1
            elif record.current_status == SignatureStatus.DOCTOR_SIGNED:
                dept_stats[dept]["doctor_signed"] += 1
            elif record.current_status == SignatureStatus.QC_SIGNED:
                dept_stats[dept]["qc_signed"] += 1
            elif record.current_status == SignatureStatus.ARCHIVED:
                dept_stats[dept]["archived"] += 1

        # 高风险统计
        for analysis in self.analyses:
            dept = analysis.record.department
            if analysis.risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL):
                dept_stats[dept]["high_risk"] += 1

        return dict(dept_stats)

    def _calculate_doctor_stats(self) -> Dict[str, Dict[str, int]]:
        """
        计算医生统计

        Returns:
            医生统计数据字典
        """
        doctor_stats = defaultdict(
            lambda: {
                "total": 0,
                "pending": 0,
                "doctor_signed": 0,
                "qc_signed": 0,
                "archived": 0,
                "high_risk": 0,
            }
        )

        for record in self.records:
            doctor = record.attending_doctor
            doctor_stats[doctor]["total"] += 1

            if record.current_status == SignatureStatus.PENDING:
                doctor_stats[doctor]["pending"] += 1
            elif record.current_status == SignatureStatus.DOCTOR_SIGNED:
                doctor_stats[doctor]["doctor_signed"] += 1
            elif record.current_status == SignatureStatus.QC_SIGNED:
                doctor_stats[doctor]["qc_signed"] += 1
            elif record.current_status == SignatureStatus.ARCHIVED:
                doctor_stats[doctor]["archived"] += 1

        # 高风险统计
        for analysis in self.analyses:
            doctor = analysis.record.attending_doctor
            if analysis.risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL):
                doctor_stats[doctor]["high_risk"] += 1

        return dict(doctor_stats)

    def _calculate_record_type_stats(self) -> Dict[str, Dict[str, int]]:
        """
        计算病历类型统计

        Returns:
            病历类型统计数据字典
        """
        type_stats = defaultdict(
            lambda: {
                "total": 0,
                "pending": 0,
                "doctor_signed": 0,
                "qc_signed": 0,
                "archived": 0,
                "high_risk": 0,
            }
        )

        for record in self.records:
            rec_type = record.record_type
            type_stats[rec_type]["total"] += 1

            if record.current_status == SignatureStatus.PENDING:
                type_stats[rec_type]["pending"] += 1
            elif record.current_status == SignatureStatus.DOCTOR_SIGNED:
                type_stats[rec_type]["doctor_signed"] += 1
            elif record.current_status == SignatureStatus.QC_SIGNED:
                type_stats[rec_type]["qc_signed"] += 1
            elif record.current_status == SignatureStatus.ARCHIVED:
                type_stats[rec_type]["archived"] += 1

        # 高风险统计
        for analysis in self.analyses:
            rec_type = analysis.record.record_type
            if analysis.risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL):
                type_stats[rec_type]["high_risk"] += 1

        return dict(type_stats)

    def _calculate_time_distribution(self) -> Dict[str, int]:
        """
        计算时间分布统计（按小时）

        Returns:
            时间段分布字典
        """
        time_dist = defaultdict(int)

        for record in self.records:
            if record.doctor_sign_time:
                hour = record.doctor_sign_time.hour
                time_dist[f"{hour:02d}:00"] += 1

        return dict(time_dist)

    def get_high_risk_records(
        self, min_risk_level: RiskLevel = RiskLevel.HIGH
    ) -> List[WindowAnalysis]:
        """
        获取高风险分析结果

        Args:
            min_risk_level: 最低风险等级阈值

        Returns:
            高风险分析结果列表
        """
        risk_order = {
            RiskLevel.LOW: 0,
            RiskLevel.MEDIUM: 1,
            RiskLevel.HIGH: 2,
            RiskLevel.CRITICAL: 3,
        }

        min_level = risk_order.get(min_risk_level, 2)

        return [
            a for a in self.analyses if risk_order.get(a.risk_level, 0) >= min_level
        ]

    def get_records_by_risk_level(self, risk_level: RiskLevel) -> List[MedicalRecord]:
        """
        获取指定风险等级的病历记录

        Args:
            risk_level: 风险等级

        Returns:
            该风险等级的病历记录列表
        """
        record_ids = {
            a.record.record_id for a in self.analyses if a.risk_level == risk_level
        }
        return [r for r in self.records if r.record_id in record_ids]

    def calculate_trend(
        self, records: List[MedicalRecord], date_column: str = "created_at"
    ) -> Dict[str, int]:
        """
        计算趋势数据（按天统计）

        Args:
            records: 病历记录列表
            date_column: 日期字段名

        Returns:
            趋势数据字典
        """
        trend = defaultdict(int)

        for record in records:
            date = getattr(record, date_column, None)
            if date and isinstance(date, datetime):
                date_key = date.strftime("%Y-%m-%d")
                trend[date_key] += 1

        return dict(trend)

    def get_doctor_leaderboard(
        self, limit: int = 10, sort_by: str = "high_risk"
    ) -> List[Tuple[str, int]]:
        """
        获取医生漏签排行榜

        Args:
            limit: 返回数量限制
            sort_by: 排序字段（high_risk/total/doctor_signed）

        Returns:
            排行榜 [(医生名, 数量), ...]
        """
        if not self.analyses:
            return []

        # 按医生统计高风险数量
        doctor_risk: Dict[str, int] = defaultdict(int)
        for analysis in self.analyses:
            if analysis.risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL):
                doctor = analysis.record.attending_doctor
                doctor_risk[doctor] += 1

        if sort_by == "high_risk":
            sorted_doctors = sorted(
                doctor_risk.items(), key=lambda x: x[1], reverse=True
            )
        else:
            # 按总数排序
            doctor_totals = {
                d: info["total"] for d, info in self._calculate_doctor_stats().items()
            }
            sorted_doctors = sorted(
                doctor_totals.items(), key=lambda x: x[1], reverse=True
            )

        return sorted_doctors[:limit]

    def get_department_leaderboard(self, limit: int = 10) -> List[Tuple[str, int]]:
        """
        获取科室漏签排行榜

        Args:
            limit: 返回数量限制

        Returns:
            排行榜 [(科室名, 高风险数量), ...]
        """
        if not self.analyses:
            return []

        dept_risk: Dict[str, int] = defaultdict(int)
        for analysis in self.analyses:
            if analysis.risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL):
                dept = analysis.record.department
                dept_risk[dept] += 1

        sorted_depts = sorted(dept_risk.items(), key=lambda x: x[1], reverse=True)
        return sorted_depts[:limit]

    def get_peak_hours(self) -> List[Tuple[str, int]]:
        """
        获取漏签高发时段

        Returns:
            时段排行榜 [(小时, 数量), ...]
        """
        hour_counts: Dict[int, int] = defaultdict(int)

        for analysis in self.analyses:
            if analysis.risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL):
                if analysis.record.doctor_sign_time:
                    hour = analysis.record.doctor_sign_time.hour
                    hour_counts[hour] += 1

        sorted_hours = sorted(hour_counts.items(), key=lambda x: x[1], reverse=True)
        return [(f"{h:02d}:00", count) for h, count in sorted_hours]

    def get_record_type_distribution(self) -> Dict[str, int]:
        """
        获取病历类型分布

        Returns:
            病历类型分布字典
        """
        distribution = defaultdict(int)
        for record in self.records:
            distribution[record.record_type] += 1
        return dict(distribution)

    def get_status_distribution(self) -> Dict[str, int]:
        """
        获取签名状态分布

        Returns:
            状态分布字典
        """
        distribution = {"pending": 0, "doctor_signed": 0, "qc_signed": 0, "archived": 0}

        for record in self.records:
            if record.current_status == SignatureStatus.PENDING:
                distribution["pending"] += 1
            elif record.current_status == SignatureStatus.DOCTOR_SIGNED:
                distribution["doctor_signed"] += 1
            elif record.current_status == SignatureStatus.QC_SIGNED:
                distribution["qc_signed"] += 1
            elif record.current_status == SignatureStatus.ARCHIVED:
                distribution["archived"] += 1

        return distribution
