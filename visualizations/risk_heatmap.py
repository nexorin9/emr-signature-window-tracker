"""
科室漏签热力图生成器
生成科室级别的高风险漏签热力图数据
"""

from typing import Dict, List, Any
from collections import defaultdict


class RiskHeatmapGenerator:
    """
    科室漏签热力图生成器

    生成热力图数据，包含：
    - 科室 x 病历类型 矩阵
    - 科室 x 风险等级 矩阵
    - 科室 x 时段 矩阵
    """

    def __init__(self):
        """初始化热力图生成器"""
        self.data = []

    def generate_department_recordtype_matrix(
        self,
        department_stats: Dict[str, Dict[str, int]],
        record_type_stats: Dict[str, Dict[str, int]],
    ) -> Dict[str, Any]:
        """
        生成科室 x 病历类型 热力图矩阵

        Args:
            department_stats: 科室统计数据
            record_type_stats: 病历类型统计数据

        Returns:
            热力图矩阵数据
        """
        departments = list(department_stats.keys())
        record_types = list(record_type_stats.keys())

        # 构建矩阵数据
        matrix = []
        for dept in departments:
            row = []
            dept_total = department_stats.get(dept, {}).get("total", 0)
            for rec_type in record_types:
                rec_total = record_type_stats.get(rec_type, {}).get("total", 0)
                # 计算该科室该病历类型的漏签比例
                ratio = 0.0
                if rec_total > 0:
                    ratio = round((dept_total / rec_total) * 100, 1)
                row.append(ratio)
            matrix.append(row)

        return {
            "departments": departments,
            "record_types": record_types,
            "matrix": matrix,
            "max_value": 100.0,
            "title": "科室-病历类型 漏签分布热力图",
        }

    def generate_department_risk_matrix(
        self, analyses: List[Any], department_list: List[str] = None
    ) -> Dict[str, Any]:
        """
        生成科室 x 风险等级 热力图矩阵

        Args:
            analyses: 窗口分析结果列表
            department_list: 科室列表（用于确保顺序）

        Returns:
            热力图矩阵数据
        """
        # 按科室统计各风险等级数量
        dept_risk: Dict[str, Dict[str, int]] = defaultdict(
            lambda: {"低": 0, "中": 0, "高": 0, "危急": 0}
        )

        for a in analyses:
            dept = a.record.department
            risk = a.risk_level.value
            dept_risk[dept][risk] += 1

        # 确定科室顺序
        if department_list is None:
            departments = sorted(dept_risk.keys())
        else:
            departments = department_list

        # 构建矩阵
        risk_levels = ["低", "中", "高", "危急"]
        matrix = []
        for dept in departments:
            row = [dept_risk[dept].get(level, 0) for level in risk_levels]
            matrix.append(row)

        return {
            "departments": departments,
            "risk_levels": risk_levels,
            "matrix": matrix,
            "max_value": max(max(row) for row in matrix) if matrix else 10,
            "title": "科室-风险等级 漏签分布热力图",
        }

    def generate_time_risk_heatmap(
        self, analyses: List[Any], time_slots: List[str] = None
    ) -> Dict[str, Any]:
        """
        生成时段 x 风险等级 热力图

        Args:
            analyses: 窗口分析结果列表
            time_slots: 时间段列表

        Returns:
            热力图矩阵数据
        """
        if time_slots is None:
            time_slots = [f"{h:02d}:00" for h in range(24)]

        # 按时段统计各风险等级数量
        time_risk: Dict[str, Dict[str, int]] = defaultdict(
            lambda: {"低": 0, "中": 0, "高": 0, "危急": 0}
        )

        for a in analyses:
            if a.record.doctor_sign_time:
                hour = a.record.doctor_sign_time.hour
                slot = f"{hour:02d}:00"
                risk = a.risk_level.value
                time_risk[slot][risk] += 1

        # 构建矩阵
        risk_levels = ["低", "中", "高", "危急"]
        matrix = []
        for slot in time_slots:
            row = [time_risk[slot].get(level, 0) for level in risk_levels]
            matrix.append(row)

        return {
            "time_slots": time_slots,
            "risk_levels": risk_levels,
            "matrix": matrix,
            "max_value": max(max(row) for row in matrix) if matrix else 10,
            "title": "时段-风险等级 漏签分布热力图",
        }

    def generate_department_summary(
        self, department_stats: Dict[str, Dict[str, int]]
    ) -> List[Dict[str, Any]]:
        """
        生成科室汇总数据（用于表格展示）

        Args:
            department_stats: 科室统计数据

        Returns:
            科室汇总列表
        """
        summary = []
        for dept, stats in sorted(department_stats.items()):
            total = stats.get("total", 0)
            high_risk = stats.get("high_risk", 0)
            pending = stats.get("pending", 0)

            summary.append(
                {
                    "department": dept,
                    "total": total,
                    "pending": pending,
                    "high_risk": high_risk,
                    "risk_rate": (
                        round(high_risk / total * 100, 1) if total > 0 else 0.0
                    ),
                }
            )

        # 按高风险数量降序排序
        summary.sort(key=lambda x: x["high_risk"], reverse=True)
        return summary
