"""时序对齐引擎模块

将医嘱事件按 patient_id + order_id 分组，按时间排序，生成时间线条目。
"""

from typing import List, Dict, Tuple, Optional
from collections import defaultdict
from datetime import datetime, timedelta

from .models import OrderEvent, TimelineEntry


# 标准医嘱闭环流程定义
# 流程：ORDER_CREATED -> PRESCRIPTION_SENT -> PRESCRIPTION_CHECKED -> DISPENSED -> EXECUTED -> RECORDED
STANDARD_ORDER_FLOW = [
    "ORDER_CREATED",        # 医嘱开立
    "PRESCRIPTION_SENT",    # 处方发送
    "PRESCRIPTION_CHECKED", # 处方核对
    "DISPENSED",            # 发药
    "EXECUTED",             # 执行
    "RECORDED",             # 记录
]

# 各环节的期望时间窗口（分钟）
STANDARD_TIME_WINDOWS = {
    "ORDER_CREATED": 0,           # 起点，无前序环节
    "PRESCRIPTION_SENT": 5,       # 医嘱开立 -> 处方发送
    "PRESCRIPTION_CHECKED": 10,   # 处方发送 -> 处方核对
    "DISPENSED": 15,              # 处方核对 -> 发药
    "EXECUTED": 10,               # 发药 -> 执行
    "RECORDED": 5,                # 执行 -> 记录
}

# 环节之间的允许时间差（分钟）
STEP_ALLOWED_DIFF = {
    ("ORDER_CREATED", "PRESCRIPTION_SENT"): 5,
    ("PRESCRIPTION_SENT", "PRESCRIPTION_CHECKED"): 10,
    ("PRESCRIPTION_CHECKED", "DISPENSED"): 15,
    ("DISPENSED", "EXECUTED"): 10,
    ("EXECUTED", "RECORDED"): 5,
}

# 医嘱类型到流程的映射
ORDER_TYPE_FLOWS = {
    "MEDICAL": STANDARD_ORDER_FLOW,                    # 药物治疗
    "SURGICAL": [                                       # 手术医嘱
        "ORDER_CREATED",
        "PRESCRIPTION_SENT",
        "PRESCRIPTION_CHECKED",
        "DISPENSED",
        "EXECUTED",
        "RECORDED",
    ],
    "NURSING": [                                       # 护理医嘱
        "ORDER_CREATED",
        "EXECUTED",
        "RECORDED",
    ],
    "LAB": [                                           # 检验医嘱
        "ORDER_CREATED",
        "PRESCRIPTION_SENT",
        "SPECIMEN_COLLECTED",
        "SPECIMEN_RECEIVED",
        "RESULT_REPORTED",
        "RECORDED",
    ],
    "IMAGING": [                                       # 检查医嘱
        "ORDER_CREATED",
        "PRESCRIPTION_SENT",
        "SCHEDULED",
        "EXAMINED",
        "RESULT_REPORTED",
        "RECORDED",
    ],
    "DEFAULT": STANDARD_ORDER_FLOW,                    # 默认流程
}


def get_expected_flow(order_type: str) -> List[str]:
    """
    根据医嘱类型返回对应流程

    Args:
        order_type: 医嘱类型（如 MEDICAL, SURGICAL, NURSING, LAB, IMAGING）

    Returns:
        该医嘱类型的标准流程步骤列表
    """
    return ORDER_TYPE_FLOWS.get(order_type.upper(), STANDARD_ORDER_FLOW)


def get_time_window(event_type: str) -> int:
    """
    获取指定环节的期望时间窗口

    Args:
        event_type: 事件类型

    Returns:
        期望时间窗口（分钟）
    """
    return STANDARD_TIME_WINDOWS.get(event_type, 5)


def get_step_time_diff(from_step: str, to_step: str) -> int:
    """
    获取两个环节之间允许的时间差

    Args:
        from_step: 起始环节
        to_step: 目标环节

    Returns:
        允许的时间差（分钟）
    """
    return STEP_ALLOWED_DIFF.get((from_step, to_step), 5)


def get_previous_step(step: str, order_type: str = "DEFAULT") -> Optional[str]:
    """
    获取指定环节的前置步骤

    Args:
        step: 当前环节
        order_type: 医嘱类型

    Returns:
        前置步骤，若无则返回 None
    """
    flow = get_expected_flow(order_type)
    if step in flow:
        idx = flow.index(step)
        if idx > 0:
            return flow[idx - 1]
    return None


def get_next_step(step: str, order_type: str = "DEFAULT") -> Optional[str]:
    """
    获取指定环节的后续步骤

    Args:
        step: 当前环节
        order_type: 医嘱类型

    Returns:
        后续步骤，若无则返回 None
    """
    flow = get_expected_flow(order_type)
    if step in flow:
        idx = flow.index(step)
        if idx < len(flow) - 1:
            return flow[idx + 1]
    return None


