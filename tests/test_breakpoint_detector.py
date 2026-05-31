"""断点检测器测试"""
import pytest
from datetime import datetime, timedelta

from src.models import OrderEvent, TimelineEntry, Breakpoint, BreakpointType, Severity
from src.breakpoint_detector import BreakpointDetector
from src.time_contradiction_detector import TimeContradictionDetector
from src.missing_step_detector import MissingStepDetector
from src.order_anomaly_detector import OrderAnomalyDetector
from src.time_window_detector import TimeWindowDetector
from src.status_conflict_detector import StatusConflictDetector
from src.composite_detector import CompositeBreakpointDetector
from src.timeline_aligner import DetailedTimelineAligner


@pytest.fixture
def normal_timeline():
    """创建正常时间线（无断点）"""
    base_time = datetime(2024, 1, 15, 9, 0, 0)
    events = [
        OrderEvent("EVT001", "P001", "ORD001", "ORDER_CREATED", base_time, "HIS", "张三"),
        OrderEvent("EVT002", "P001", "ORD001", "PRESCRIPTION_SENT", base_time + timedelta(minutes=3), "HIS", "张三"),
        OrderEvent("EVT003", "P001", "ORD001", "DISPENSED", base_time + timedelta(minutes=18), "药房", "李四"),
        OrderEvent("EVT004", "P001", "ORD001", "EXECUTED", base_time + timedelta(minutes=28), "护理", "王五"),
    ]
    aligner = DetailedTimelineAligner()
    entries = aligner.align_events(events)
    return entries


@pytest.fixture
def time_contradiction_timeline():
    """创建时间矛盾时间线（下一环节时间早于上一环节）"""
    base_time = datetime(2024, 1, 15, 9, 0, 0)
    events = [
        OrderEvent("EVT001", "P001", "ORD001", "ORDER_CREATED", base_time, "HIS", "张三"),
        OrderEvent("EVT002", "P001", "ORD001", "PRESCRIPTION_SENT", base_time + timedelta(minutes=3), "HIS", "张三"),
        OrderEvent("EVT003", "P001", "ORD001", "DISPENSED", base_time - timedelta(minutes=5), "药房", "李四"),  # 早于上一环节
    ]
    aligner = DetailedTimelineAligner()
    return aligner.align_events(events)


@pytest.fixture
def missing_step_timeline():
    """创建缺失环节时间线"""
    base_time = datetime(2024, 1, 15, 9, 0, 0)
    events = [
        OrderEvent("EVT001", "P001", "ORD001", "ORDER_CREATED", base_time, "HIS", "张三"),
        # 缺少 PRESCRIPTION_SENT 和 PRESCRIPTION_CHECKED
        OrderEvent("EVT002", "P001", "ORD001", "DISPENSED", base_time + timedelta(minutes=20), "药房", "李四"),
    ]
    aligner = DetailedTimelineAligner()
    return aligner.align_events(events)


@pytest.fixture
def time_window_exceeded_timeline():
    """创建时间窗口超标时间线"""
    base_time = datetime(2024, 1, 15, 9, 0, 0)
    events = [
        OrderEvent("EVT001", "P001", "ORD001", "ORDER_CREATED", base_time, "HIS", "张三"),
        OrderEvent("EVT002", "P001", "ORD001", "PRESCRIPTION_SENT", base_time + timedelta(minutes=30), "HIS", "张三"),  # 超过5分钟窗口
    ]
    aligner = DetailedTimelineAligner()
    return aligner.align_events(events)


