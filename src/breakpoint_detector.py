"""断点检测器模块

提供多种断点检测器，用于检测医嘱时间线中的异常断点。
"""

from abc import ABC, abstractmethod
from typing import List, Optional

from .models import (
    TimelineEntry,
    Breakpoint,
    BreakpointType,
    Severity,
    OrderEvent,
)


class BreakpointDetector(ABC):
    """断点检测器基类

    所有具体检测器必须继承此类并实现 detect() 方法。
    """

    def __init__(self, enabled: bool = True):
        """
        初始化检测器

        Args:
            enabled: 是否启用此检测器
        """
        self.enabled = enabled

    @abstractmethod
    def detect(self, timeline_entries: List[TimelineEntry]) -> List[Breakpoint]:
        """
        检测时间线条目中的断点

        Args:
            timeline_entries: 时间线条目列表

        Returns:
            检测到的断点列表
        """
        pass

    def is_applicable(self, entry: TimelineEntry) -> bool:
        """
        判断此检测器是否适用于指定的时间线条目

        默认实现返回 True，子类可覆盖以实现特定逻辑。

        Args:
            entry: 时间线条目

        Returns:
            是否适用
        """
        return self.enabled

    def _create_breakpoint(
        self,
        order_id: str,
        event_type: str,
        breakpoint_type: BreakpointType,
        severity: Severity,
        expected_time: Optional = None,
        actual_time: Optional = None,
        description: str = "",
        suggestion: str = "",
    ) -> Breakpoint:
        """
        创建断点对象的辅助方法

        Args:
            order_id: 医嘱ID
            event_type: 事件类型
            breakpoint_type: 断点类型
            severity: 严重程度
            expected_time: 期望时间
            actual_time: 实际时间
            description: 描述
            suggestion: 建议

        Returns:
            Breakpoint 实例
        """
        return Breakpoint(
            order_id=order_id,
            event_type=event_type,
            breakpoint_type=breakpoint_type,
            severity=severity,
            expected_time=expected_time,
            actual_time=actual_time,
            description=description,
            suggestion=suggestion,
        )

    def _get_event_by_type(
        self,
        entry: TimelineEntry,
        event_type: str,
    ) -> Optional[OrderEvent]:
        """
        从时间线中获取指定类型的事件

        Args:
            entry: 时间线条目
            event_type: 事件类型

        Returns:
            事件对象，若不存在则返回 None
        """
        for event in entry.events:
            if event.event_type == event_type:
                return event
        return None

    def _get_severity_by_time_diff(
        self,
        actual_minutes: float,
        expected_minutes: float,
    ) -> Severity:
        """
        根据时间差与期望值的比例确定严重程度

        Args:
            actual_minutes: 实际耗时（分钟）
            expected_minutes: 期望耗时（分钟）

        Returns:
            严重程度
        """
        if expected_minutes <= 0:
            return Severity.ERROR

        ratio = actual_minutes / expected_minutes

        if ratio >= 3.0:
            return Severity.CRITICAL
        elif ratio >= 2.0:
            return Severity.ERROR
        else:
            return Severity.WARNING