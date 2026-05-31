"""view 子命令

查看单条医嘱时间线。
"""

import os
from typing import Optional

import click

from .rich_output import RichConsoleOutput


def _load_timelines_from_json(json_path: str):
    """从 JSON 文件加载时间线"""
    import json
    from datetime import datetime
    from .models import OrderEvent, TimelineEntry

    with open(json_path, "r", encoding="utf-8") as f:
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

    return timelines


@click.command()
@click.option(
    "--order-id",
    "-o",
    type=str,
    help="医嘱ID",
)
@click.option(
    "--patient-id",
    "-p",
    type=str,
    help="患者ID",
)
@click.option(
    "--limit",
    "-l",
    type=int,
    default=10,
    help="显示数量限制",
)
@click.option(
    "--input",
    "-i",
    type=click.Path(exists=True),
    help="分析结果文件路径 (由 analyze 命令生成)",
)
@click.pass_context
def view(
    ctx: click.Context,
    order_id: Optional[str],
    patient_id: Optional[str],
    limit: int,
    input: Optional[str],
) -> None:
    """
    查看单条医嘱时间线
    """
    console = RichConsoleOutput()

    if not order_id and not patient_id:
        click.echo("请提供 --order-id 或 --patient-id", err=True)
        raise click.Abort()

    # 确定输入文件
    if input:
        json_path = input
    elif os.path.exists("output.json"):
        json_path = "output.json"
    elif os.path.exists("result.json"):
        json_path = "result.json"
    else:
        click.echo("未指定 --input，且未找到默认结果文件 (output.json/result.json)", err=True)
        click.echo("请先运行 analyze 命令生成分析结果，或使用 --input 指定结果文件路径", err=True)
        raise click.Abort()

    # 加载时间线
    try:
        timelines = _load_timelines_from_json(json_path)
    except Exception as e:
        click.echo(f"加载分析结果失败: {e}", err=True)
        raise click.Abort()

    if not timelines:
        click.echo("未找到任何时间线数据", err=True)
        return

    # 筛选
    filtered = []
    for t in timelines:
        if order_id and t.order_id == order_id:
            filtered.append(t)
        elif patient_id and t.patient_id == patient_id:
            filtered.append(t)

    if not filtered:
        click.echo(f"未找到匹配的医嘱 (order_id={order_id}, patient_id={patient_id})", err=True)
        return

    # 限制数量
    filtered = filtered[:limit]

    # 显示时间线
    click.echo(f"显示 {len(filtered)} 条时间线:")
    click.echo("=" * 60)

    for entry in filtered:
        console.print_timeline_tree(entry, show_breakpoints=True)
        click.echo("")


# 别名
view_cmd = view