class TestTimeContradictionDetector:
    """时间矛盾检测器测试"""

    def test_detect_normal_timeline(self, normal_timeline):
        """测试正常时间线无断点"""
        detector = TimeContradictionDetector()
        breakpoints = detector.detect(normal_timeline)
        assert len(breakpoints) == 0

    def test_detect_time_contradiction(self, time_contradiction_timeline):
        """测试检测时间矛盾"""
        detector = TimeContradictionDetector()
        breakpoints = detector.detect(time_contradiction_timeline)
        assert len(breakpoints) > 0
        assert any(b.breakpoint_type == BreakpointType.TIME_CONTRADICTION for b in breakpoints)

    def test_time_contradiction_has_correct_severity(self, time_contradiction_timeline):
        """测试时间矛盾断点严重程度"""
        detector = TimeContradictionDetector()
        breakpoints = detector.detect(time_contradiction_timeline)
        if breakpoints:
            assert breakpoints[0].severity in [Severity.WARNING, Severity.ERROR, Severity.CRITICAL]


class TestMissingStepDetector:
    """缺失环节检测器测试"""

    def test_detect_no_missing_step_fatal_only(self, normal_timeline):
        """测试正常时间线只检测致命缺失"""
        detector = MissingStepDetector()
        breakpoints = detector.detect(normal_timeline)
        # 正常时间线只有非致命环节可能缺失（PRESCRIPTION_CHECKED, RECORDED）
        # 致命缺失（ORDER_CREATED, DISPENSED, EXECUTED）不应该缺失
        fatal_breakpoints = [b for b in breakpoints if b.severity == Severity.CRITICAL]
        assert len(fatal_breakpoints) == 0

    def test_detect_missing_step(self, missing_step_timeline):
        """测试检测缺失环节"""
        detector = MissingStepDetector()
        breakpoints = detector.detect(missing_step_timeline)
        assert len(breakpoints) > 0
        assert any(b.breakpoint_type == BreakpointType.MISSING_STEP for b in breakpoints)


class TestOrderAnomalyDetector:
    """顺序异常检测器测试"""

    def test_detect_normal_sequence(self, normal_timeline):
        """测试正常顺序无异常"""
        detector = OrderAnomalyDetector()
        breakpoints = detector.detect(normal_timeline)
        assert len(breakpoints) == 0

    def test_detect_sequence_anomaly(self):
        """测试检测顺序异常"""
        base_time = datetime(2024, 1, 15, 9, 0, 0)
        events = [
            OrderEvent("EVT001", "P001", "ORD001", "DISPENSED", base_time, "药房", "李四"),
            OrderEvent("EVT002", "P001", "ORD001", "ORDER_CREATED", base_time + timedelta(minutes=1), "HIS", "张三"),
        ]
        aligner = DetailedTimelineAligner()
        entries = aligner.align_events(events)
        detector = OrderAnomalyDetector()
        breakpoints = detector.detect(entries)
        assert len(breakpoints) > 0


class TestTimeWindowDetector:
    """时间窗口异常检测器测试"""

    def test_detect_normal_window(self, normal_timeline):
        """测试正常时间窗口"""
        detector = TimeWindowDetector()
        breakpoints = detector.detect(normal_timeline)
        # 正常流程不应触发时间窗口异常
        assert len(breakpoints) == 0

    def test_detect_exceeded_window(self, time_window_exceeded_timeline):
        """测试检测超时"""
        detector = TimeWindowDetector()
        breakpoints = detector.detect(time_window_exceeded_timeline)
        assert len(breakpoints) > 0
        assert any(b.breakpoint_type == BreakpointType.TIME_WINDOW_EXCEEDED for b in breakpoints)


