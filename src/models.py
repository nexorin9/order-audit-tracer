"""数据模型定义"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional, List


class BreakpointType(Enum):
    """断点类型枚举"""
    TIME_CONTRADICTION = "time_contradiction"       # 时间矛盾：下一环节时间早于上一环节
    MISSING_STEP = "missing_step"                  # 缺失环节：关键节点缺失
    ORDER_ANOMALY = "order_anomaly"                 # 顺序异常：环节顺序不符合标准流程
    TIME_WINDOW_EXCEEDED = "time_window_exceeded" # 时间窗口异常：超过预设阈值
    STATUS_CONFLICT = "status_conflict"           # 状态不一致：医嘱状态与执行记录矛盾


class Severity(Enum):
    """严重程度枚举"""
    WARNING = "warning"     # 警告
    ERROR = "error"         # 错误
    CRITICAL = "critical"   # 严重


@dataclass
class OrderEvent:
    """医嘱事件数据模型

    Attributes:
        event_id: 事件唯一标识
        patient_id: 患者ID
        order_id: 医嘱ID
        event_type: 事件类型（如 ORDER_CREATED, PRESCRIPTION_SENT, DISPENSED, EXECUTED 等）
        timestamp: 事件发生时间
        system_source: 数据来源系统（HIS/药房/护理系统）
        operator: 操作人
        status: 事件状态
    """
    event_id: str
    patient_id: str
    order_id: str
    event_type: str
    timestamp: datetime
    system_source: str
    operator: Optional[str] = None
    status: str = "pending"

    def __hash__(self):
        return hash((self.event_id, self.order_id, self.event_type, self.timestamp))

    def __eq__(self, other):
        if not isinstance(other, OrderEvent):
            return False
        return (
            self.event_id == other.event_id
            and self.order_id == other.order_id
            and self.event_type == other.event_type
            and self.timestamp == other.timestamp
        )


@dataclass
class Breakpoint:
    """断点数据模型

    Attributes:
        order_id: 医嘱ID
        event_type: 断点相关的事件类型
        expected_time: 期望时间
        actual_time: 实际时间
        breakpoint_type: 断点类型
        severity: 严重程度
        description: 断点描述
        suggestion: 建议处理方式
    """
    order_id: str
    event_type: str
    expected_time: Optional[datetime]
    actual_time: Optional[datetime]
    breakpoint_type: BreakpointType
    severity: Severity
    description: str = ""
    suggestion: str = ""

    def to_dict(self) -> dict:
        """转换为字典格式"""
        return {
            "order_id": self.order_id,
            "event_type": self.event_type,
            "expected_time": self.expected_time.isoformat() if self.expected_time else None,
            "actual_time": self.actual_time.isoformat() if self.actual_time else None,
            "breakpoint_type": self.breakpoint_type.value,
            "severity": self.severity.value,
            "description": self.description,
            "suggestion": self.suggestion,
        }


@dataclass
class TimelineEntry:
    """时间线条目数据模型

    Attributes:
        order_id: 医嘱ID
        patient_id: 患者ID
        events: 按时间排序的事件列表
        breakpoints: 该医嘱关联的断点列表
        order_type: 医嘱类型
        status: 医嘱状态
    """
    order_id: str
    patient_id: str
    events: List[OrderEvent] = field(default_factory=list)
    breakpoints: List[Breakpoint] = field(default_factory=list)
    order_type: str = ""
    status: str = "pending"

    def add_event(self, event: OrderEvent):
        """添加事件并保持时间排序"""
        self.events.append(event)
        self.events.sort(key=lambda e: e.timestamp)

    def add_breakpoint(self, breakpoint: Breakpoint):
        """添加断点"""
        self.breakpoints.append(breakpoint)

    def get_event_count(self) -> int:
        """获取事件数量"""
        return len(self.events)

    def get_breakpoint_count(self) -> int:
        """获取断点数量"""
        return len(self.breakpoints)

    def to_dict(self) -> dict:
        """转换为字典格式"""
        return {
            "order_id": self.order_id,
            "patient_id": self.patient_id,
            "order_type": self.order_type,
            "status": self.status,
            "events": [
                {
                    "event_id": e.event_id,
                    "event_type": e.event_type,
                    "timestamp": e.timestamp.isoformat(),
                    "system_source": e.system_source,
                    "operator": e.operator,
                    "status": e.status,
                }
                for e in self.events
            ],
            "breakpoints": [bp.to_dict() for bp in self.breakpoints],
        }


@dataclass
class AnalysisResult:
    """分析结果数据模型

    Attributes:
        timeline_entries: 时间线条目列表
        breakpoints: 所有断点列表
        total_orders: 总医嘱数
        orders_with_breakpoints: 有断点的医嘱数
        statistics: 统计信息
    """
    timeline_entries: List[TimelineEntry] = field(default_factory=list)
    breakpoints: List[Breakpoint] = field(default_factory=list)
    total_orders: int = 0
    orders_with_breakpoints: int = 0
    statistics: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        """转换为字典格式"""
        return {
            "total_orders": self.total_orders,
            "orders_with_breakpoints": self.orders_with_breakpoints,
            "breakpoint_count": len(self.breakpoints),
            "statistics": self.statistics,
            "timelines": [t.to_dict() for t in self.timeline_entries],
            "breakpoints": [bp.to_dict() for bp in self.breakpoints],
        }
