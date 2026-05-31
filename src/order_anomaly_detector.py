"""顺序异常检测器

检测环节顺序不符合标准流程的异常。
"""

from typing import List, Tuple

from .breakpoint_detector import BreakpointDetector
from .models import TimelineEntry, Breakpoint, BreakpointType, Severity, OrderEvent
from .timeline_aligner import get_expected_flow


# 标准流程中的顺序索引
STEP_ORDER_INDEX = {
    "ORDER_CREATED": 0,
    "PRESCRIPTION_SENT": 1,
    "PRESCRIPTION_CHECKED": 2,
    "DISPENSED": 3,
    "EXECUTED": 4,
    "RECORDED": 5,
    # 扩展环节
    "SPECIMEN_COLLECTED": 2,
    "SPECIMEN_RECEIVED": 3,
    "SCHEDULED": 2,
    "EXAMINED": 3,
    "RESULT_REPORTED": 4,
}


# 允许的回退情况：(from_step, to_step) - 允许从 from_step 回退到 to_step
ALLOWED_REVERSALS = {
    # 取消后重新开立
    ("DISPENSED", "ORDER_CREATED"),
    ("EXECUTED", "ORDER_CREATED"),
    ("RECORDED", "ORDER_CREATED"),
    ("ORDER_CREATED", "ORDER_CREATED"),  # 重复开立
    # 其他合理回退
    ("EXECUTED", "DISPENSED"),           # 取消执行
    ("RECORDED", "DISPENSED"),           # 取消发药
}


def is_reversal_allowed(from_step: str, to_step: str) -> bool:
    """
    检查从 from_step 回退到 to_step 是否允许

    Args:
        from_step: 原步骤
        to_step: 回退到的步骤

    Returns:
        是否允许
    """
    return (from_step, to_step) in ALLOWED_REVERSALS


class OrderAnomalyDetector(BreakpointDetector):
    """顺序异常检测器

    检测医嘱时间线中环节顺序不符合标准流程的异常。
    某些特殊情况（如取消后重新开立）被视为允许的回退。
    """

    def detect(self, timeline_entries: List[TimelineEntry]) -> List[Breakpoint]:
        """
        检测顺序异常

        Args:
            timeline_entries: 时间线条目列表

        Returns:
            检测到的断点列表
        """
        breakpoints = []

        for entry in timeline_entries:
            if not self.is_applicable(entry):
                continue

            # 获取该医嘱的期望流程
            order_type = getattr(entry, 'order_type', 'DEFAULT') or 'DEFAULT'
            expected_flow = get_expected_flow(order_type)

            # 获取非缺失的事件并按时间排序
            real_events = [e for e in entry.events if e.status != "missing"]
            if not real_events:
                continue

            sorted_events = sorted(real_events, key=lambda e: e.timestamp)

            # 检测顺序异常
            anomalies = self._check_sequence_anomaly(
                sorted_events, expected_flow, entry.order_id
            )
            breakpoints.extend(anomalies)

        return breakpoints

    def _check_sequence_anomaly(
        self,
        sorted_events: List[OrderEvent],
        expected_flow: List[str],
        order_id: str,
    ) -> List[Breakpoint]:
        """
        检查事件序列中的顺序异常

        Args:
            sorted_events: 按时间排序的事件列表
            expected_flow: 期望的流程步骤列表
            order_id: 医嘱ID

        Returns:
            断点列表
        """
        breakpoints = []

        for i in range(len(sorted_events) - 1):
            prev_event = sorted_events[i]
            next_event = sorted_events[i + 1]

            # 检查是否是允许的回退
            # 回退仅在物理时间顺序与业务顺序一致时允许（即先回退的事件在时间上确实更早）
            # 如果物理时间顺序与业务顺序冲突，则不允许回退
            if is_reversal_allowed(prev_event.event_type, next_event.event_type):
                # 检查物理时间顺序是否与回退一致
                prev_idx = self._get_step_index(prev_event.event_type, expected_flow)
                next_idx = self._get_step_index(next_event.event_type, expected_flow)
                # 如果物理时间上是前进（next_idx < prev_idx 说明 next 在流程中更早，本不该发生）
                # 则这不是回退而是异常
                if next_idx < prev_idx:
                    # 物理时间上在前，但在流程中在后，说明发生了真正的异常
                    bp = self._create_breakpoint(
                        order_id=order_id,
                        event_type=next_event.event_type,
                        breakpoint_type=BreakpointType.ORDER_ANOMALY,
                        severity=Severity.ERROR,
                        expected_time=None,
                        actual_time=next_event.timestamp,
                        description=(
                            f"顺序异常：{next_event.event_type} 出现在 "
                            f"{prev_event.event_type} 之后，但应在此之前"
                        ),
                        suggestion=(
                            f"请检查 {order_id} 医嘱的执行顺序，\n"
                            f"确认是否为以下情况：\n"
                            f"1. 操作回退（如取消后重新执行）\n"
                            f"2. 并发操作导致的乱序\n"
                            f"3. 数据录入错误"
                        ),
                    )
                    breakpoints.append(bp)
                continue

            # 检查顺序是否正确
            prev_idx = self._get_step_index(prev_event.event_type, expected_flow)
            next_idx = self._get_step_index(next_event.event_type, expected_flow)

            if next_idx < prev_idx:
                # 发现顺序异常
                bp = self._create_breakpoint(
                    order_id=order_id,
                    event_type=next_event.event_type,
                    breakpoint_type=BreakpointType.ORDER_ANOMALY,
                    severity=Severity.ERROR,
                    expected_time=None,
                    actual_time=next_event.timestamp,
                    description=(
                        f"顺序异常：{next_event.event_type} 出现在 "
                        f"{prev_event.event_type} 之后，但应在此之前"
                    ),
                    suggestion=(
                        f"请检查 {order_id} 医嘱的执行顺序，\n"
                        f"确认是否为以下情况：\n"
                        f"1. 操作回退（如取消后重新执行）\n"
                        f"2. 并发操作导致的乱序\n"
                        f"3. 数据录入错误"
                    ),
                )
                breakpoints.append(bp)

        return breakpoints

    def _get_step_index(self, step: str, expected_flow: List[str]) -> int:
        """
        获取步骤在流程中的索引

        Args:
            step: 步骤类型
            expected_flow: 期望流程

        Returns:
            索引，如果步骤不在流程中则返回 999
        """
        if step in expected_flow:
            return expected_flow.index(step)
        # 对于不在标准流程中的步骤，使用 STEP_ORDER_INDEX
        return STEP_ORDER_INDEX.get(step, 999)