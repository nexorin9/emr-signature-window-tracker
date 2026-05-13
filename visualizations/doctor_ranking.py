"""
医生漏签排行榜生成器
生成医生级别的高风险漏签排名图表数据
"""

from typing import List, Dict, Any
from collections import defaultdict


class DoctorRankingGenerator:
    """
    医生漏签排行榜生成器

    生成图表数据，包含：
    - 医生漏签次数排行榜
    - 医生漏签率排行榜
    - 医生高风险病历占比
    """

    def __init__(self):
        """初始化排行榜生成器"""
        self.data = []

    def generate_risk_ranking(
        self, analyses: List[Any], limit: int = 10
    ) -> Dict[str, Any]:
        """
        生成医生高风险漏签次数排行榜

        Args:
            analyses: 窗口分析结果列表
            limit: 返回数量限制

        Returns:
            排行榜数据
        """
        # 统计每个医生的高风险数量
        doctor_risk_count: Dict[str, int] = defaultdict(int)
        for a in analyses:
            if a.risk_level.value in ("高", "危急"):
                doctor = a.record.attending_doctor
                doctor_risk_count[doctor] += 1

        # 排序
        sorted_doctors = sorted(
            doctor_risk_count.items(), key=lambda x: x[1], reverse=True
        )[:limit]

        labels = [d[0] for d in sorted_doctors]
        values = [d[1] for d in sorted_doctors]

        return {
            "labels": labels,
            "values": values,
            "title": "医生高风险漏签排行榜",
            "x_axis_label": "医生",
            "y_axis_label": "高风险漏签次数",
        }

    def generate_pending_ranking(
        self, doctor_stats: Dict[str, Dict[str, int]], limit: int = 10
    ) -> Dict[str, Any]:
        """
        生成医生待签名数量排行榜

        Args:
            doctor_stats: 医生统计数据
            limit: 返回数量限制

        Returns:
            排行榜数据
        """
        # 提取待签名数量
        pending_list = [
            (doctor, stats.get("pending", 0)) for doctor, stats in doctor_stats.items()
        ]

        # 排序
        sorted_doctors = sorted(pending_list, key=lambda x: x[1], reverse=True)[:limit]

        labels = [d[0] for d in sorted_doctors]
        values = [d[1] for d in sorted_doctors]

        return {
            "labels": labels,
            "values": values,
            "title": "医生待签名数量排行榜",
            "x_axis_label": "医生",
            "y_axis_label": "待签名数量",
        }

    def generate_risk_rate_ranking(
        self,
        doctor_stats: Dict[str, Dict[str, int]],
        analyses: List[Any],
        limit: int = 10,
    ) -> Dict[str, Any]:
        """
        生成医生漏签率排行榜

        Args:
            doctor_stats: 医生统计数据
            analyses: 窗口分析结果列表
            limit: 返回数量限制

        Returns:
            排行榜数据
        """
        # 统计每个医生的高风险数量
        doctor_risk_count: Dict[str, int] = defaultdict(int)
        for a in analyses:
            if a.risk_level.value in ("高", "危急"):
                doctor = a.record.attending_doctor
                doctor_risk_count[doctor] += 1

        # 计算漏签率
        risk_rate_list = []
        for doctor, stats in doctor_stats.items():
            total = stats.get("total", 0)
            high_risk = doctor_risk_count.get(doctor, 0)
            rate = round(high_risk / total * 100, 1) if total > 0 else 0.0
            risk_rate_list.append((doctor, rate, high_risk, total))

        # 按漏签率降序排序
        risk_rate_list.sort(key=lambda x: x[1], reverse=True)
        top_doctors = risk_rate_list[:limit]

        labels = [d[0] for d in top_doctors]
        values = [d[1] for d in top_doctors]

        return {
            "labels": labels,
            "values": values,
            "title": "医生漏签率排行榜",
            "x_axis_label": "医生",
            "y_axis_label": "漏签率 (%)",
            "extra_data": [
                {"doctor": d[0], "rate": d[1], "high_risk": d[2], "total": d[3]}
                for d in top_doctors
            ],
        }

    def generate_doctor_detail_table(
        self, doctor_stats: Dict[str, Dict[str, int]], analyses: List[Any]
    ) -> List[Dict[str, Any]]:
        """
        生成医生详细数据表格

        Args:
            doctor_stats: 医生统计数据
            analyses: 窗口分析结果列表

        Returns:
            医生详细数据列表
        """
        # 统计每个医生的高风险数量
        doctor_risk_count: Dict[str, int] = defaultdict(int)
        for a in analyses:
            if a.risk_level.value in ("高", "危急"):
                doctor = a.record.attending_doctor
                doctor_risk_count[doctor] += 1

        # 构建详细数据
        details = []
        for doctor, stats in sorted(doctor_stats.items()):
            total = stats.get("total", 0)
            pending = stats.get("pending", 0)
            doctor_signed = stats.get("doctor_signed", 0)
            qc_signed = stats.get("qc_signed", 0)
            archived = stats.get("archived", 0)
            high_risk = doctor_risk_count.get(doctor, 0)

            risk_rate = round(high_risk / total * 100, 1) if total > 0 else 0.0

            details.append(
                {
                    "doctor": doctor,
                    "total": total,
                    "pending": pending,
                    "doctor_signed": doctor_signed,
                    "qc_signed": qc_signed,
                    "archived": archived,
                    "high_risk": high_risk,
                    "risk_rate": risk_rate,
                }
            )

        # 按高风险数量降序排序
        details.sort(key=lambda x: x["high_risk"], reverse=True)
        return details
