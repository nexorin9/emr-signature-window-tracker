"""
HTML报告生成器模块
使用Jinja2模板生成HTML可视化报告
"""

import os
from datetime import datetime
from typing import List, Dict, Any, Optional
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from models import Statistics, WindowAnalysis


class ReportGenerator:
    """
    HTML报告生成器

    使用Jinja2模板生成包含以下内容的报告：
    - 漏签风险清单（表格）
    - 科室分布图（ECharts饼图）
    - 签名状态分布（ECharts饼图）
    - 时间分布图（ECharts折线图）
    - 医生排行榜（ECharts柱状图）
    """

    def __init__(self, template_dir: Optional[str] = None):
        """
        初始化报告生成器

        Args:
            template_dir: 模板目录路径，默认为项目templates目录
        """
        if template_dir is None:
            # 默认使用项目templates目录
            template_dir = Path(__file__).parent / "templates"

        self.template_dir = template_dir
        self.env = Environment(
            loader=FileSystemLoader(str(template_dir)),
            autoescape=select_autoescape(["html", "xml"]),
            trim_blocks=True,
            lstrip_blocks=True,
        )

    def generate_report(
        self,
        statistics: Statistics,
        analyses: List[WindowAnalysis],
        output_path: str,
        analysis_period: str = "最近7天",
    ) -> None:
        """
        生成HTML报告

        Args:
            statistics: 统计数据对象
            analyses: 窗口分析结果列表
            output_path: 输出文件路径
            analysis_period: 分析时间段描述
        """
        # 准备报告数据
        report_data = self._prepare_report_data(statistics, analyses, analysis_period)

        # 渲染模板
        template = self.env.get_template("report.html")
        html_content = template.render(**report_data)

        # 写入文件
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(html_content)

    def _prepare_report_data(
        self,
        statistics: Statistics,
        analyses: List[WindowAnalysis],
        analysis_period: str,
    ) -> Dict[str, Any]:
        """
        准备报告数据

        Args:
            statistics: 统计数据对象
            analyses: 窗口分析结果列表
            analysis_period: 分析时间段描述

        Returns:
            报告数据字典
        """
        # 计算高风险记录
        high_risk_analyses = [
            a for a in analyses if a.risk_level.value in ("高", "危急")
        ]

        # 准备漏签风险清单数据
        risk_records = []
        for a in high_risk_analyses:
            record = a.record
            risk_records.append(
                {
                    "record_id": record.record_id,
                    "patient_name": record.patient_name,
                    "department": record.department,
                    "doctor": record.attending_doctor,
                    "record_type": record.record_type,
                    "doctor_sign_time": (
                        record.doctor_sign_time.strftime("%Y-%m-%d %H:%M")
                        if record.doctor_sign_time
                        else "-"
                    ),
                    "window_duration": a.window_duration,
                    "risk_level": a.risk_level.value,
                    "risk_factors": (
                        "; ".join(a.risk_factors) if a.risk_factors else "-"
                    ),
                    "suggestions": "; ".join(a.suggestions) if a.suggestions else "-",
                }
            )

        # 按窗口时长排序（降序）
        risk_records.sort(key=lambda x: x["window_duration"], reverse=True)

        # 科室分布数据
        department_data = []
        for dept, stats in statistics.department_stats.items():
            high_risk = stats.get("high_risk", 0)
            if high_risk > 0:
                department_data.append({"name": dept, "value": high_risk})

        # 状态分布数据
        status_data = [
            {"name": "待签名", "value": statistics.pending_count},
            {"name": "医生已签", "value": statistics.doctor_signed_count},
            {"name": "质控已签", "value": statistics.qc_signed_count},
            {"name": "归档完成", "value": statistics.archived_count},
        ]

        # 时间分布数据
        time_labels = list(statistics.time_distribution.keys())
        time_values = list(statistics.time_distribution.values())
        # 补全24小时
        all_hours = [f"{h:02d}:00" for h in range(24)]
        time_map = {k: v for k, v in zip(time_labels, time_values)}
        time_data = [time_map.get(h, 0) for h in all_hours]
        time_labels = all_hours

        # 医生排行榜数据
        doctor_risk_count: Dict[str, int] = {}
        for a in high_risk_analyses:
            doctor = a.record.attending_doctor
            doctor_risk_count[doctor] = doctor_risk_count.get(doctor, 0) + 1

        sorted_doctors = sorted(
            doctor_risk_count.items(), key=lambda x: x[1], reverse=True
        )[:10]
        doctor_labels = [d[0] for d in sorted_doctors]
        doctor_data = [d[1] for d in sorted_doctors]

        # 科室排行榜数据
        dept_risk_count: Dict[str, int] = {}
        dept_total: Dict[str, int] = {}
        for a in high_risk_analyses:
            dept = a.record.department
            dept_risk_count[dept] = dept_risk_count.get(dept, 0) + 1

        for dept, stats in statistics.department_stats.items():
            dept_total[dept] = stats.get("total", 0)

        sorted_depts = sorted(
            dept_risk_count.items(), key=lambda x: x[1], reverse=True
        )[:10]
        department_leaderboard = [
            {
                "department": d[0],
                "high_risk_count": d[1],
                "total": dept_total.get(d[0], 0),
            }
            for d in sorted_depts
        ]

        # 医生排行榜（表格用）
        doctor_totals = statistics.doctor_stats
        doctor_leaderboard = []
        for doctor, count in sorted_doctors:
            total = doctor_totals.get(doctor, {}).get("total", 0)
            ratio = round(count / total * 100, 1) if total > 0 else 0
            doctor_leaderboard.append(
                {"doctor": doctor, "high_risk_count": count, "ratio": ratio}
            )

        return {
            "generation_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "analysis_period": analysis_period,
            "total_records": statistics.total_records,
            "high_risk_count": statistics.high_risk_count,
            "pending_count": statistics.pending_count,
            "doctor_signed_count": statistics.doctor_signed_count,
            "avg_window_duration": statistics.avg_window_duration,
            "risk_records": risk_records,
            "department_data": department_data,
            "status_data": status_data,
            "time_labels": time_labels,
            "time_data": time_data,
            "doctor_labels": doctor_labels,
            "doctor_data": doctor_data,
            "department_leaderboard": department_leaderboard,
            "doctor_leaderboard": doctor_leaderboard,
        }

    def generate_summary_stats(self, statistics: Statistics) -> Dict[str, Any]:
        """
        生成统计摘要

        Args:
            statistics: 统计数据对象

        Returns:
            统计摘要字典
        """
        return {
            "total_records": statistics.total_records,
            "pending_count": statistics.pending_count,
            "doctor_signed_count": statistics.doctor_signed_count,
            "qc_signed_count": statistics.qc_signed_count,
            "archived_count": statistics.archived_count,
            "avg_window_duration": statistics.avg_window_duration,
            "max_window_duration": statistics.max_window_duration,
            "min_window_duration": statistics.min_window_duration,
            "high_risk_count": statistics.high_risk_count,
        }
