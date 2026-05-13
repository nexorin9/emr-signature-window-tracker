"""
病历双签窗口期自动追踪器 - 主程序入口
EMR Signature Window Tracker

支持直接运行和模块调用
处理命令行参数初始化、配置加载、日志设置
"""

import sys
import argparse

# 版本信息
__version__ = "1.0.0"
__author__ = "EMR Tracker Team"
__description__ = "病历双签窗口期自动追踪器"


def setup_logging(verbose: bool = False, log_file: str = None) -> None:
    """
    初始化日志配置

    Args:
        verbose: 是否输出详细日志
        log_file: 日志文件路径（可选）
    """
    import logging

    # 设置日志级别
    level = logging.DEBUG if verbose else logging.INFO

    # 配置格式
    format_str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    date_format = "%Y-%m-%d %H:%M:%S"

    # 控制台处理器
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_formatter = logging.Formatter(format_str, date_format)
    console_handler.setFormatter(console_formatter)

    # 配置根记录器
    root_logger = logging.getLogger()
    root_logger.setLevel(level)
    root_logger.addHandler(console_handler)

    # 文件处理器（如果指定）
    if log_file:
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setLevel(logging.DEBUG)
        file_formatter = logging.Formatter(format_str, date_format)
        file_handler.setFormatter(file_formatter)
        root_logger.addHandler(file_handler)


def print_version():
    """打印版本信息"""
    print(f"病历双签窗口期自动追踪器 v{__version__}")
    print(f"EMR Signature Window Tracker v{__version__}")
    print()
    print(f"描述: {__description__}")
    print(f"作者: {__author__}")


def main():
    """主入口函数"""
    parser = argparse.ArgumentParser(
        prog="emr-tracker",
        description="病历双签窗口期自动追踪器 - 自动追踪病历双签窗口期，识别漏签风险",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  %(prog)s analyze --input data/log.csv          分析日志文件
  %(prog)s report --output report.html           生成HTML报告
  %(prog)s config --action show                   显示当前配置
  %(prog)s export --output data.csv               导出分析结果

更多信息请访问项目仓库。
        """,
    )

    # 全局选项
    parser.add_argument(
        "--version",
        "-v",
        action="version",
        version=f"%(prog)s {__version__}",
        help="显示版本信息",
    )
    parser.add_argument("--verbose", action="store_true", help="输出详细调试信息")
    parser.add_argument(
        "--log", dest="log_file", metavar="FILE", help="指定日志文件路径"
    )

    # 子命令解析
    subparsers = parser.add_subparsers(dest="command", help="可用命令")

    # analyze 命令
    analyze_parser = subparsers.add_parser(
        "analyze",
        help="分析HIS/EMR日志，识别双签窗口期",
        description="从HIS/EMR日志文件中提取签名事件，分析双签窗口期",
    )
    analyze_parser.add_argument(
        "--input",
        "-i",
        action="append",
        required=True,
        help="输入日志文件路径（支持多次指定）",
    )
    analyze_parser.add_argument("--output", "-o", help="输出结果文件路径（JSON格式）")
    analyze_parser.add_argument("--config", "-c", help="配置文件路径（YAML格式）")

    # report 命令
    report_parser = subparsers.add_parser(
        "report",
        help="生成HTML可视化报告",
        description="基于分析结果生成HTML格式的可视化报告",
    )
    report_parser.add_argument("--input", "-i", help="分析结果输入文件（JSON格式）")
    report_parser.add_argument(
        "--output", "-o", default="output/report.html", help="HTML报告输出路径"
    )

    # export 命令
    export_parser = subparsers.add_parser(
        "export", help="导出CSV数据", description="将分析结果导出为CSV格式"
    )
    export_parser.add_argument("--input", "-i", help="分析结果输入文件（JSON格式）")
    export_parser.add_argument(
        "--output", "-o", default="output/export.csv", help="CSV输出路径"
    )

    # config 命令
    config_parser = subparsers.add_parser(
        "config", help="管理规则配置", description="查看或保存告警规则配置"
    )
    config_parser.add_argument("--config", "-c", help="配置文件路径（YAML格式）")
    config_parser.add_argument(
        "--action",
        "-a",
        choices=["show", "save"],
        default="show",
        help="操作：show查看配置，save保存配置",
    )

    args = parser.parse_args()

    # 初始化日志
    setup_logging(verbose=args.verbose, log_file=args.log_file)

    # 如果没有指定命令，显示帮助
    if not args.command:
        parser.print_help()
        return 0

    # 根据命令调用相应功能
    try:
        if args.command == "analyze":
            from cli import run_analyze

            return run_analyze(
                input_files=args.input, config_path=args.config, output_path=args.output
            )
        elif args.command == "report":
            from cli import run_report

            return run_report(input_file=args.input, output_path=args.output)
        elif args.command == "export":
            from cli import run_export

            return run_export(input_file=args.input, output_path=args.output)
        elif args.command == "config":
            from cli import run_config

            return run_config(config_path=args.config, action=args.action)
    except KeyboardInterrupt:
        print("\n操作已取消")
        return 130
    except Exception as e:
        import logging

        logging.getLogger().error(f"执行出错: {e}", exc_info=args.verbose)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
