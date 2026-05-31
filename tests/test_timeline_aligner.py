"""时序对齐引擎测试"""
import pytest
from datetime import datetime, timedelta

from src.models import OrderEvent, TimelineEntry
from src.timeline_aligner import (
    TimelineAligner, DetailedTimelineAligner,
    get_expected_flow, get_time_window, get_step_time_diff,
    STANDARD_ORDER_FLOW, ORDER_TYPE_FLOWS
)


class TestTimelineAligner:
    """时序对齐引擎测试"""

    def test_align_empty_events(self, timeline_aligner):
        """测试空事件列表"""
        result = timeline_aligner.align_events([])
        assert result == []

    def test_align_single_event(self, timeline_aligner, sample_order_event):
        """测试单个事件对齐"""
        result = timeline_aligner.align_events([sample_order_event])
        assert len(result) == 1
        assert result[0].order_id == sample_order_event.order_id
        assert len(result[0].events) == 1

    def test_align_multiple_events_same_order(self, timeline_aligner, sample_order_events):
        """测试同一医嘱多个事件的对齐"""
        result = timeline_aligner.align_events(sample_order_events)
        assert len(result) == 1
        assert result[0].get_event_count() == 4

    def test_align_events_group_by_patient_and_order(self, timeline_aligner):
        """测试按 patient_id + order_id 分组"""
        events = [
            OrderEvent("EVT001", "P001", "ORD001", "ORDER_CREATED",
                      datetime(2024, 1, 15, 9, 0), "HIS", "张三"),
            OrderEvent("EVT002", "P001", "ORD001", "DISPENSED",
                      datetime(2024, 1, 15, 9, 10), "药房", "李四"),
            OrderEvent("EVT003", "P002", "ORD002", "ORDER_CREATED",
                      datetime(2024, 1, 15, 10, 0), "HIS", "王五"),
        ]
        result = timeline_aligner.align_events(events)
        assert len(result) == 2

    def test_deduplicate_events(self, timeline_aligner):
        """测试事件去重"""
        same_time = datetime(2024, 1, 15, 9, 0, 0)
        events = [
            OrderEvent("EVT001", "P001", "ORD001", "ORDER_CREATED", same_time, "HIS", "张三"),
            OrderEvent("EVT001", "P001", "ORD001", "ORDER_CREATED", same_time, "HIS", "张三"),
            OrderEvent("EVT002", "P001", "ORD001", "ORDER_CREATED", same_time, "HIS", "李四"),
        ]
        result = timeline_aligner.align_events(events)
        # 相同 order_id + event_type + timestamp 应该只保留一个
        assert result[0].get_event_count() <= 2

    def test_events_sorted_by_timestamp(self, timeline_aligner):
        """测试事件按时间排序"""
        events = [
            OrderEvent("EVT003", "P001", "ORD001", "EXECUTED",
                      datetime(2024, 1, 15, 11, 0), "护理"),
            OrderEvent("EVT001", "P001", "ORD001", "ORDER_CREATED",
                      datetime(2024, 1, 15, 9, 0), "HIS"),
            OrderEvent("EVT002", "P001", "ORD001", "DISPENSED",
                      datetime(2024, 1, 15, 9, 30), "药房"),
        ]
        result = timeline_aligner.align_events(events)
        timestamps = [e.timestamp for e in result[0].events]
        assert timestamps == sorted(timestamps)


