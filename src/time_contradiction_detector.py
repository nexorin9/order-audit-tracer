"""时间矛盾检测器

检测下一环节时间早于上一环节的异常（如执行时间早于发药时间）。
"""

from typing import List, Optional
from datetime import datetime

from .breakpoint_detector import BreakpointDetector
from .models import TimelineEntry, Breakpoint, BreakpointType, Severity, OrderEvent


# 环节顺序定义：前一环节 -> 后续环节
# 只有在这个映射中的环节对才是合法的顺序
VALID_STEP_SEQUENCE = {
    ("ORDER_CREATED", "PRESCRIPTION_SENT"),
    ("ORDER_CREATED", "DISPENSED"),          # 某些直达流程
    ("ORDER_CREATED", "EXECUTED"),           # 某些直达流程
    ("PRESCRIPTION_SENT", "PRESCRIPTION_CHECKED"),
    ("PRESCRIPTION_SENT", "DISPENSED"),
    ("PRESCRIPTION_CHECKED", "DISPENSED"),
    ("DISPENSED", "EXECUTED"),
    ("DISPENSED", "RECORDED"),
    ("EXECUTED", "RECORDED"),
}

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


def is_step_order_valid(prev_step: str, next_step: str) -> bool:
    """
    检查两个环节的顺序是否合法

    Args:
        prev_step: 前一环节
        next_step: 后一环节

    Returns:
        顺序是否合法
    """
    # 同一环节可以重复（如重试）
    if prev_step == next_step:
        return True

    # 检查顺序索引
    prev_index = STEP_ORDER_INDEX.get(prev_step, 0)
    next_index = STEP_ORDER_INDEX.get(next_step, 0)

    # 如果两者都在已知索引中，检查顺序
    if prev_step in STEP_ORDER_INDEX and next_step in STEP_ORDER_INDEX:
        return prev_index < next_index

    # 否则使用预设的合法顺序映射
    return (prev_step, next_step) in VALID_STEP_SEQUENCE


class TimeContradictionDetector(BreakpointDetector):
    """时间矛盾检测器

    检测医嘱时间线中，下一环节的时间早于上一环节的异常情况。
    同时检测业务逻辑上的时间矛盾：后续环节在实际时间上早于前序环节。
    """

    def detect(self, timeline_entries: List[TimelineEntry]) -> List[Breakpoint]:
        """
        检测时间矛盾

        遍历每个时间线条目，检查：
        1. 事件时间戳是否递增（物理时间矛盾）
        2. 事件类型顺序是否符合业务逻辑（业务时间矛盾）

        Args:
            timeline_entries: 时间线条目列表

        Returns:
            检测到的断点列表
        """
        breakpoints = []

        for entry in timeline_entries:
            if not self.is_applicable(entry):
                continue

            # 按时间排序事件
            sorted_events = sorted(entry.events, key=lambda e: e.timestamp)

            # 检查物理时间矛盾
            for i in range(len(sorted_events) - 1):
                prev_event = sorted_events[i]
                next_event = sorted_events[i + 1]

                # 跳过占位事件（缺失环节）
                if prev_event.status == "missing" or next_event.status == "missing":
                    continue

                # 检查物理时间矛盾
                if next_event.timestamp < prev_event.timestamp:
                    bp = self._create_breakpoint(
                        order_id=entry.order_id,
                        event_type=next_event.event_type,
                        breakpoint_type=BreakpointType.TIME_CONTRADICTION,
                        severity=Severity.CRITICAL,
                        expected_time=prev_event.timestamp,
                        actual_time=next_event.timestamp,
                        description=(
                            f"物理时间矛盾：{next_event.event_type} 发生时间 "
                            f"({next_event.timestamp.strftime('%Y-%m-%d %H:%M:%S')}) "
                            f"早于前序环节 {prev_event.event_type} "
                            f"({prev_event.timestamp.strftime('%Y-%m-%d %H:%M:%S')})"
                        ),
                        suggestion=(
                            f"请核查 {entry.order_id} 医嘱的时间记录，"
                            f"确认是否存在以下情况：\n"
                            f"1. 终端时间校准异常\n"
                            f"2. 操作人员录入错误\n"
                            f"3. 数据传输延迟导致的时间戳混乱"
                        ),
                    )
                    breakpoints.append(bp)

                # 检查业务逻辑时间矛盾
                # 后续环节在实际时间上早于前序环节，但顺序可能正确
                if not is_step_order_valid(prev_event.event_type, next_event.event_type):
                    # 如果前一环节本应在后续环节之后发生，则为业务时间矛盾
                    prev_idx = STEP_ORDER_INDEX.get(prev_event.event_type, 0)
                    next_idx = STEP_ORDER_INDEX.get(next_event.event_type, 0)

                    # next_idx < prev_idx 表示 next 按流程应在 prev 之后，但实际发生了
                    if next_idx < prev_idx:
                        # 业务上 next 应在 prev 之后，但实际时间上 next 更早
                        bp = self._create_breakpoint(
                            order_id=entry.order_id,
                            event_type=next_event.event_type,
                            breakpoint_type=BreakpointType.TIME_CONTRADICTION,
                            severity=Severity.ERROR,
                            expected_time=prev_event.timestamp,
                            actual_time=next_event.timestamp,
                            description=(
                                f"业务时间矛盾：{next_event.event_type} "
                                f"(应在 {prev_event.event_type} 之后) "
                                f"在实际时间 ({next_event.timestamp.strftime('%H:%M:%S')}) "
                                f"早于前序环节 ({prev_event.timestamp.strftime('%H:%M:%S')})"
                            ),
                            suggestion=(
                                f"请检查 {entry.order_id} 医嘱的执行顺序，"
                                f"确认 {next_event.event_type} 是否在 {prev_event.event_type} 之前完成"
                            ),
                        )
                        breakpoints.append(bp)

        return breakpoints