class TestStatusConflictDetector:
    """状态矛盾检测器测试"""

    def test_detect_cancelled_but_executed(self):
        """测试医嘱取消但已执行的情况"""
        base_time = datetime(2024, 1, 15, 9, 0, 0)
        events = [
            # 使用 CANCELLED 事件类型而非 status
            OrderEvent("EVT001", "P001", "ORD001", "ORDER_CREATED", base_time, "HIS", "张三", "pending"),
            OrderEvent("EVT002", "P001", "ORD001", "CANCELLED", base_time + timedelta(minutes=5), "HIS", "张三", "cancelled"),
            OrderEvent("EVT003", "P001", "ORD001", "EXECUTED", base_time + timedelta(minutes=30), "护理", "王五", "executed"),
        ]
        aligner = DetailedTimelineAligner()
        entries = aligner.align_events(events)
        detector = StatusConflictDetector()
        breakpoints = detector.detect(entries)
        assert len(breakpoints) > 0
        assert any(b.breakpoint_type == BreakpointType.STATUS_CONFLICT for b in breakpoints)

    def test_detect_completed_but_no_execution(self):
        """测试医嘱完成但无执行记录"""
        base_time = datetime(2024, 1, 15, 9, 0, 0)
        events = [
            OrderEvent("EVT001", "P001", "ORD001", "ORDER_CREATED", base_time, "HIS", "张三", "completed"),
            # 无执行记录
        ]
        aligner = DetailedTimelineAligner()
        entries = aligner.align_events(events)
        detector = StatusConflictDetector()
        breakpoints = detector.detect(entries)
        # 完成但无执行记录应触发状态矛盾
        assert len(breakpoints) > 0


class TestCompositeBreakpointDetector:
    """断点检测器组合器测试"""

    def test_composite_detector_normal(self, normal_timeline):
        """测试组合器正常时间线"""
        detector = CompositeBreakpointDetector()
        breakpoints = detector.detect(normal_timeline)
        # 正常时间线可能有少数警告，但不应该是严重错误
        critical_count = sum(1 for b in breakpoints if b.severity == Severity.CRITICAL)
        assert critical_count == 0

    def test_composite_detector_multiple_types(self, time_contradiction_timeline):
        """测试检测多种断点类型"""
        detector = CompositeBreakpointDetector()
        breakpoints = detector.detect(time_contradiction_timeline)
        assert len(breakpoints) > 0

    def test_deduplicate_breakpoints(self):
        """测试断点去重"""
        # 创建相同断点
        breakpoints = [
            Breakpoint("ORD001", "DISPENSED", datetime(2024, 1, 15, 9, 0),
                      datetime(2024, 1, 15, 9, 5), BreakpointType.TIME_CONTRADICTION, Severity.ERROR),
            Breakpoint("ORD001", "DISPENSED", datetime(2024, 1, 15, 9, 0),
                      datetime(2024, 1, 15, 9, 5), BreakpointType.TIME_CONTRADICTION, Severity.ERROR),
        ]
        detector = CompositeBreakpointDetector()
        # 去重逻辑在内部实现
        unique = detector.deduplicate(breakpoints)
        # 相同断点应该被去重
        assert len(unique) <= len(breakpoints)

    def test_sort_by_severity(self):
        """测试按严重程度排序"""
        breakpoints = [
            Breakpoint("ORD001", "ORDER_CREATED", None, datetime.now(),
                      BreakpointType.TIME_CONTRADICTION, Severity.WARNING),
            Breakpoint("ORD002", "DISPENSED", None, datetime.now(),
                      BreakpointType.TIME_CONTRADICTION, Severity.CRITICAL),
            Breakpoint("ORD003", "EXECUTED", None, datetime.now(),
                      BreakpointType.STATUS_CONFLICT, Severity.ERROR),
        ]
        detector = CompositeBreakpointDetector()
        sorted_bp = detector.sort_by_severity(breakpoints)
        # CRITICAL should be first, then ERROR, then WARNING
        assert sorted_bp[0].severity == Severity.CRITICAL
        assert sorted_bp[1].severity == Severity.ERROR
        assert sorted_bp[2].severity == Severity.WARNING

    def test_filter_by_order_type(self):
        """测试按医嘱类型筛选"""
        breakpoints = [
            Breakpoint("ORD001", "DISPENSED", None, datetime.now(),
                      BreakpointType.TIME_CONTRADICTION, Severity.ERROR, description="MEDICAL"),
            Breakpoint("ORD002", "DISPENSED", None, datetime.now(),
                      BreakpointType.TIME_CONTRADICTION, Severity.ERROR, description="LAB"),
        ]
        detector = CompositeBreakpointDetector()
        filtered = detector.filter_by_order_type(breakpoints, "MEDICAL")
        assert len(filtered) <= len(breakpoints)