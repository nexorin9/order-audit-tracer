"""时间窗口异常检测器

检测超过预设阈值的环节。
"""

from typing import List, Dict, Optional
from datetime import datetime, timedelta

from .breakpoint_detector import BreakpointDetector
from .models import TimelineEntry, Breakpoint, BreakpointType, Severity, OrderEvent
from .timeline_aligner import get_time_window
from .config import TimeWindowConfig


class TimeWindowDetector(BreakpointDetector):
    """时间窗口异常检测器

    检测医嘱时间线中各环节耗时超过预设阈值的异常。
    支持 WARNING/ERROR/CRITICAL 三级告警。
    """

    def __init__(
        self,
        enabled: bool = True,
        time_window_config: Optional[TimeWindowConfig] = None,
    ):
        """
        初始化时间窗口检测器

        Args:
            enabled: 是否启用
            time_window_config: 时间窗口配置，若为 None 则使用默认值
        """
        super().__init__(enabled)
        self.config = time_window_config or TimeWindowConfig()

    def detect(self, timeline_entries: List[TimelineEntry]) -> List[Breakpoint]:
        """
        检测时间窗口异常

        Args:
            timeline_entries: 时间线条目列表

        Returns:
            检测到的断点列表
        """
        breakpoints = []

        for entry in timeline_entries:
            if not self.is_applicable(entry):
                continue

            # 获取非缺失的事件并按时间排序
            real_events = [e for e in entry.events if e.status != "missing"]
            if len(real_events) < 2:
                continue

            sorted_events = sorted(real_events, key=lambda e: e.timestamp)

            # 检查每对相邻事件之间的时间差
            for i in range(len(sorted_events) - 1):
                prev_event = sorted_events[i]
                next_event = sorted_events[i + 1]

                # 计算时间差（分钟）
                time_diff_minutes = (
                    next_event.timestamp - prev_event.timestamp
                ).total_seconds() / 60.0

                if time_diff_minutes < 0:
                    # 负时间差由 TimeContradictionDetector 处理
                    continue

                # 获取该环节的期望时间窗口
                expected_window = self._get_expected_window(next_event.event_type)

                # 检测是否超过阈值
                bp = self._check_time_exceeded(
                    entry.order_id,
                    prev_event.event_type,
                    next_event.event_type,
                    time_diff_minutes,
                    expected_window,
                    next_event.timestamp,
                )

                if bp:
                    breakpoints.append(bp)

        return breakpoints

    def _get_expected_window(self, event_type: str) -> int:
        """
        获取指定事件类型的期望时间窗口（分钟）

        Args:
            event_type: 事件类型

        Returns:
            期望时间窗口（分钟）
        """
        # 从 config 中获取时间窗口配置
        window_mapping = {
            "PRESCRIPTION_SENT": self.config.order_to_prescription,
            "PRESCRIPTION_CHECKED": self.config.prescription_to_check,
            "DISPENSED": self.config.check_to_dispense,
            "EXECUTED": self.config.dispense_to_execute,
            "RECORDED": self.config.execute_to_record,
        }
        return window_mapping.get(event_type, get_time_window(event_type))

    def _check_time_exceeded(
        self,
        order_id: str,
        from_step: str,
        to_step: str,
        actual_minutes: float,
        expected_minutes: int,
        actual_time: datetime,
    ) -> Optional[Breakpoint]:
        """
        检查时间是否超过阈值

        Args:
            order_id: 医嘱ID
            from_step: 起始步骤
            to_step: 目标步骤
            actual_minutes: 实际耗时（分钟）
            expected_minutes: 期望时间窗口（分钟）
            actual_time: 实际发生时间

        Returns:
            断点对象，若未超过阈值则返回 None
        """
        if expected_minutes <= 0:
            return None

        ratio = actual_minutes / expected_minutes

        # 确定严重程度
        severity = self._get_severity(ratio)

        if severity is None:
            # 未超过阈值
            return None

        severity_label = {
            Severity.WARNING: "警告",
            Severity.ERROR: "错误",
            Severity.CRITICAL: "严重",
        }

        return self._create_breakpoint(
            order_id=order_id,
            event_type=to_step,
            breakpoint_type=BreakpointType.TIME_WINDOW_EXCEEDED,
            severity=severity,
            expected_time=None,
            actual_time=actual_time,
            description=(
                f"时间窗口异常：从 {from_step} 到 {to_step} "
                f"耗时 {actual_minutes:.1f} 分钟，"
                f"超过期望时间 {expected_minutes} 分钟 "
                f"({ratio:.1f}倍，{severity_label[severity]}级)"
            ),
            suggestion=(
                f"请检查 {order_id} 医嘱的执行情况：\n"
                f"1. 确认 {to_step} 环节是否存在延迟\n"
                f"2. 检查前一环节 {from_step} 是否正常完成\n"
                f"3. 如存在系统延迟，请联系信息科"
            ),
        )

    def _get_severity(self, ratio: float) -> Optional[Severity]:
        """
        根据时间比例确定严重程度

        Args:
            ratio: actual / expected

        Returns:
            严重程度，若未超过阈值则返回 None
        """
        if ratio >= self.config.critical_multiplier:
            return Severity.CRITICAL
        elif ratio >= self.config.error_multiplier:
            return Severity.ERROR
        elif ratio >= self.config.warning_multiplier:
            return Severity.WARNING
        return None