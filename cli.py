"""
CLI工具主入口
使用Rich实现命令行界面
命令：analyze（分析日志文件）、report（生成HTML报告）、config（管理规则配置）、export（导出CSV）
"""

import sys
from datetime import datetime
from pathlib import Path
from typing import Optional, List

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich import box

from models import WindowAnalysis
from parsers import HisLogParser, EmrLogParser, ParsedLogEntry
from extractor import MultiSourceExtractor
from rules_engine import create_default_rules_engine, load_rules_engine_from_config
from analytics import WindowAnalytics
from confirmation_tracker import ConfirmationTracker, ConfirmationStatus

console = Console()


def validate_files(file_paths: List[str]) -> List[str]:
    """验证文件是否存在"""
    valid = []
    for path in file_paths:
        if Path(path).exists():
            valid.append(path)
        else:
            console.print(f"[yellow]警告：文件不存在: {path}[/yellow]")
    return valid


def load_log_entries(
    file_paths: List[str], config_path: Optional[str] = None
) -> List[ParsedLogEntry]:
    """加载日志条目"""
    his_parser = HisLogParser()
    emr_parser = EmrLogParser()

    all_entries = []

    for file_path in file_paths:
        try:
            if "his" in file_path.lower():
                entries = his_parser.parse_file(file_path)
            elif "emr" in file_path.lower():
                entries = emr_parser.parse_file(file_path)
            else:
                # 尝试两种解析器
                try:
                    entries = his_parser.parse_file(file_path)
                    if not entries:
                        entries = emr_parser.parse_file(file_path)
                except Exception:
                    entries = emr_parser.parse_file(file_path)

            all_entries.extend(entries)
            console.print(f"[green]已解析: {file_path} ({len(entries)} 条记录)[/green]")
        except Exception as e:
            console.print(f"[red]解析失败: {file_path} - {e}[/red]")

    return all_entries


