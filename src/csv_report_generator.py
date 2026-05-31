"""CSV 报告生成器"""

import csv
from typing import List

from .report_generator import ReportGenerator


class CSVReportGenerator(ReportGenerator):
    """CSV 格式报告生成器"""

    def generate(
        self,
        timeline_entries: List,
        breakpoints: List,
        output_path: str,
    ) -> None:
        """
        生成 CSV 格式报告

        Args:
            timeline_entries: 时间线条目列表
            breakpoints: 断点列表
            output_path: 输出目录路径（将生成多个 CSV 文件）
        """
        self._ensure_output_dir(output_path)

        # 分离路径和文件名
        import os
        output_dir = os.path.dirname(output_path)
        base_name = os.path.splitext(os.path.basename(output_path))[0]

        # 生成断点 CSV
        breakpoints_path = os.path.join(output_dir, f"{base_name}_breakpoints.csv")
        self._write_breakpoints_csv(breakpoints, breakpoints_path)

        # 生成时间线 CSV
        timeline_path = os.path.join(output_dir, f"{base_name}_timelines.csv")
        self._write_timelines_csv(timeline_entries, timeline_path)

        # 生成统计 CSV
        stats_path = os.path.join(output_dir, f"{base_name}_statistics.csv")
        self._write_statistics_csv(timeline_entries, breakpoints, stats_path)

    def _write_breakpoints_csv(self, breakpoints: List, output_path: str) -> None:
        """写入断点 CSV"""
        with open(output_path, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)

            # 写入表头
            writer.writerow([
                "order_id", "event_type", "breakpoint_type", "severity",
                "expected_time", "actual_time", "description", "suggestion"
            ])

            # 写入数据
            for bp in breakpoints:
                writer.writerow([
                    bp.order_id,
                    bp.event_type,
                    bp.breakpoint_type.value,
                    bp.severity.value,
                    bp.expected_time.isoformat() if bp.expected_time else "",
                    bp.actual_time.isoformat() if bp.actual_time else "",
                    bp.description,
                    bp.suggestion,
                ])

    def _write_timelines_csv(self, timeline_entries: List, output_path: str) -> None:
        """写入时间线 CSV"""
        with open(output_path, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)

            # 写入表头
            writer.writerow([
                "order_id", "patient_id", "event_type", "timestamp",
                "system_source", "operator", "status", "breakpoint_count"
            ])

            # 写入数据
            for entry in timeline_entries:
                for event in entry.events:
                    writer.writerow([
                        entry.order_id,
                        entry.patient_id,
                        event.event_type,
                        event.timestamp.isoformat() if event.timestamp else "",
                        event.system_source,
                        event.operator or "",
                        event.status,
                        entry.get_breakpoint_count(),
                    ])

    def _write_statistics_csv(
        self,
        timeline_entries: List,
        breakpoints: List,
        output_path: str,
    ) -> None:
        """写入统计 CSV"""
        statistics = self._get_statistics(timeline_entries, breakpoints)

        with open(output_path, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)

            # 写入总体统计
            writer.writerow(["指标", "值"])
            writer.writerow(["总医嘱数", statistics["total_orders"]])
            writer.writerow(["总断点数", statistics["total_breakpoints"]])
            writer.writerow(["有断点医嘱数", statistics["orders_with_breakpoints"]])

            # 写入按类型统计
            writer.writerow([])
            writer.writerow(["断点类型", "数量"])
            for bp_type, count in statistics["breakpoint_by_type"].items():
                writer.writerow([bp_type, count])

            # 写入按严重程度统计
            writer.writerow([])
            writer.writerow(["严重程度", "数量"])
            for severity, count in statistics["breakpoint_by_severity"].items():
                writer.writerow([severity, count])