def calculate_expected_time(
    prev_time: Optional[datetime],
    current_step: str,
    order_type: str = "DEFAULT"
) -> Optional[datetime]:
    """
    根据前序环节时间计算期望的当前环节时间

    Args:
        prev_time: 前序环节的实际发生时间
        current_step: 当前环节类型
        order_type: 医嘱类型

    Returns:
        期望发生时间，若无法计算则返回 None
    """
    if prev_time is None:
        return None

    prev_step = get_previous_step(current_step, order_type)
    if prev_step is None:
        return prev_time

    time_diff = get_time_window(current_step)
    return prev_time + timedelta(minutes=time_diff)


class TimelineAligner:
    """时序对齐引擎基类

    负责将无序的事件列表按 patient_id + order_id 分组，
    按 timestamp 排序，生成统一的 TimelineEntry。
    """

    def align_events(self, events: List[OrderEvent]) -> List[TimelineEntry]:
        """
        将事件列表对齐生成时间线条目

        Args:
            events: 原始事件列表

        Returns:
            TimelineEntry 列表，每个 entry 对应一个医嘱的时间线
        """
        if not events:
            return []

        # 按 patient_id + order_id 分组
        grouped: Dict[Tuple[str, str], List[OrderEvent]] = defaultdict(list)

        for event in events:
            key = (event.patient_id, event.order_id)
            grouped[key].append(event)

        # 对每个分组内事件按时间排序，生成 TimelineEntry
        timeline_entries: List[TimelineEntry] = []

        for (patient_id, order_id), group_events in grouped.items():
            # 按时间排序
            sorted_events = sorted(group_events, key=lambda e: e.timestamp)

            # 去重合并：同一 timestamp、event_type 的事件只保留一个
            deduplicated = self._deduplicate_events(sorted_events)

            # 创建 TimelineEntry
            entry = TimelineEntry(
                order_id=order_id,
                patient_id=patient_id,
                events=deduplicated,
                # 从第一个事件的 status 作为医嘱状态
                status=sorted_events[0].status if sorted_events else "pending",
            )

            timeline_entries.append(entry)

        # 整体按 patient_id + order_id 排序
        timeline_entries.sort(key=lambda e: (e.patient_id, e.order_id))

        return timeline_entries

    def _deduplicate_events(self, events: List[OrderEvent]) -> List[OrderEvent]:
        """
        合并同一时间戳的重复事件

        Args:
            events: 已排序的事件列表

        Returns:
            去重后的事件列表
        """
        if not events:
            return []

        deduplicated: List[OrderEvent] = []
        last_key: Tuple[str, str, str] = ("", "", "")

        for event in events:
            key = (event.order_id, event.event_type, event.timestamp.isoformat())

            if key != last_key:
                deduplicated.append(event)
                last_key = key

        return deduplicated

    def merge_timelines(
        self, entries: List[TimelineEntry]
    ) -> List[TimelineEntry]:
        """
        合并多个 TimelineEntry 中相同 order_id 的条目

        Args:
            entries: 时间线条目列表

        Returns:
            合并后去重的时间线条目列表
        """
        merged: Dict[str, TimelineEntry] = {}

        for entry in entries:
            if entry.order_id not in merged:
                merged[entry.order_id] = entry
            else:
                # 合并事件列表
                existing = merged[entry.order_id]
                # 合并事件并去重
                all_events = list(existing.events)
                for event in entry.events:
                    if event not in all_events:
                        all_events.append(event)
                # 重新排序
                all_events.sort(key=lambda e: e.timestamp)
                existing.events = all_events

        return list(merged.values())