def run_analyze(
    input_files: List[str],
    config_path: Optional[str] = None,
    output_path: Optional[str] = None,
) -> int:
    """执行日志分析"""
    console.print(
        Panel.fit("[bold cyan]病历双签窗口期分析[/bold cyan]", border_style="cyan")
    )

    if not input_files:
        console.print("[red]错误：未指定输入文件（--input）[/red]")
        return 1

    valid_files = validate_files(input_files)
    if not valid_files:
        console.print("[red]错误：没有有效的输入文件[/red]")
        return 1

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        # 加载日志
        task1 = progress.add_task("[cyan]加载日志数据...", total=1)
        entries = load_log_entries(valid_files, config_path)
        progress.update(task1, completed=1)

        if not entries:
            console.print("[yellow]警告：未解析到任何日志条目[/yellow]")
            return 1

        console.print(f"[green]共加载 {len(entries)} 条日志条目[/green]")

        # 提取事件
        task2 = progress.add_task("[cyan]提取签名事件...", total=1)
        extractor = MultiSourceExtractor()

        his_events = extractor.extract_his(entries)
        emr_events = extractor.extract_emr(entries)

        merged_events = extractor.merge_all(his_events, emr_events)
        progress.update(task2, completed=1)

        console.print(f"[green]提取到 {len(merged_events)} 个签名事件[/green]")

        # 构建病历记录
        task3 = progress.add_task("[cyan]构建病历记录...", total=1)
        records = extractor.build_merged_records(merged_events)
        progress.update(task3, completed=1)

        console.print(f"[green]构建了 {len(records)} 条病历记录[/green]")

        # 创建规则引擎
        rules_engine = create_default_rules_engine()

        if config_path and Path(config_path).exists():
            loaded_engine = load_rules_engine_from_config(config_path)
            if loaded_engine:
                rules_engine = loaded_engine

        # 分析窗口期
        task4 = progress.add_task("[cyan]分析窗口期...", total=1)
        analyses: List[WindowAnalysis] = []
        pending_records = extractor.get_doctor_signed_qc_pending()

        for record in records.values():
            analysis = rules_engine.analyze_record(record)
            analyses.append(analysis)
        progress.update(task4, completed=1)

        # 统计数据
        task5 = progress.add_task("[cyan]统计数据...", total=1)
        analytics = WindowAnalytics()
        analytics.set_records(list(records.values()))
        analytics.set_analyses(analyses)
        stats = analytics.calculate_statistics()
        progress.update(task5, completed=1)

        # 输出结果
        console.print("\n")
        console.print(Panel.fit("[bold]分析结果摘要[/bold]", border_style="green"))

        summary_table = Table(box=box.ROUNDED)
        summary_table.add_column("指标", style="cyan")
        summary_table.add_column("数值", style="yellow")

        summary_table.add_row("总病历数", str(stats.total_records))
        summary_table.add_row("待签名", str(stats.pending_count))
        summary_table.add_row("医生已签", str(stats.doctor_signed_count))
        summary_table.add_row("质控已签", str(stats.qc_signed_count))
        summary_table.add_row("归档完成", str(stats.archived_count))
        summary_table.add_row(
            "漏签风险（医生已签/质控未签）",
            str(stats.doctor_signed_count - stats.qc_signed_count),
        )
        summary_table.add_row("高风险病历", str(stats.high_risk_count))

        if stats.avg_window_duration > 0:
            summary_table.add_row("平均窗口时长", f"{stats.avg_window_duration} 小时")

        console.print(summary_table)

        # 输出科室分布
        if stats.department_stats:
            console.print("\n")
            console.print("[bold cyan]科室分布：[/bold cyan]")

            dept_table = Table(box=box.ROUNDED)
            dept_table.add_column("科室", style="cyan")
            dept_table.add_column("总数", style="white")
            dept_table.add_column("待签", style="yellow")
            dept_table.add_column("医生已签", style="yellow")
            dept_table.add_column("质控已签", style="yellow")
            dept_table.add_column("高风险", style="red")

            for dept, info in sorted(
                stats.department_stats.items(),
                key=lambda x: x[1]["total"],
                reverse=True,
            )[:10]:
                dept_table.add_row(
                    dept,
                    str(info["total"]),
                    str(info["pending"]),
                    str(info["doctor_signed"]),
                    str(info["qc_signed"]),
                    str(info.get("high_risk", 0)),
                )

            console.print(dept_table)

        # 输出漏签风险清单
        if pending_records:
            console.print("\n")
            console.print(
                f"[bold red]漏签风险病历（共 {len(pending_records)} 条）：[/bold red]"
            )

            risk_table = Table(box=box.ROUNDED)
            risk_table.add_column("病历号", style="cyan")
            risk_table.add_column("科室", style="white")
            risk_table.add_column("医生", style="yellow")
            risk_table.add_column("医生签名时间", style="white")
            risk_table.add_column("窗口时长(小时)", style="red")
            risk_table.add_column("风险等级", style="red")

            for record in pending_records[:20]:  # 最多显示20条
                analysis = next(
                    (a for a in analyses if a.record.record_id == record.record_id),
                    None,
                )
                window_dur = record.get_window_duration() or 0
                risk = analysis.risk_level.name if analysis else "LOW"

                risk_table.add_row(
                    record.record_id,
                    record.department,
                    record.attending_doctor,
                    (
                        record.doctor_sign_time.strftime("%Y-%m-%d %H:%M")
                        if record.doctor_sign_time
                        else "-"
                    ),
                    f"{window_dur:.1f}",
                    risk,
                )

            console.print(risk_table)

            if len(pending_records) > 20:
                console.print(
                    f"[yellow]... 还有 {len(pending_records) - 20} 条未显示[/yellow]"
                )

        # 保存结果
        if output_path:
            task6 = progress.add_task("[cyan]保存结果...", total=1)
            import json

            result = {
                "analysis_time": datetime.now().isoformat(),
                "total_records": stats.total_records,
                "pending_count": stats.pending_count,
                "doctor_signed_count": stats.doctor_signed_count,
                "qc_signed_count": stats.qc_signed_count,
                "archived_count": stats.archived_count,
                "high_risk_count": stats.high_risk_count,
                "avg_window_duration": stats.avg_window_duration,
                "records": [
                    {
                        "record_id": r.record_id,
                        "department": r.department,
                        "attending_doctor": r.attending_doctor,
                        "status": r.current_status.value,
                        "doctor_sign_time": (
                            r.doctor_sign_time.isoformat()
                            if r.doctor_sign_time
                            else None
                        ),
                        "qc_sign_time": (
                            r.qc_sign_time.isoformat() if r.qc_sign_time else None
                        ),
                        "window_duration": r.get_window_duration(),
                    }
                    for r in list(records.values())[:100]  # 最多保存100条
                ],
            }

            output_file = Path(output_path)
            output_file.parent.mkdir(parents=True, exist_ok=True)

            with open(output_file, "w", encoding="utf-8") as f:
                json.dump(result, f, ensure_ascii=False, indent=2)

            console.print(f"[green]结果已保存到: {output_path}[/green]")
            progress.update(task6, completed=1)

    return 0


