"""状态不一致检测器

检测医嘱状态与执行记录矛盾的情况。
"""

from typing import List, Optional

from .breakpoint_detector import BreakpointDetector
from .models import TimelineEntry, Breakpoint, BreakpointType, Severity, OrderEvent


# 医嘱完成状态到事件的映射
ORDER_STATUS_MAPPING = {
    "pending": ["ORDER_CREATED"],           # 待处理
    "sent": ["ORDER_CREATED", "PRESCRIPTION_SENT"],  # 已发送
    "checked": ["ORDER_CREATED", "PRESCRIPTION_SENT", "PRESCRIPTION_CHECKED"],  # 已核对
    "dispensed": ["ORDER_CREATED", "PRESCRIPTION_SENT", "PRESCRIPTION_CHECKED", "DISPENSED"],  # 已发药
    "executed": ["ORDER_CREATED", "PRESCRIPTION_SENT", "PRESCRIPTION_CHECKED", "DISPENSED", "EXECUTED"],  # 已执行
    "completed": ["ORDER_CREATED", "PRESCRIPTION_SENT", "PRESCRIPTION_CHECKED", "DISPENSED", "EXECUTED", "RECORDED"],  # 已完成
    "cancelled": ["ORDER_CREATED", "CANCELLED"],  # 已取消
}

# 状态优先级（数值越大越"完成"）
STATUS_PRIORITY = {
    "cancelled": 0,
    "pending": 1,
    "sent": 2,
    "checked": 3,
    "dispensed": 4,
    "executed": 5,
    "completed": 6,
}


class StatusConflictDetector(BreakpointDetector):
    """状态不一致检测器

    检测医嘱时间线中状态与执行记录矛盾的情况。
    """

    def detect(self, timeline_entries: List[TimelineEntry]) -> List[Breakpoint]:
        """
        检测状态矛盾

        Args:
            timeline_entries: 时间线条目列表

        Returns:
            检测到的断点列表
        """
        breakpoints = []

        for entry in timeline_entries:
            if not self.is_applicable(entry):
                continue

            # 获取非缺失的事件
            real_events = [e for e in entry.events if e.status != "missing"]
            if not real_events:
                continue

            # 检测各种状态矛盾
            conflict = self._detect_cancelled_but_executed(entry, real_events)
            if conflict:
                breakpoints.append(conflict)

            conflict = self._detect_completed_but_no_execution(entry, real_events)
            if conflict:
                breakpoints.append(conflict)

            conflict = self._detect_status_mismatch(entry, real_events)
            if conflict:
                breakpoints.append(conflict)

        return breakpoints

    def _detect_cancelled_but_executed(
        self,
        entry: TimelineEntry,
        real_events: List[OrderEvent],
    ) -> Optional[Breakpoint]:
        """
        检测"取消但已执行"的情况

        Args:
            entry: 时间线条目
            real_events: 非缺失事件列表

        Returns:
            断点，若无矛盾则返回 None
        """
        # 检查是否有取消事件
        has_cancelled = any(e.event_type == "CANCELLED" for e in real_events)

        if not has_cancelled:
            return None

        # 检查是否有执行相关事件（在取消之后）
        cancelled_event = next(e for e in real_events if e.event_type == "CANCELLED")

        executed_after_cancelled = []
        for e in real_events:
            if e.event_type in ("DISPENSED", "EXECUTED", "RECORDED"):
                if e.timestamp > cancelled_event.timestamp:
                    executed_after_cancelled.append(e)

        if executed_after_cancelled:
            first_executed = executed_after_cancelled[0]
            bp = self._create_breakpoint(
                order_id=entry.order_id,
                event_type=first_executed.event_type,
                breakpoint_type=BreakpointType.STATUS_CONFLICT,
                severity=Severity.CRITICAL,
                expected_time=None,
                actual_time=first_executed.timestamp,
                description=(
                    f"状态矛盾：医嘱已取消，但 {first_executed.event_type} "
                    f"发生在取消之后"
                ),
                suggestion=(
                    f"请检查 {entry.order_id} 医嘱的状态变更历史：\n"
                    f"1. 确认取消操作的时间\n"
                    f"2. 如已执行，需重新审核该医嘱的合规性"
                ),
            )
            return bp

        return None

    def _detect_completed_but_no_execution(
        self,
        entry: TimelineEntry,
        real_events: List[OrderEvent],
    ) -> Optional[Breakpoint]:
        """
        检测"完成但无执行记录"的情况

        Args:
            entry: 时间线条目
            real_events: 非缺失事件列表

        Returns:
            断点，若无矛盾则返回 None
        """
        # 检查医嘱状态是否为 completed/ended
        entry_status = entry.status.lower() if entry.status else ""

        if entry_status not in ("completed", "executed", "finished", "done"):
            return None

        # 检查是否有 EXECUTED 事件
        has_executed = any(e.event_type == "EXECUTED" for e in real_events)
        has_recorded = any(e.event_type == "RECORDED" for e in real_events)

        if not has_executed and not has_recorded:
            # 状态显示已完成，但没有执行和记录
            bp = self._create_breakpoint(
                order_id=entry.order_id,
                event_type="EXECUTED",
                breakpoint_type=BreakpointType.STATUS_CONFLICT,
                severity=Severity.ERROR,
                expected_time=None,
                actual_time=None,
                description=(
                    f"状态矛盾：医嘱状态为 {entry.status}，但缺少执行记录"
                ),
                suggestion=(
                    f"请检查 {entry.order_id} 医嘱的执行情况：\n"
                    f"1. 确认是否已执行该医嘱\n"
                    f"2. 如已执行，请补录执行记录\n"
                    f"3. 如未执行，需修改医嘱状态"
                ),
            )
            return bp

        return None

    def _detect_status_mismatch(
        self,
        entry: TimelineEntry,
        real_events: List[OrderEvent],
    ) -> Optional[Breakpoint]:
        """
        检测医嘱状态与事件序列不匹配的情况

        Args:
            entry: 时间线条目
            real_events: 非缺失事件列表

        Returns:
            断点，若无矛盾则返回 None
        """
        entry_status = entry.status.lower() if entry.status else "pending"

        # 获取事件类型列表
        event_types = {e.event_type for e in real_events}

        # 检查状态优先级
        status_priority = STATUS_PRIORITY.get(entry_status, 0)

        # DISPENSED 之后才能 EXECUTED
        if "EXECUTED" in event_types and "DISPENSED" not in event_types:
            # 检查 EXECUTED 是否在 DISPENSED 之后发生
            executed = next(e for e in real_events if e.event_type == "EXECUTED")
            # 如果存在 DISPENSED 事件但 EXECUTED 在它之前
            dispensed_events = [e for e in real_events if e.event_type == "DISPENSED"]
            if dispensed_events:
                dispensed = dispensed_events[0]
                if executed.timestamp < dispensed.timestamp:
                    bp = self._create_breakpoint(
                        order_id=entry.order_id,
                        event_type="EXECUTED",
                        breakpoint_type=BreakpointType.STATUS_CONFLICT,
                        severity=Severity.ERROR,
                        expected_time=dispensed.timestamp,
                        actual_time=executed.timestamp,
                        description=(
                            f"状态矛盾：执行发生在发药之前"
                        ),
                        suggestion=(
                            f"请检查 {entry.order_id} 医嘱的执行顺序"
                        ),
                    )
                    return bp

        return None