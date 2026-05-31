"""filter 子命令

筛选分析结果。
"""

import json
from datetime import datetime
from typing import Optional, Tuple, List

import click
from rich.console import Console
from rich.table import Table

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


def _filter_breakpoints(
    breakpoints: List[Breakpoint],
    breakpoint_type: Optional[str] = None,
    severity: Optional[str] = None,
) -> List[Breakpoint]:
    """根据条件筛选断点"""
    filtered = breakpoints

    if breakpoint_type:
        try:
            bp_type = BreakpointType(breakpoint_type.lower())
            filtered = [bp for bp in filtered if bp.breakpoint_type == bp_type]
        except ValueError:
            pass

    if severity:
        try:
            sev = Severity(severity.lower())
            filtered = [bp for bp in filtered if bp.severity == sev]
        except ValueError:
            pass

    return filtered


def _filter_timelines(
    timelines: List[TimelineEntry],
    order_type: Optional[str] = None,
    department: Optional[str] = None,
) -> List[TimelineEntry]:
    """根据条件筛选时间线"""
    filtered = timelines

    if order_type:
        filtered = [t for t in filtered if t.order_type == order_type]

    # department 筛选需要事件中有 department 信息，这里暂不支持
    # 如需支持，需在 OrderEvent 中添加 department 字段

    return filtered


def _print_filter_result(
    timelines: List[TimelineEntry],
    breakpoints: List[Breakpoint],
    breakpoint_type: Optional[str],
    severity: Optional[str],
    order_type: Optional[str],
    department: Optional[str],
) -> None:
    """使用 Rich 输出筛选结果"""
    console.print("\n[bold cyan]筛选条件:[/bold cyan]")
    if breakpoint_type:
        console.print(f"  断点类型: {breakpoint_type}")
    if severity:
        console.print(f"  严重程度: {severity}")
    if order_type:
        console.print(f"  医嘱类型: {order_type}")
    if department:
        console.print(f"  科室: {department}")

    console.print(f"\n[bold green]筛选结果:[/bold green]")
    console.print(f"  时间线数量: {len(timelines)}")
    console.print(f"  断点数量: {len(breakpoints)}")

    if breakpoints:
        # 按严重程度排序显示断点
        severity_order = {"critical": 0, "error": 1, "warning": 2}
        sorted_bps = sorted(
            breakpoints,
            key=lambda x: severity_order.get(x.severity.value, 3)
        )

        table = Table(title="断点列表")
        table.add_column("医嘱ID", style="cyan")
        table.add_column("事件类型", style="magenta")
        table.add_column("类型", style="yellow")
        table.add_column("严重程度", style="red")
        table.add_column("描述", style="white")

        for bp in sorted_bps[:50]:  # 最多显示50条
            color = {"critical": "red bold", "error": "red", "warning": "yellow"}.get(
                bp.severity.value, "white"
            )
            table.add_row(
                bp.order_id,
                bp.event_type,
                bp.breakpoint_type.value,
                f"[{color}]{bp.severity.value}[/{color}]",
                bp.description[:50] if bp.description else "",
            )

        console.print(table)

        if len(breakpoints) > 50:
            console.print(f"\n[dim]... 还有 {len(breakpoints) - 50} 条断点未显示[/dim]")


@click.command(name="filter")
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
    "--breakpoint-type",
    "-t",
    type=str,
    help="按断点类型筛选 (time_contradiction, missing_step, order_anomaly, time_window_exceeded, status_conflict)",
)
@click.option(
    "--severity",
    "-s",
    type=str,
    help="按严重程度筛选 (warning, error, critical)",
)
@click.option(
    "--order-type",
    "-o",
    type=str,
    help="按医嘱类型筛选 (MEDICAL, SURGICAL, NURSING, LAB, IMAGING)",
)
@click.option(
    "--department",
    type=str,
    help="按科室筛选",
)
@click.option(
    "--output",
    "-w",
    type=click.Path(),
    help="输出结果到文件",
)
@click.pass_context
def filter_cmd(
    ctx: click.Context,
    input: Optional[str],
    data_dir: Optional[str],
    breakpoint_type: Optional[str],
    severity: Optional[str],
    order_type: Optional[str],
    department: Optional[str],
    output: Optional[str],
) -> None:
    """
    筛选分析结果

    从 analyze 命令生成的结果文件读取并筛选，
    或者使用 --data-dir 重新运行分析后筛选。
    """
    timelines = []
    breakpoints = []

    if input:
        try:
            timelines, breakpoints = _load_result(input)
        except Exception as e:
            click.echo(f"加载失败: {e}", err=True)
            raise click.Abort()
    elif data_dir:
        try:
            timelines, breakpoints = _run_analysis(data_dir, order_type or "DEFAULT")
        except Exception as e:
            click.echo(f"分析失败: {e}", err=True)
            raise click.Abort()
    else:
        click.echo("错误: 必须指定 --input 或 --data-dir", err=True)
        raise click.Abort()

    # 应用筛选
    breakpoints = _filter_breakpoints(breakpoints, breakpoint_type, severity)
    timelines = _filter_timelines(timelines, order_type, department)

    # 输出结果
    if output:
        # 输出到文件
        result = {
            "timelines": [t.to_dict() for t in timelines],
            "breakpoints": [bp.to_dict() for bp in breakpoints],
            "summary": {
                "timeline_count": len(timelines),
                "breakpoint_count": len(breakpoints),
            }
        }
        try:
            with open(output, "w", encoding="utf-8") as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
            click.echo(f"结果已保存到: {output}")
        except Exception as e:
            click.echo(f"保存失败: {e}", err=True)
    else:
        # 输出到控制台
        _print_filter_result(
            timelines, breakpoints,
            breakpoint_type, severity, order_type, department
        )


# 别名
filter_command = filter_cmd