def run_report(
    input_file: Optional[str] = None, output_path: Optional[str] = None
) -> int:
    """生成HTML报告"""
    console.print(Panel.fit("[bold cyan]生成HTML报告[/bold cyan]", border_style="cyan"))

    if not output_path:
        output_path = "output/report.html"

    output_file = Path(output_path)
    output_file.parent.mkdir(parents=True, exist_ok=True)

    # 检查输入文件
    if input_file and not Path(input_file).exists():
        console.print(
            f"[yellow]警告：输入文件不存在: {input_file}，将使用示例数据[/yellow]"
        )

    # 生成简单的HTML报告
    html_content = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>病历双签窗口期分析报告</title>
    <style>
        body {{ font-family: "Microsoft YaHei", Arial, sans-serif; margin: 40px; background: #f5f5f5; }}
        .container {{ max-width: 1200px; margin: 0 auto; background: white; padding: 30px; border-radius: 8px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }}
        h1 {{ color: #333; border-bottom: 3px solid #0066cc; padding-bottom: 15px; }}
        .summary {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 20px; margin: 30px 0; }}
        .summary-card {{ background: #f8f9fa; padding: 20px; border-radius: 8px; text-align: center; }}
        .summary-card .number {{ font-size: 36px; font-weight: bold; color: #0066cc; }}
        .summary-card .label {{ color: #666; margin-top: 10px; }}
        table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
        th {{ background: #0066cc; color: white; padding: 12px; text-align: left; }}
        td {{ padding: 10px; border-bottom: 1px solid #ddd; }}
        tr:hover {{ background: #f5f5f5; }}
        .risk-high {{ color: #dc3545; font-weight: bold; }}
        .risk-medium {{ color: #ffc107; }}
        .risk-low {{ color: #28a745; }}
        .footer {{ margin-top: 40px; text-align: center; color: #666; font-size: 14px; }}
    </style>
</head>
<body>
    <div class="container">
        <h1>病历双签窗口期分析报告</h1>
        <p>生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>

        <div class="summary">
            <div class="summary-card">
                <div class="number">0</div>
                <div class="label">总病历数</div>
            </div>
            <div class="summary-card">
                <div class="number">0</div>
                <div class="label">漏签风险</div>
            </div>
            <div class="summary-card">
                <div class="number">0</div>
                <div class="label">高风险</div>
            </div>
            <div class="summary-card">
                <div class="number">0</div>
                <div class="label">平均窗口时长(h)</div>
            </div>
        </div>

        <h2>漏签风险清单</h2>
        <table>
            <thead>
                <tr>
                    <th>病历号</th>
                    <th>科室</th>
                    <th>医生</th>
                    <th>医生签名时间</th>
                    <th>窗口时长(h)</th>
                    <th>风险等级</th>
                </tr>
            </thead>
            <tbody id="riskTable">
                <tr><td colspan="6" style="text-align:center;color:#999;">暂无数据，请先运行分析命令</td></tr>
            </tbody>
        </table>

        <div class="footer">
            <p>病历双签窗口期自动追踪器 | EMR Signature Window Tracker</p>
        </div>
    </div>
</body>
</html>"""

    with open(output_file, "w", encoding="utf-8") as f:
        f.write(html_content)

    console.print(f"[green]HTML报告已生成: {output_path}[/green]")
    return 0


def run_export(
    input_file: Optional[str] = None, output_path: Optional[str] = None
) -> int:
    """导出CSV数据"""
    console.print(Panel.fit("[bold cyan]导出CSV数据[/bold cyan]", border_style="cyan"))

    if not output_path:
        output_path = "output/export.csv"

    output_file = Path(output_path)
    output_file.parent.mkdir(parents=True, exist_ok=True)

    # 简单的CSV导出
    import csv

    with open(output_file, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "病历号",
                "科室",
                "医生",
                "状态",
                "医生签名时间",
                "质控签名时间",
                "窗口时长(小时)",
            ]
        )
        writer.writerow(
            ["示例数据", "内科", "张医生", "医生已签", "2025-05-08 10:00", "", "4.5"]
        )

    console.print(f"[green]CSV已导出: {output_path}[/green]")
    return 0


def run_config(config_path: Optional[str] = None, action: str = "show") -> int:
    """管理规则配置"""
    console.print(Panel.fit("[bold cyan]配置管理[/bold cyan]", border_style="cyan"))

    rules_engine = create_default_rules_engine()

    if config_path and Path(config_path).exists():
        loaded_engine = load_rules_engine_from_config(config_path)
        if loaded_engine:
            rules_engine = loaded_engine
            console.print(f"[green]已加载配置: {config_path}[/green]")

    if action == "show":
        console.print("\n[bold]当前规则配置：[/bold]")

        rules_table = Table(box=box.ROUNDED)
        rules_table.add_column("规则ID", style="cyan")
        rules_table.add_column("科室", style="white")
        rules_table.add_column("医生", style="white")
        rules_table.add_column("病历类型", style="white")
        rules_table.add_column("阈值(小时)", style="yellow")
        rules_table.add_column("风险等级", style="red")
        rules_table.add_column("启用", style="green")

        for rule in rules_engine.get_all_rules():
            rules_table.add_row(
                rule.rule_id,
                rule.department or "全院",
                rule.doctor or "全体",
                rule.record_type or "全部",
                str(rule.threshold_hours),
                rule.risk_level.value,
                "是" if rule.enabled else "否",
            )

        console.print(rules_table)
    elif action == "save":
        if config_path:
            if rules_engine.save_config(config_path):
                console.print(f"[green]配置已保存到: {config_path}[/green]")
            else:
                console.print("[red]保存配置失败[/red]")
                return 1
        else:
            console.print("[red]错误：未指定配置文件路径（--config）[/red]")
            return 1

    return 0


def run_confirm(
    record_id: Optional[str] = None,
    confirmed_by: str = "系统用户",
    notes: str = "",
    action: str = "add"
) -> int:
    """
    执行整改确认

    Args:
        record_id: 病历记录ID
        confirmed_by: 确认人
        notes: 备注说明
        action: 操作类型 (add/list/stat)

    Returns:
        0表示成功
    """
    console.print(Panel.fit("[bold cyan]整改确认管理[/bold cyan]", border_style="cyan"))

    tracker = ConfirmationTracker()

    if action == "list":
        confirmations = tracker.list_confirmations()
        if not confirmations:
            console.print("[yellow]暂无整改确认记录[/yellow]")
            return 0

        table = Table(box=box.ROUNDED)
        table.add_column("病历号", style="cyan")
        table.add_column("确认时间", style="white")
        table.add_column("确认人", style="yellow")
        table.add_column("状态", style="green")
        table.add_column("原风险等级", style="red")
        table.add_column("备注", style="white")

        for conf in confirmations:
            table.add_row(
                conf.record_id,
                conf.confirmed_at.strftime("%Y-%m-%d %H:%M"),
                conf.confirmed_by,
                conf.status.value,
                conf.original_risk_level or "-",
                conf.notes or "-"
            )

        console.print(table)
        console.print(f"\n[green]共 {len(confirmations)} 条确认记录[/green]")

    elif action == "stat":
        stats = tracker.get_statistics()
        console.print("\n[bold]确认统计：[/bold]")

        stats_table = Table(box=box.ROUNDED)
        stats_table.add_column("指标", style="cyan")
        stats_table.add_column("数值", style="yellow")

        stats_table.add_row("总确认数", str(stats["total"]))
        for status_name, count in stats.get("by_status", {}).items():
            stats_table.add_row(f"状态-{status_name}", str(count))
        if stats.get("last_confirmation"):
            stats_table.add_row("最后确认时间", stats["last_confirmation"])

        console.print(stats_table)

    elif action == "add":
        if not record_id:
            console.print("[red]错误：未指定病历号（--record-id）[/red]")
            return 1

        if tracker.is_confirmed(record_id):
            console.print(f"[yellow]病历号 {record_id} 已经确认整改，是否覆盖？[/yellow]")
            console.print("[yellow]如需更新，请先删除再重新确认[/yellow]")
            return 1

        confirmation = tracker.add_confirmation(
            record_id=record_id,
            confirmed_by=confirmed_by,
            notes=notes,
            original_risk_level=""
        )

        console.print(f"[green]已确认病历号 {record_id} 的整改[/green]")
        console.print(f"确认时间: {confirmation.confirmed_at.strftime('%Y-%m-%d %H:%M:%S')}")
        console.print(f"确认人: {confirmation.confirmed_by}")
        if confirmation.notes:
            console.print(f"备注: {confirmation.notes}")

    elif action == "delete":
        if not record_id:
            console.print("[red]错误：未指定病历号（--record-id）[/red]")
            return 1

        if tracker.remove_confirmation(record_id):
            console.print(f"[green]已删除病历号 {record_id} 的确认记录[/green]")
        else:
            console.print(f"[yellow]病历号 {record_id} 无确认记录[/yellow]")

    return 0


def main():
    """主入口"""
    import argparse

    parser = argparse.ArgumentParser(
        description="病历双签窗口期自动追踪器",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    subparsers = parser.add_subparsers(dest="command", help="可用命令")

    # analyze命令
    analyze_parser = subparsers.add_parser("analyze", help="分析日志文件")
    analyze_parser.add_argument(
        "--input", "-i", action="append", help="输入日志文件路径（可多次指定）"
    )
    analyze_parser.add_argument("--output", "-o", help="输出结果文件路径（JSON格式）")
    analyze_parser.add_argument("--config", "-c", help="配置文件路径")

    # report命令
    report_parser = subparsers.add_parser("report", help="生成HTML报告")
    report_parser.add_argument("--input", "-i", help="分析结果输入文件")
    report_parser.add_argument("--output", "-o", help="HTML报告输出路径")

    # export命令
    export_parser = subparsers.add_parser("export", help="导出CSV数据")
    export_parser.add_argument("--input", "-i", help="分析结果输入文件")
    export_parser.add_argument("--output", "-o", help="CSV输出路径")

    # config命令
    config_parser = subparsers.add_parser("config", help="管理规则配置")
    config_parser.add_argument("--config", "-c", help="配置文件路径")
    config_parser.add_argument(
        "--action",
        "-a",
        choices=["show", "save"],
        default="show",
        help="操作：show查看配置，save保存配置",
    )

    # confirm命令
    confirm_parser = subparsers.add_parser("confirm", help="整改确认管理")
    confirm_parser.add_argument("--record-id", "-r", help="病历记录ID")
    confirm_parser.add_argument(
        "--confirmed-by", "-b", default="系统用户", help="确认人姓名"
    )
    confirm_parser.add_argument("--notes", "-n", default="", help="备注说明")
    confirm_parser.add_argument(
        "--action",
        "-a",
        choices=["add", "list", "stat", "delete"],
        default="add",
        help="操作：add添加确认，list列出确认，stat查看统计，delete删除确认",
    )

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return 0

    if args.command == "analyze":
        return run_analyze(
            input_files=args.input or [],
            config_path=args.config,
            output_path=args.output,
        )
    elif args.command == "report":
        return run_report(input_file=args.input, output_path=args.output)
    elif args.command == "export":
        return run_export(input_file=args.input, output_path=args.output)
    elif args.command == "config":
        return run_config(config_path=args.config, action=args.action)
    elif args.command == "confirm":
        return run_confirm(
            record_id=args.record_id,
            confirmed_by=args.confirmed_by,
            notes=args.notes,
            action=args.action
        )
    else:
        parser.print_help()
        return 0


if __name__ == "__main__":
    sys.exit(main())