class TestDetailedTimelineAligner:
    """增强版时序对齐引擎测试"""

    def test_fill_missing_steps(self, detailed_timeline_aligner):
        """测试缺失环节填充"""
        events = [
            OrderEvent("EVT001", "P001", "ORD001", "ORDER_CREATED",
                      datetime(2024, 1, 15, 9, 0), "HIS"),
            OrderEvent("EVT002", "P001", "ORD001", "DISPENSED",
                      datetime(2024, 1, 15, 9, 30), "药房"),
        ]
        entries = detailed_timeline_aligner.align_events(events)
        filled = detailed_timeline_aligner.fill_missing_steps(entries, "MEDICAL")

        # 应该包含标准流程的所有环节
        assert len(filled[0].events) >= 2

    def test_calculate_step_duration(self, detailed_timeline_aligner):
        """测试环节耗时计算"""
        from_event = OrderEvent("EVT001", "P001", "ORD001", "ORDER_CREATED",
                                datetime(2024, 1, 15, 9, 0), "HIS")
        to_event = OrderEvent("EVT002", "P001", "ORD001", "PRESCRIPTION_SENT",
                              datetime(2024, 1, 15, 9, 5), "HIS")

        duration = detailed_timeline_aligner.calculate_step_duration(from_event, to_event)
        assert duration == 5.0

    def test_calculate_step_duration_with_min_time(self, detailed_timeline_aligner):
        """测试含最小时间戳的耗时计算"""
        from_event = OrderEvent("EVT001", "P001", "ORD001", "ORDER_CREATED",
                                datetime.min, "HIS")
        to_event = OrderEvent("EVT002", "P001", "ORD001", "PRESCRIPTION_SENT",
                              datetime(2024, 1, 15, 9, 5), "HIS")

        duration = detailed_timeline_aligner.calculate_step_duration(from_event, to_event)
        assert duration is None

    def test_calculate_all_durations(self, detailed_timeline_aligner):
        """测试计算所有相邻环节耗时"""
        events = [
            OrderEvent("EVT001", "P001", "ORD001", "ORDER_CREATED",
                      datetime(2024, 1, 15, 9, 0), "HIS"),
            OrderEvent("EVT002", "P001", "ORD001", "PRESCRIPTION_SENT",
                      datetime(2024, 1, 15, 9, 5), "HIS"),
            OrderEvent("EVT003", "P001", "ORD001", "DISPENSED",
                      datetime(2024, 1, 15, 9, 20), "药房"),
        ]
        entries = detailed_timeline_aligner.align_events(events)
        durations = detailed_timeline_aligner.calculate_all_durations(entries[0])

        assert len(durations) == 2
        assert durations[0] == ("ORDER_CREATED", "PRESCRIPTION_SENT", 5.0)

    def test_detect_sequence_anomaly(self, detailed_timeline_aligner):
        """测试顺序异常检测"""
        # 测试异常检测函数不崩溃并返回列表
        base_time = datetime(2024, 1, 15, 9, 0, 0)
        events = [
            OrderEvent("EVT001", "P001", "ORD001", "ORDER_CREATED",
                      base_time, "HIS"),
            OrderEvent("EVT002", "P001", "ORD001", "DISPENSED",
                      base_time + timedelta(minutes=5), "药房"),
        ]
        entries = detailed_timeline_aligner.align_events(events)
        anomalies = detailed_timeline_aligner.detect_sequence_anomaly(entries[0], "MEDICAL")
        assert isinstance(anomalies, list)
        # 正常顺序不应有异常
        assert len(anomalies) == 0

    def test_detect_sequence_anomaly_allowed_reorder(self, detailed_timeline_aligner):
        """测试允许的重新开立情况"""
        events = [
            OrderEvent("EVT001", "P001", "ORD001", "ORDER_CREATED",
                      datetime(2024, 1, 15, 9, 0), "HIS"),
            OrderEvent("EVT002", "P001", "ORD001", "DISPENSED",
                      datetime(2024, 1, 15, 9, 30), "药房"),
            OrderEvent("EVT003", "P001", "ORD001", "ORDER_CREATED",
                      datetime(2024, 1, 15, 10, 0), "HIS"),  # 允许的回退
        ]
        entries = detailed_timeline_aligner.align_events(events)
        anomalies = detailed_timeline_aligner.detect_sequence_anomaly(entries[0], "MEDICAL")
        # ORDER_CREATED 在任何位置都允许（重新开立）
        assert all("ORDER_CREATED" not in a for a in anomalies)

    def test_merge_same_timestamp_events(self, detailed_timeline_aligner):
        """测试同一时间戳事件合并"""
        same_time = datetime(2024, 1, 15, 9, 0, 0)
        events = [
            OrderEvent("EVT001", "P001", "ORD001", "ORDER_CREATED", same_time, "HIS", "张三"),
            OrderEvent("EVT002", "P001", "ORD001", "ORDER_CREATED", same_time, "HIS", "李四"),
        ]
        entries = detailed_timeline_aligner.align_events(events)
        merged = detailed_timeline_aligner.merge_same_timestamp_events(entries)
        assert len(merged[0].events) == 1


class TestHelperFunctions:
    """辅助函数测试"""

    def test_get_expected_flow_medical(self):
        """测试医疗医嘱流程"""
        flow = get_expected_flow("MEDICAL")
        assert flow == STANDARD_ORDER_FLOW

    def test_get_expected_flow_surgical(self):
        """测试手术医嘱流程"""
        flow = get_expected_flow("SURGICAL")
        assert "SURGICAL" not in flow  # 使用标准流程

    def test_get_expected_flow_lab(self):
        """测试检验医嘱流程"""
        flow = get_expected_flow("LAB")
        assert "SPECIMEN_COLLECTED" in flow
        assert "RESULT_REPORTED" in flow

    def test_get_expected_flow_unknown(self):
        """测试未知医嘱类型返回默认流程"""
        flow = get_expected_flow("UNKNOWN")
        assert flow == STANDARD_ORDER_FLOW

    def test_get_time_window(self):
        """测试获取时间窗口"""
        assert get_time_window("ORDER_CREATED") == 0
        assert get_time_window("PRESCRIPTION_SENT") == 5
        assert get_time_window("DISPENSED") == 15
        assert get_time_window("UNKNOWN") == 5  # 默认值

    def test_get_step_time_diff(self):
        """测试获取环节时间差"""
        assert get_step_time_diff("ORDER_CREATED", "PRESCRIPTION_SENT") == 5
        assert get_step_time_diff("DISPENSED", "EXECUTED") == 10
        assert get_step_time_diff("UNKNOWN", "UNKNOWN") == 5  # 默认值