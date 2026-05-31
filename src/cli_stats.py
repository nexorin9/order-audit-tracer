"""stats 子命令

显示统计信息。
"""

import json
from datetime import datetime
from typing import Optional, Tuple, List, Dict
from collections import defaultdict

import click
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text

from .models import Breakpoint, TimelineEntry, OrderEvent, Severity, BreakpointType
from .config import default_config
from .data_adapter import DataAdapterFactory
from .timeline_aligner import TimelineAligner, DetailedTimelineAligner
from .composite_detector import CompositeBreakpointDetector


console = Console()


def _load_result(input_path: str) -> Tuple[List[TimelineEntry], List[Breakpoint]]:
    """从 JSON 文件加载分析结果"""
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
                timestamp=datetime.fromisoformat(e["timestamp"]),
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
        if b.get("expected_time"):
            bp.expected_time = datetime.fromisoformat(b["expected_time"])
        if b.get("actual_time"):
            bp.actual_time = datetime.fromisoformat(b["actual_time"])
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


def _collect_stats(timelines: List[TimelineEntry], breakpoints: List[Breakpoint]) -> Dict:
    """收集统计数据"""
    stats = {
        "total_orders": len(timelines),
        "total_breakpoints": len(breakpoints),
        "orders_with_breakpoints": len(set(bp.order_id for bp in breakpoints)),
        "by_type": defaultdict(int),
        "by_severity": defaultdict(int),
        "by_order_type": defaultdict(int),
        "by_system_source": defaultdict(int),
        "top_orders": [],
    }

    # 按类型统计
    for bp in breakpoints:
        stats["by_type"][bp.breakpoint_type.value] += 1

    # 按严重程度统计
    for bp in breakpoints:
        stats["by_severity"][bp.severity.value] += 1

    # 按医嘱类型统计（从 timelines 推断）
    for entry in timelines:
        if entry.order_type:
            stats["by_order_type"][entry.order_type] += 1

    # 按系统来源统计
    for entry in timelines:
        for event in entry.events:
            stats["by_system_source"][event.system_source] += 1

    # 断点最多的医嘱（前10）
    bp_count_by_order: Dict[str, int] = defaultdict(int)
    for bp in breakpoints:
        bp_count_by_order[bp.order_id] += 1

    top_orders = sorted(bp_count_by_order.items(), key=lambda x: x[1], reverse=True)[:10]
    stats["top_orders"] = [
        {"order_id": oid, "breakpoint_count": count}
        for oid, count in top_orders
    ]

    return stats


