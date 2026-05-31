"""报告生成器基类"""

from abc import ABC, abstractmethod
from typing import List, Optional
import os


class ReportGenerator(ABC):
    """报告生成器基类"""

    def __init__(self, config=None):
        """
        初始化报告生成器

        Args:
            config: 配置对象
        """
        self.config = config

    @abstractmethod
    def generate(
        self,
        timeline_entries: List,
        breakpoints: List,
        output_path: str,
    ) -> None:
        """
        生成报告

        Args:
            timeline_entries: 时间线条目列表
            breakpoints: 断点列表
            output_path: 输出文件路径
        """
        pass

    def _ensure_output_dir(self, output_path: str) -> None:
        """
        确保输出目录存在

        Args:
            output_path: 输出文件路径
        """
        output_dir = os.path.dirname(output_path)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir, exist_ok=True)

    def _get_statistics(self, timeline_entries, breakpoints) -> dict:
        """
        生成统计信息

        Args:
            timeline_entries: 时间线条目列表
            breakpoints: 断点列表

        Returns:
            统计信息字典
        """
        from collections import defaultdict

        by_type = defaultdict(int)
        by_severity = defaultdict(int)
        order_ids = set()

        for bp in breakpoints:
            by_type[bp.breakpoint_type.value] += 1
            by_severity[bp.severity.value] += 1
            order_ids.add(bp.order_id)

        return {
            "total_orders": len(timeline_entries),
            "total_breakpoints": len(breakpoints),
            "orders_with_breakpoints": len(order_ids),
            "breakpoint_by_type": dict(by_type),
            "breakpoint_by_severity": dict(by_severity),
        }