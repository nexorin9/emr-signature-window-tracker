"""
时间分布图生成器
生成漏签时间分布可视化图表数据
"""

from typing import Dict, List, Any
from collections import defaultdict
from datetime import datetime, timedelta


class TimeDistributionGenerator:
    """
    时间分布图生成器

    生成图表数据，包含：
    - 24小时漏签分布折线图
    - 星期分布柱状图
    - 月度趋势图
    """

    def __init__(self):
        """初始化时间分布生成器"""
        self.data = []

    def generate_hourly_distribution(
        self, analyses: List[Any], include_risk_levels: bool = True
    ) -> Dict[str, Any]:
        """
        生成24小时漏签分布数据

        Args:
            analyses: 窗口分析结果列表
            include_risk_levels: 是否包含风险等级分解

        Returns:
            时间分布数据
        """
        # 按小时统计总数
        hourly_total: Dict[int, int] = defaultdict(int)
        # 按风险等级统计
        hourly_by_risk: Dict[int, Dict[str, int]] = defaultdict(
            lambda: {"低": 0, "中": 0, "高": 0, "危急": 0}
        )

        for a in analyses:
            if a.record.doctor_sign_time:
                hour = a.record.doctor_sign_time.hour
                hourly_total[hour] += 1
                if include_risk_levels:
                    hourly_by_risk[hour][a.risk_level.value] += 1

        # 补全24小时
        hours = list(range(24))
        labels = [f"{h:02d}:00" for h in hours]
        values = [hourly_total.get(h, 0) for h in hours]

        result = {
            "labels": labels,
            "values": values,
            "title": "24小时漏签分布图",
            "x_axis_label": "时间",
            "y_axis_label": "漏签次数",
        }

        if include_risk_levels:
            # 添加风险等级分解数据
            risk_levels = ["低", "中", "高", "危急"]
            for level in risk_levels:
                result[f"values_{level}"] = [
                    hourly_by_risk[h].get(level, 0) for h in hours
                ]

        return result

    def generate_weekly_distribution(self, analyses: List[Any]) -> Dict[str, Any]:
        """
        生成星期分布数据

        Args:
            analyses: 窗口分析结果列表

        Returns:
            星期分布数据
        """
        week_days = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
        # 按星期统计
        weekly_count: Dict[int, int] = defaultdict(int)

        for a in analyses:
            if a.record.doctor_sign_time:
                # weekday(): Monday=0, Sunday=6
                weekday = a.record.doctor_sign_time.weekday()
                weekly_count[weekday] += 1

        # 补全7天
        values = [weekly_count.get(i, 0) for i in range(7)]

        return {
            "labels": week_days,
            "values": values,
            "title": "星期分布图",
            "x_axis_label": "星期",
            "y_axis_label": "漏签次数",
        }

    def generate_daily_trend(
        self, analyses: List[Any], days: int = 30
    ) -> Dict[str, Any]:
        """
        生成日趋势数据

        Args:
            analyses: 窗口分析结果列表
            days: 统计天数

        Returns:
            日趋势数据
        """
        # 计算日期范围
        end_date = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        start_date = end_date - timedelta(days=days - 1)

        # 按日期统计
        daily_count: Dict[str, int] = defaultdict(int)

        for a in analyses:
            if a.record.doctor_sign_time:
                date_key = a.record.doctor_sign_time.strftime("%Y-%m-%d")
                if start_date <= a.record.doctor_sign_time <= end_date:
                    daily_count[date_key] += 1

        # 生成完整日期序列
        labels = []
        values = []
        current = start_date
        while current <= end_date:
            date_key = current.strftime("%Y-%m-%d")
            labels.append(date_key)
            values.append(daily_count.get(date_key, 0))
            current += timedelta(days=1)

        return {
            "labels": labels,
            "values": values,
            "title": f"近{days}天漏签趋势图",
            "x_axis_label": "日期",
            "y_axis_label": "漏签次数",
        }

    def generate_peak_hours(
        self, analyses: List[Any], top_n: int = 5
    ) -> List[Dict[str, Any]]:
        """
        生成漏签高峰时段分析

        Args:
            analyses: 窗口分析结果列表
            top_n: 返回前N个高峰时段

        Returns:
            高峰时段列表
        """
        # 按小时统计高风险数量
        hour_counts: Dict[int, int] = defaultdict(int)

        for a in analyses:
            if a.risk_level.value in ("高", "危急") and a.record.doctor_sign_time:
                hour = a.record.doctor_sign_time.hour
                hour_counts[hour] += 1

        # 排序
        sorted_hours = sorted(hour_counts.items(), key=lambda x: x[1], reverse=True)[
            :top_n
        ]

        return [
            {
                "rank": i + 1,
                "hour": f"{h:02d}:00",
                "count": count,
                "risk_level": "高风险",
            }
            for i, (h, count) in enumerate(sorted_hours)
        ]

    def generate_time_distribution_summary(self, analyses: List[Any]) -> Dict[str, Any]:
        """
        生成时间分布汇总数据

        Args:
            analyses: 窗口分析结果列表

        Returns:
            汇总数据
        """
        hourly = self.generate_hourly_distribution(analyses, include_risk_levels=False)
        peak_hours = self.generate_peak_hours(analyses)

        # 计算平均值
        values = hourly["values"]
        avg_count = round(sum(values) / len(values), 1) if values else 0

        # 找出最大值
        max_value = max(values) if values else 0
        max_hour = values.index(max_value) if values else 0

        return {
            "total_count": sum(values),
            "average_per_hour": avg_count,
            "peak_hour": f"{max_hour:02d}:00",
            "peak_count": max_value,
            "peak_hours_detail": peak_hours,
            "hourly_data": {"labels": hourly["labels"], "values": values},
        }
