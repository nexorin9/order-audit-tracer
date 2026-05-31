"""export 子命令

导出分析结果。
"""

import json
import os
from typing import Optional, Tuple, List

import click

from .models import Breakpoint, TimelineEntry, OrderEvent, Severity, BreakpointType
from .config import default_config
from .data_adapter import DataAdapterFactory
from .timeline_aligner import TimelineAligner, DetailedTimelineAligner
from .composite_detector import CompositeBreakpointDetector
from .json_report_generator import JSONReportGenerator
from .csv_report_generator import CSVReportGenerator
from .html_report_generator import HTMLReportGenerator
from .rich_output import RichConsoleOutput


def _load_result(input_path: str) -> Tuple[List[TimelineEntry], List[Breakpoint]]:
    """加载分析结果"""
    with open(input_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    timelines = []
    for t in data.get("timelines", []):
        events = []
        for e in t.get("events", []):
            event = OrderEvent(
                event_id=e["event_id"],
                patient_id=e["patient_id"],
                order_id=e["order_id"],
                event_type=e["event_type"],
                timestamp=__import__("datetime").datetime.fromisoformat(e["timestamp"]),
                system_source=e["system_source"],
                operator=e.get("operator"),
                status=e.get("status", "pending"),
            )
            events.append(event)

        entry = TimelineEntry(
            order_id=t["order_id"],
            patient_id=t["patient_id"],
            order_type=t.get("order_type", ""),
            status=t.get("status", "pending"),
            events=events,
        )
        timelines.append(entry)

    breakpoints = []
    for b in data.get("breakpoints", []):
        bp = Breakpoint(
            order_id=b["order_id"],
            event_type=b["event_type"],
            expected_time=None,
            actual_time=None,
            breakpoint_type=BreakpointType(b["breakpoint_type"]),
            severity=Severity(b["severity"]),
            description=b.get("description", ""),
            suggestion=b.get("suggestion", ""),
        )
        # 恢复时间字段
        if b.get("expected_time"):
            bp.expected_time = __import__("datetime").datetime.fromisoformat(b["expected_time"])
        if b.get("actual_time"):
            bp.actual_time = __import__("datetime").datetime.fromisoformat(b["actual_time"])
        breakpoints.append(bp)

    return timelines, breakpoints


def _run_analysis(data_dir: str, order_type: str = "DEFAULT") -> Tuple[List[TimelineEntry], List[Breakpoint]]:
    """重新运行分析"""
    factory = DataAdapterFactory()
    events = factory.load_all(data_dir)

    aligner = DetailedTimelineAligner()
    timeline_entries = aligner.align_events(events)
    timeline_entries = aligner.fill_missing_steps(timeline_entries, order_type)
    timeline_entries = aligner.merge_same_timestamp_events(timeline_entries)

    detector = CompositeBreakpointDetector(default_config)
    breakpoints = detector.detect(timeline_entries)
    breakpoints = detector.deduplicate(breakpoints)
    breakpoints = detector.sort_by_severity(breakpoints)

    return timeline_entries, breakpoints


def _export_result(timelines: List[TimelineEntry], breakpoints: List[Breakpoint], format: str, output_path: str):
    """导出结果"""
    if format == "json":
        generator = JSONReportGenerator()
        generator.generate(timelines, breakpoints, output_path)
    elif format == "csv":
        generator = CSVReportGenerator()
        generator.generate(timelines, breakpoints, output_path)
    elif format == "html":
        generator = HTMLReportGenerator()
        generator.generate(timelines, breakpoints, output_path)
    elif format == "console":
        stats = {
            "total": len(breakpoints),
            "by_order": len(set(b.order_id for b in breakpoints)),
            "by_type": {},
            "by_severity": {},
        }
        for bp in breakpoints:
            bt = bp.breakpoint_type.value
            sv = bp.severity.value
            stats["by_type"][bt] = stats["by_type"].get(bt, 0) + 1
            stats["by_severity"][sv] = stats["by_severity"].get(sv, 0) + 1

        click.echo("\n" + "=" * 60)
        click.echo("断点统计 (从导出)")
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
        return


@click.command()
@click.option(
    "--input",
    "-i",
    type=click.Path(exists=True),
    help="输入结果文件路径 (JSON，由 analyze 命令生成)",
)
@click.option(
    "--data-dir",
    "-d",
    type=click.Path(exists=True),
    help="数据文件目录路径 (如无 input 时使用，重新运行分析)",
)
@click.option(
    "--type",
    "-t",
    "output_format",
    type=click.Choice(["json", "csv", "html", "console"]),
    default="json",
    help="导出格式",
)
@click.option(
    "--output",
    "-o",
    type=click.Path(),
    help="输出文件路径 (console 格式时忽略)",
)
@click.option(
    "--order-type",
    type=str,
    default="DEFAULT",
    help="医嘱类型 (MEDICAL, SURGICAL, NURSING, LAB, IMAGING)",
)
@click.pass_context
def export(
    ctx: click.Context,
    input: Optional[str],
    data_dir: Optional[str],
    output_format: str,
    output: Optional[str],
    order_type: str,
) -> None:
    """
    导出分析结果

    从 analyze 命令生成的结果文件中读取并导出为不同格式，
    或者使用 --data-dir 重新运行分析后导出。
    """
    timelines = []
    breakpoints = []

    if input:
        # 从输入文件加载结果
        click.echo(f"从 {input} 加载分析结果...")
        try:
            timelines, breakpoints = _load_result(input)
            click.echo(f"已加载 {len(timelines)} 条时间线, {len(breakpoints)} 个断点")
        except Exception as e:
            click.echo(f"加载失败: {e}", err=True)
            raise click.Abort()
    elif data_dir:
        # 重新运行分析
        click.echo(f"重新运行分析: {data_dir}")
        try:
            timelines, breakpoints = _run_analysis(data_dir, order_type)
            click.echo(f"分析完成: {len(timelines)} 条时间线, {len(breakpoints)} 个断点")
        except Exception as e:
            click.echo(f"分析失败: {e}", err=True)
            raise click.Abort()
    else:
        click.echo("错误: 必须指定 --input 或 --data-dir", err=True)
        raise click.Abort()

    # 导出
    if output_format == "console":
        _export_result(timelines, breakpoints, output_format, "")
    else:
        if not output:
            click.echo("错误: 必须指定 --output", err=True)
            raise click.Abort()
        _export_result(timelines, breakpoints, output_format, output)
        click.echo(f"已导出到: {output}")


# 别名
export_cmd = export