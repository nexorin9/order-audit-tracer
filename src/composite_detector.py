"""断点检测器组合器

组合多个检测器的结果，提供统一的检测接口。
"""

from typing import List, Set, Dict, Optional
from collections import defaultdict

from .breakpoint_detector import BreakpointDetector
from .models import TimelineEntry, Breakpoint, BreakpointType, Severity
from .time_contradiction_detector import TimeContradictionDetector
from .missing_step_detector import MissingStepDetector
from .order_anomaly_detector import OrderAnomalyDetector
from .time_window_detector import TimeWindowDetector
from .status_conflict_detector import StatusConflictDetector
from .config import BreakpointConfig, Config


class CompositeBreakpointDetector:
    """断点检测器组合器

    组合所有单个检测器，提供统一的检测接口。
    支持去重、排序、按类型筛选等功能。
    """

    def __init__(self, config: Optional[Config] = None):
        """
        初始化组合检测器

        Args:
            config: 配置对象，若为 None 则使用默认配置
        """
        self.config = config or Config()
        breakpoint_config = self.config.breakpoint if self.config else BreakpointConfig()

        # 初始化所有检测器
        self.detectors: List[BreakpointDetector] = []

        if breakpoint_config.enable_time_contradiction:
            self.detectors.append(TimeContradictionDetector())

        if breakpoint_config.enable_missing_step:
            self.detectors.append(MissingStepDetector())

        if breakpoint_config.enable_order_anomaly:
            self.detectors.append(OrderAnomalyDetector())

        if breakpoint_config.enable_time_window:
            self.detectors.append(
                TimeWindowDetector(time_window_config=breakpoint_config.time_window)
            )

        if breakpoint_config.enable_status_conflict:
            self.detectors.append(StatusConflictDetector())

    def detect(self, timeline_entries: List[TimelineEntry]) -> List[Breakpoint]:
        """
        使用所有启用的检测器检测断点

        Args:
            timeline_entries: 时间线条目列表

        Returns:
            所有检测到的断点列表
        """
        all_breakpoints: List[Breakpoint] = []

        for detector in self.detectors:
            try:
                breakpoints = detector.detect(timeline_entries)
                all_breakpoints.extend(breakpoints)
            except Exception as e:
                # 某个检测器失败不影响其他检测器
                print(f"Detector {detector.__class__.__name__} failed: {e}")

        return all_breakpoints

    def deduplicate(self, breakpoints: List[Breakpoint]) -> List[Breakpoint]:
        """
        去除重复的断点

        Args:
            breakpoints: 断点列表

        Returns:
            去重后的断点列表
        """
        seen: Set[str] = set()
        unique: List[Breakpoint] = []

        for bp in breakpoints:
            # 创建唯一键
            key = self._breakpoint_key(bp)

            if key not in seen:
                seen.add(key)
                unique.append(bp)

        return unique

    def _breakpoint_key(self, bp: Breakpoint) -> str:
        """
        创建断点的唯一键

        Args:
            bp: 断点对象

        Returns:
            唯一键字符串
        """
        return (
            f"{bp.order_id}|"
            f"{bp.breakpoint_type.value}|"
            f"{bp.event_type}|"
            f"{bp.severity.value}"
        )

    def sort_by_severity(
        self,
        breakpoints: List[Breakpoint],
        reverse: bool = False,
    ) -> List[Breakpoint]:
        """
        按严重程度排序

        Args:
            breakpoints: 断点列表
            reverse: 是否降序（严重程度高的在前）- 默认 False 表示严重程度高（CRITICAL=0）排前面

        Returns:
            排序后的断点列表
        """
        severity_order = {
            Severity.CRITICAL: 0,
            Severity.ERROR: 1,
            Severity.WARNING: 2,
        }

        return sorted(
            breakpoints,
            key=lambda bp: severity_order.get(bp.severity, 999),
            reverse=reverse,
        )

    def filter_by_order_type(
        self,
        breakpoints: List[Breakpoint],
        order_type: str,
    ) -> List[Breakpoint]:
        """
        按医嘱类型筛选断点

        注意：断点本身不存储 order_type，需要在 TimelineEntry 层面预先筛选

        Args:
            breakpoints: 断点列表
            order_type: 医嘱类型

        Returns:
            筛选后的断点列表（原始列表的子集）
        """
        # 实际筛选需要在 TimelineEntry 层面进行
        # 此方法仅作接口保留
        return breakpoints

    def filter_by_breakpoint_type(
        self,
        breakpoints: List[Breakpoint],
        breakpoint_types: List[BreakpointType],
    ) -> List[Breakpoint]:
        """
        按断点类型筛选

        Args:
            breakpoints: 断点列表
            breakpoint_types: 要保留的断点类型列表

        Returns:
            筛选后的断点列表
        """
        return [
            bp for bp in breakpoints
            if bp.breakpoint_type in breakpoint_types
        ]

    def filter_by_severity(
        self,
        breakpoints: List[Breakpoint],
        severities: List[Severity],
    ) -> List[Breakpoint]:
        """
        按严重程度筛选

        Args:
            breakpoints: 断点列表
            severities: 要保留的严重程度列表

        Returns:
            筛选后的断点列表
        """
        return [
            bp for bp in breakpoints
            if bp.severity in severities
        ]

    def filter_by_order_id(
        self,
        breakpoints: List[Breakpoint],
        order_ids: List[str],
    ) -> List[Breakpoint]:
        """
        按医嘱ID筛选

        Args:
            breakpoints: 断点列表
            order_ids: 要保留的医嘱ID列表

        Returns:
            筛选后的断点列表
        """
        order_set = set(order_ids)
        return [bp for bp in breakpoints if bp.order_id in order_set]

    def get_statistics(
        self,
        breakpoints: List[Breakpoint],
    ) -> Dict:
        """
        获取断点统计信息

        Args:
            breakpoints: 断点列表

        Returns:
            统计信息字典
        """
        if not breakpoints:
            return {
                "total": 0,
                "by_type": {},
                "by_severity": {},
                "by_order": 0,
            }

        # 按类型统计
        by_type: Dict[str, int] = defaultdict(int)
        for bp in breakpoints:
            by_type[bp.breakpoint_type.value] += 1

        # 按严重程度统计
        by_severity: Dict[str, int] = defaultdict(int)
        for bp in breakpoints:
            by_severity[bp.severity.value] += 1

        # 有断点的医嘱数
        order_ids = {bp.order_id for bp in breakpoints}

        return {
            "total": len(breakpoints),
            "by_type": dict(by_type),
            "by_severity": dict(by_severity),
            "by_order": len(order_ids),
        }