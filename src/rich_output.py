"""Rich CLI 彩色输出模块"""

from typing import List

from rich.console import Console
from rich.table import Table
from rich.tree import Tree
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.highlighter import Highlighter

from .models import Breakpoint, TimelineEntry, Severity


class RichConsoleOutput:
    """Rich 格式的 CLI 输出类"""

    def __init__(self):
        self.console = Console()

    def print_breakpoints_table(self, breakpoints: List[Breakpoint]) -> None:
        """
        使用 Rich Table 显示断点汇总表

        Args:
            breakpoints: 断点列表
        """
        table = Table(title="断点详情", show_header=True, header_style="bold magenta")

        table.add_column("医嘱ID", style="cyan")
        table.add_column("类型", style="yellow")
        table.add_column("事件", style="green")
        table.add_column("严重程度", style="bold")
        table.add_column("描述", style="white")

        for bp in breakpoints:
            # 根据严重程度设置颜色
            severity_color = self._severity_to_color(bp.severity)

            table.add_row(
                bp.order_id,
                bp.breakpoint_type.value,
                bp.event_type,
                f"[{severity_color}]{bp.severity.value}[/{severity_color}]",
                bp.description[:50] + "..." if len(bp.description) > 50 else bp.description,
            )

        self.console.print(table)

    def print_timeline_tree(
        self,
        entry: TimelineEntry,
        show_breakpoints: bool = True,
    ) -> None:
        """
        使用 Rich Tree 显示时间线树状图

        Args:
            entry: 时间线条目
            show_breakpoints: 是否显示断点
        """
        root = Tree(f"[bold cyan]医嘱: {entry.order_id}[/bold cyan] (患者: {entry.patient_id})")

        for i, event in enumerate(entry.events):
            # 根据事件状态设置颜色
            if event.status == "missing":
                event_str = f"[yellow]{event.event_type}[/yellow] - [dim](缺失)[/dim]"
            elif any(bp.event_type == event.event_type for bp in entry.breakpoints):
                event_str = f"[bold red]{event.event_type}[/bold red] ⚠"
            else:
                event_str = f"[green]{event.event_type}[/green]"

            event_info = f"{event_str} @ {event.timestamp.strftime('%H:%M:%S')}"

            if event.operator:
                event_info += f" ({event.operator})"

            root.add(event_info)

        self.console.print(root)

    def print_statistics(
        self,
        total_orders: int,
        total_breakpoints: int,
        by_type: dict,
        by_severity: dict,
    ) -> None:
        """
        显示统计信息

        Args:
            total_orders: 总医嘱数
            total_breakpoints: 总断点数
            by_type: 按类型统计
            by_severity: 按严重程度统计
        """
        table = Table(title="分析统计", show_header=False)
        table.add_column("指标", style="cyan")
        table.add_column("值", style="white")

        table.add_row("总医嘱数", str(total_orders))
        table.add_row("总断点数", str(total_breakpoints))

        self.console.print(table)

        # 按类型统计
        type_table = Table(title="按类型统计", show_header=True, header_style="bold yellow")
        type_table.add_column("类型", style="cyan")
        type_table.add_column("数量", style="white")

        for bp_type, count in by_type.items():
            type_table.add_row(bp_type, str(count))

        self.console.print(type_table)

        # 按严重程度统计
        severity_table = Table(title="按严重程度统计", show_header=True, header_style="bold red")
        severity_table.add_column("严重程度", style="cyan")
        severity_table.add_column("数量", style="white")

        for severity, count in by_severity.items():
            color = self._severity_to_color(Severity[severity.upper()])
            severity_table.add_row(
                f"[{color}]{severity}[/{color}]",
                str(count)
            )

        self.console.print(severity_table)

    def print_progress(self, message: str) -> Progress:
        """
        创建进度条

        Args:
            message: 进度消息

        Returns:
            Progress 对象
        """
        return Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=self.console,
        )

    def _severity_to_color(self, severity: Severity) -> str:
        """
        将严重程度转换为颜色

        Args:
            severity: 严重程度枚举

        Returns:
            Rich 颜色字符串
        """
        color_map = {
            Severity.CRITICAL: "red bold",
            Severity.ERROR: "red",
            Severity.WARNING: "yellow",
        }
        return color_map.get(severity, "white")


class HighlightHighlighter(Highlighter):
    """高亮显示异常项"""

    def highlight(self, text: str) -> None:
        """高亮显示"""
        # 高亮时间矛盾
        text.highlight_words(["早于", "晚于", "矛盾"], "red")
        # 高亮异常类型
        text.highlight_words(["CRITICAL", "ERROR", "WARNING"], "yellow")