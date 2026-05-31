"""缺失环节检测器

检测关键节点缺失，如无处方发送、无发药记录等。
"""

from typing import List, Set

from .breakpoint_detector import BreakpointDetector
from .models import TimelineEntry, Breakpoint, BreakpointType, Severity, OrderEvent
from .timeline_aligner import get_expected_flow


# 致命缺失：这些环节缺失会导致流程无法完成
FATAL_MISSING_STEPS = {
    "ORDER_CREATED",      # 无医嘱开立，整个流程无法开始
    "DISPENSED",          # 无发药，无法执行
    "EXECUTED",           # 无执行，医嘱未完成
}

# 非致命缺失：这些环节缺失不会阻止流程完成，但应引起注意
NON_FATAL_MISSING_STEPS = {
    "PRESCRIPTION_SENT",  # 处方未发送，可能已直接执行
    "PRESCRIPTION_CHECKED",  # 处方未核对，可能已豁免
    "RECORDED",           # 记录缺失，可能稍后补录
}


class MissingStepDetector(BreakpointDetector):
    """缺失环节检测器

    检测医嘱时间线中关键节点的缺失情况。
    区分致命缺失（流程无法完成）和非致命缺失（流程可继续但不规范）。
    """

    def detect(self, timeline_entries: List[TimelineEntry]) -> List[Breakpoint]:
        """
        检测缺失环节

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

            # 获取实际存在的环节
            existing_types = {e.event_type for e in entry.events if e.status != "missing"}

            # 检查缺失环节
            for step in expected_flow:
                if step not in existing_types:
                    # 判断是否为致命缺失
                    is_fatal = step in FATAL_MISSING_STEPS

                    bp = self._create_breakpoint(
                        order_id=entry.order_id,
                        event_type=step,
                        breakpoint_type=BreakpointType.MISSING_STEP,
                        severity=Severity.CRITICAL if is_fatal else Severity.WARNING,
                        expected_time=None,
                        actual_time=None,
                        description=(
                            f"缺失环节：{step} "
                            f"({'致命' if is_fatal else '非致命'})"
                        ),
                        suggestion=(
                            self._get_suggestion(step, is_fatal)
                        ),
                    )
                    breakpoints.append(bp)

        return breakpoints

    def _get_suggestion(self, step: str, is_fatal: bool) -> str:
        """
        根据缺失环节获取处理建议

        Args:
            step: 缺失的环节类型
            is_fatal: 是否为致命缺失

        Returns:
            处理建议
        """
        suggestions = {
            "ORDER_CREATED": (
                "【致命】医嘱开立记录缺失，请核查：\n"
                "1. 是否存在手工录入的医嘱未进入系统\n"
                "2. 数据接口是否正常"
            ),
            "PRESCRIPTION_SENT": (
                "【非致命】处方发送记录缺失，可能原因：\n"
                "1. 急诊情况下直接执行\n"
                "2. 口服药等直接发给患者\n"
                "3. 数据传输延迟"
            ),
            "PRESCRIPTION_CHECKED": (
                "【非致命】处方核对记录缺失，可能原因：\n"
                "1. 简化流程中的豁免核对\n"
                "2. 核对记录未及时录入"
            ),
            "DISPENSED": (
                "【致命】发药记录缺失，请核查：\n"
                "1. 是否存在未缴费就发药的情况\n"
                "2. 发药系统接口是否正常"
            ),
            "EXECUTED": (
                "【致命】执行记录缺失，医嘱未完成，请立即核查：\n"
                "1. 患者是否已执行该医嘱\n"
                "2. 执行记录是否未录入"
            ),
            "RECORDED": (
                "【非致命】记录环节缺失，可能原因：\n"
                "1. 记录延迟录入\n"
                "2. 归档前补录"
            ),
        }

        base_suggestion = suggestions.get(step, "请检查该环节的录入情况")
        if is_fatal:
            return base_suggestion
        else:
            return f"【提示】{base_suggestion}"