class DetailedTimelineAligner(TimelineAligner):
    """增强版时序对齐引擎

    在基类基础上提供：
    - 缺失环节填充
    - 环节耗时计算
    - 顺序异常检测
    - 同一时间戳事件合并
    """

    def fill_missing_steps(
        self,
        entries: List[TimelineEntry],
        order_type: str = "DEFAULT"
    ) -> List[TimelineEntry]:
        """
        填充时间线中的缺失环节

        为每个 TimelineEntry 填充标准流程中缺失的环节，
        缺失环节以 expected_time=None 标记，用于后续断点检测。

        Args:
            entries: 时间线条目列表
            order_type: 医嘱类型

        Returns:
            填充后的时间线条目列表
        """
        expected_flow = get_expected_flow(order_type)

        for entry in entries:
            existing_types = {e.event_type for e in entry.events}

            for step in expected_flow:
                if step not in existing_types:
                    # 创建缺失环节的占位事件
                    missing_event = OrderEvent(
                        event_id=f"MISSING_{entry.order_id}_{step}",
                        patient_id=entry.patient_id,
                        order_id=entry.order_id,
                        event_type=step,
                        timestamp=datetime.min,  # 用最小时间戳标记
                        system_source="MISSING",
                        status="missing",
                    )
                    entry.events.append(missing_event)

            # 重新按时间排序
            entry.events.sort(key=lambda e: e.timestamp)

        return entries

    def calculate_step_duration(
        self,
        from_event: OrderEvent,
        to_event: OrderEvent
    ) -> Optional[float]:
        """
        计算两个环节之间的耗时

        Args:
            from_event: 起始事件
            to_event: 目标事件

        Returns:
            耗时（分钟），若无法计算返回 None
        """
        if from_event.timestamp == datetime.min or to_event.timestamp == datetime.min:
            return None

        delta = to_event.timestamp - from_event.timestamp
        return delta.total_seconds() / 60.0

    def calculate_all_durations(
        self,
        entry: TimelineEntry
    ) -> List[Tuple[str, str, Optional[float]]]:
        """
        计算时间线中所有相邻环节的耗时

        Args:
            entry: 时间线条目

        Returns:
            List of (from_step, to_step, duration_minutes)
        """
        if not entry.events:
            return []

        sorted_events = sorted(entry.events, key=lambda e: e.timestamp)
        durations = []

        for i in range(len(sorted_events) - 1):
            from_ev = sorted_events[i]
            to_ev = sorted_events[i + 1]
            duration = self.calculate_step_duration(from_ev, to_ev)
            durations.append((from_ev.event_type, to_ev.event_type, duration))

        return durations

    def detect_sequence_anomaly(
        self,
        entry: TimelineEntry,
        order_type: str = "DEFAULT"
    ) -> List[str]:
        """
        检测时间线中的顺序异常

        检查事件的 event_type 是否符合标准流程顺序。

        Args:
            entry: 时间线条目
            order_type: 医嘱类型

        Returns:
            异常描述列表，无异常时返回空列表
        """
        expected_flow = get_expected_flow(order_type)
        anomalies = []

        # 提取实际的事件类型序列
        actual_sequence = [e.event_type for e in entry.events if e.status != "missing"]

        # 检查每个事件是否在期望流程中
        prev_index = -1
        for event_type in actual_sequence:
            if event_type not in expected_flow:
                # 未知事件类型，跳过顺序检查
                continue

            current_index = expected_flow.index(event_type)

            # 如果当前步骤索引小于前一步骤索引，说明发生了回退
            if current_index < prev_index:
                # 检查是否是允许的回退情况（如取消后重新开立）
                if event_type == "ORDER_CREATED" and prev_index > 0:
                    # 允许从任何状态回退到 ORDER_CREATED（重新开立）
                    prev_index = current_index
                    continue

                anomalies.append(
                    f"顺序异常: {event_type} 出现在 {expected_flow[prev_index]} 之前"
                )

            prev_index = current_index

        return anomalies

    def merge_same_timestamp_events(
        self,
        entries: List[TimelineEntry]
    ) -> List[TimelineEntry]:
        """
        合并同一时间戳的多个事件

        当多个事件在几乎同一时刻发生时，合并它们以减少噪音。

        Args:
            entries: 时间线条目列表

        Returns:
            合并后的事件列表
        """
        for entry in entries:
            if len(entry.events) <= 1:
                continue

            sorted_events = sorted(entry.events, key=lambda e: e.timestamp)
            merged: List[OrderEvent] = []
            current_group: List[OrderEvent] = []

            for event in sorted_events:
                if not current_group:
                    current_group.append(event)
                    continue

                # 检查是否与前一个事件时间戳接近（5秒内）
                last_event = current_group[-1]
                time_diff = abs((event.timestamp - last_event.timestamp).total_seconds())

                if time_diff <= 5:
                    # 合并到当前组
                    current_group.append(event)
                else:
                    # 处理当前组
                    merged_event = self._merge_event_group(current_group)
                    merged.append(merged_event)
                    current_group = [event]

            # 处理最后一组
            if current_group:
                merged_event = self._merge_event_group(current_group)
                merged.append(merged_event)

            entry.events = merged

        return entries

    def _merge_event_group(
        self,
        events: List[OrderEvent]
    ) -> OrderEvent:
        """
        合并一组同一时间戳的事件

        Args:
            events: 同一时间戳的事件列表

        Returns:
            合并后的事件
        """
        if len(events) == 1:
            return events[0]

        # 保留第一个事件作为基础
        base = events[0]

        # 合并 operator 信息
        operators = [e.operator for e in events if e.operator]
        merged_operator = ", ".join(set(operators)) if operators else base.operator

        # 合并 status，取最新状态
        statuses = [e.status for e in events]
        merged_status = statuses[-1] if statuses else base.status

        return OrderEvent(
            event_id=f"MERGED_{base.order_id}_{base.event_type}",
            patient_id=base.patient_id,
            order_id=base.order_id,
            event_type=base.event_type,
            timestamp=base.timestamp,
            system_source=f"MERGED({len(events)})",
            operator=merged_operator,
            status=merged_status,
        )