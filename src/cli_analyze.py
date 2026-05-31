"""analyze 子命令

分析医嘱时间线并输出断点报告。
"""

import os
from typing import Optional

import click

from .config import default_config
from .data_adapter import DataAdapterException
from .exceptions import handle_cli_exception
from .data_adapter import DataAdapterFactory
from .timeline_aligner import TimelineAligner, DetailedTimelineAligner
from .composite_detector import CompositeBreakpointDetector


@click.command()
@click.option(
    "--data-dir",
    "-d",
    type=click.Path(exists=True),
    required=True,
    help="数据文件目录路径",
)
@click.option(
    "--output",
    "-o",
    type=click.Path(),
    help="输出文件路径",
)
@click.option(
    "--format",
    "-f",
    type=click.Choice(["json", "csv", "html", "console"]),
    default="json",
    help="输出格式",
)
@click.option(
    "--order-type",
    type=str,
    default="DEFAULT",
    help="医嘱类型 (MEDICAL, SURGICAL, NURSING, LAB, IMAGING)",
)
@click.pass_context
def analyze(
    ctx: click.Context,
    data_dir: str,
    output: Optional[str],
    format: str,
    order_type: str,
) -> None:
    """
    分析医嘱时间线，检测异常断点
    """
    config = ctx.obj.get("config", default_config)

    click.echo(f"开始分析医嘱数据: {data_dir}")

    # 加载数据
    try:
        factory = DataAdapterFactory()
        events = factory.load_all(data_dir)
        click.echo(f"已加载 {len(events)} 条事件记录")
    except DataAdapterException as e:
        handle_cli_exception(e)
        raise click.Abort()
    except Exception as e:
        handle_cli_exception(e)
        raise click.Abort()

    if not events:
        click.echo("未检测到任何事件数据", err=True)
        return

    # 时序对齐
    click.echo("正在进行时序对齐...")
    try:
        aligner = DetailedTimelineAligner()
        timeline_entries = aligner.align_events(events)

        # 填充缺失步骤
        timeline_entries = aligner.fill_missing_steps(timeline_entries, order_type)

        # 合并同时间戳事件
        timeline_entries = aligner.merge_same_timestamp_events(timeline_entries)

        click.echo(f"对齐完成，共 {len(timeline_entries)} 条时间线")
    except Exception as e:
        from .exceptions import AlignmentException
        handle_cli_exception(AlignmentException(str(e)))
        raise click.Abort()

    # 断点检测
    click.echo("正在进行断点检测...")
    try:
        detector = CompositeBreakpointDetector(config)
        breakpoints = detector.detect(timeline_entries)

        # 去重
        breakpoints = detector.deduplicate(breakpoints)

        # 排序
        breakpoints = detector.sort_by_severity(breakpoints)

        click.echo(f"检测到 {len(breakpoints)} 个断点")
    except Exception as e:
        from .exceptions import DetectionException
        handle_cli_exception(DetectionException(str(e)))
        raise click.Abort()

    # 输出结果
    if output:
        _write_output(breakpoints, timeline_entries, detector, format, output)
        click.echo(f"报告已保存到: {output}")
    else:
        # 控制台输出
        _print_to_console(breakpoints, detector)


def _write_output(breakpoints, timeline_entries, detector, format, output_path):
    """写入输出文件"""
    from .json_report_generator import JSONReportGenerator
    from .csv_report_generator import CSVReportGenerator
    from .html_report_generator import HTMLReportGenerator
    from .rich_output import RichConsoleOutput

    if format == "json":
        generator = JSONReportGenerator()
        generator.generate(timeline_entries, breakpoints, output_path)
    elif format == "csv":
        generator = CSVReportGenerator()
        generator.generate(timeline_entries, breakpoints, output_path)
    elif format == "html":
        generator = HTMLReportGenerator()
        generator.generate(timeline_entries, breakpoints, output_path)
    elif format == "console":
        # 控制台输出不写入文件
        _print_to_console(breakpoints, detector)


def _print_to_console(breakpoints, detector):
    """打印到控制台"""
    from .rich_output import RichConsoleOutput

    stats = detector.get_statistics(breakpoints)

    click.echo("\n" + "=" * 60)
    click.echo("断点统计")
    click.echo("=" * 60)
    click.echo(f"总断点数: {stats['total']}")
    click.echo(f"涉及医嘱数: {stats['by_order']}")

    click.echo("\n按类型:")
    for bp_type, count in stats["by_type"].items():
        click.echo(f"  {bp_type}: {count}")

    click.echo("\n按严重程度:")
    for severity, count in stats["by_severity"].items():
        click.echo(f"  {severity}: {count}")

    if breakpoints:
        click.echo("\n" + "=" * 60)
        click.echo("断点详情 (前10条)")
        click.echo("=" * 60)

        console = RichConsoleOutput()
        console.print_breakpoints_table(breakpoints[:10])