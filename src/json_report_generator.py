"""JSON 报告生成器"""

import json
from typing import List

from .report_generator import ReportGenerator


class JSONReportGenerator(ReportGenerator):
    """JSON 格式报告生成器"""

    def generate(
        self,
        timeline_entries: List,
        breakpoints: List,
        output_path: str,
    ) -> None:
        """
        生成 JSON 格式报告

        Args:
            timeline_entries: 时间线条目列表
            breakpoints: 断点列表
            output_path: 输出文件路径
        """
        self._ensure_output_dir(output_path)

        # 生成统计信息
        statistics = self._get_statistics(timeline_entries, breakpoints)

        # 构建报告结构
        report = {
            "summary": statistics,
            "timelines": [t.to_dict() for t in timeline_entries],
            "breakpoints": [bp.to_dict() for bp in breakpoints],
        }

        # 写入文件
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2, default=str)