def _print_stats_table(stats: Dict) -> None:
    """使用 Rich Table 显示统计信息"""
    # 总体概览
    overview_table = Table(title="📊 分析概览", show_header=False)
    overview_table.add_column("指标", style="cyan bold")
    overview_table.add_column("值", style="white bold")

    overview_table.add_row("总医嘱数", str(stats["total_orders"]))
    overview_table.add_row("总断点数", str(stats["total_breakpoints"]))
    overview_table.add_row("有断点医嘱数", str(stats["orders_with_breakpoints"]))

    if stats["total_orders"] > 0:
        ratio = stats["orders_with_breakpoints"] / stats["total_orders"] * 100
        overview_table.add_row("异常率", f"{ratio:.1f}%")

    console.print(overview_table)
    console.print()

    # 按类型统计
    if stats["by_type"]:
        type_table = Table(title="🔍 按断点类型统计")
        type_table.add_column("类型", style="cyan")
        type_table.add_column("数量", style="white")
        type_table.add_column("占比", style="yellow")

        total_bp = sum(stats["by_type"].values())
        for bp_type, count in sorted(stats["by_type"].items(), key=lambda x: x[1], reverse=True):
            ratio = count / total_bp * 100 if total_bp > 0 else 0
            type_table.add_row(bp_type, str(count), f"{ratio:.1f}%")

        console.print(type_table)
        console.print()

    # 按严重程度统计
    if stats["by_severity"]:
        severity_table = Table(title="⚠️ 按严重程度统计")
        severity_table.add_column("严重程度", style="cyan")
        severity_table.add_column("数量", style="white")
        severity_table.add_column("占比", style="yellow")

        total_sev = sum(stats["by_severity"].values())
        severity_order = ["critical", "error", "warning"]
        for sev in severity_order:
            count = stats["by_severity"].get(sev, 0)
            if count > 0:
                ratio = count / total_sev * 100 if total_sev > 0 else 0
                color = {"critical": "red bold", "error": "red", "warning": "yellow"}.get(sev, "white")
                severity_table.add_row(f"[{color}]{sev}[/{color}]", str(count), f"{ratio:.1f}%")

        console.print(severity_table)
        console.print()

    # 按医嘱类型统计
    if stats["by_order_type"]:
        order_type_table = Table(title="📋 按医嘱类型统计")
        order_type_table.add_column("医嘱类型", style="cyan")
        order_type_table.add_column("数量", style="white")

        for ot, count in sorted(stats["by_order_type"].items(), key=lambda x: x[1], reverse=True):
            order_type_table.add_row(ot, str(count))

        console.print(order_type_table)
        console.print()

    # 按系统来源统计
    if stats["by_system_source"]:
        system_table = Table(title="💻 按系统来源统计")
        system_table.add_column("系统来源", style="cyan")
        system_table.add_column("事件数", style="white")

        for src, count in sorted(stats["by_system_source"].items(), key=lambda x: x[1], reverse=True):
            system_table.add_row(src, str(count))

        console.print(system_table)
        console.print()

    # 断点最多的医嘱
    if stats["top_orders"]:
        top_table = Table(title="🚨 断点最多的医嘱 (Top 10)")
        top_table.add_column("医嘱ID", style="cyan")
        top_table.add_column("断点数", style="red bold")

        for item in stats["top_orders"]:
            top_table.add_row(item["order_id"], str(item["breakpoint_count"]))

        console.print(top_table)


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
    "--period",
    type=str,
    help="时间范围筛选 (格式: YYYY-MM-DD 或 YYYY-MM-DD,YYYY-MM-DD)",
)
@click.option(
    "--order-type",
    type=str,
    help="按医嘱类型筛选 (MEDICAL, SURGICAL, NURSING, LAB, IMAGING)",
)
@click.pass_context
def stats(
    ctx: click.Context,
    input: Optional[str],
    data_dir: Optional[str],
    period: Optional[str],
    order_type: Optional[str],
) -> None:
    """
    显示统计信息

    从 analyze 命令生成的结果文件读取并显示统计摘要，
    或者使用 --data-dir 重新运行分析后统计。
    """
    timelines = []
    breakpoints = []

    if input:
        click.echo(f"从 {input} 加载分析结果...")
        try:
            timelines, breakpoints = _load_result(input)
        except Exception as e:
            click.echo(f"加载失败: {e}", err=True)
            raise click.Abort()
    elif data_dir:
        click.echo(f"重新运行分析: {data_dir}")
        try:
            timelines, breakpoints = _run_analysis(data_dir, order_type or "DEFAULT")
        except Exception as e:
            click.echo(f"分析失败: {e}", err=True)
            raise click.Abort()
    else:
        click.echo("错误: 必须指定 --input 或 --data-dir", err=True)
        raise click.Abort()

    if not timelines:
        click.echo("未检测到任何时间线数据")
        return

    click.echo(f"已加载 {len(timelines)} 条时间线, {len(breakpoints)} 个断点")

    # 按时间范围筛选
    if period:
        try:
            if "," in period:
                start_str, end_str = period.split(",")
                start_date = datetime.strptime(start_str.strip(), "%Y-%m-%d")
                end_date = datetime.strptime(end_str.strip(), "%Y-%m-%d")
            else:
                start_date = datetime.strptime(period.strip(), "%Y-%m-%d")
                end_date = start_date.replace(hour=23, minute=59, second=59)

            filtered_timelines = []
            for entry in timelines:
                filtered_events = [
                    e for e in entry.events
                    if start_date <= e.timestamp <= end_date
                ]
                if filtered_events:
                    entry.events = filtered_events
                    filtered_timelines.append(entry)

            timelines = filtered_timelines
            click.echo(f"时间范围筛选后: {len(timelines)} 条时间线")
        except ValueError:
            click.echo(f"时间格式错误，请使用 YYYY-MM-DD 或 YYYY-MM-DD,YYYY-MM-DD", err=True)

    # 按医嘱类型筛选
    if order_type:
        timelines = [t for t in timelines if t.order_type == order_type]
        click.echo(f"医嘱类型筛选后: {len(timelines)} 条时间线")

    # 收集并显示统计信息
    stats_data = _collect_stats(timelines, breakpoints)
    _print_stats_table(stats_data)


# 别名
stats_cmd = stats