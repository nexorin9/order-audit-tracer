"""HTML 报告生成器"""

import os
from typing import List

from .report_generator import ReportGenerator


class HTMLReportGenerator(ReportGenerator):
    """HTML 格式报告生成器"""

    def generate(
        self,
        timeline_entries: List,
        breakpoints: List,
        output_path: str,
    ) -> None:
        """
        生成 HTML 格式报告

        Args:
            timeline_entries: 时间线条目列表
            breakpoints: 断点列表
            output_path: 输出文件路径
        """
        self._ensure_output_dir(output_path)

        statistics = self._get_statistics(timeline_entries, breakpoints)

        html_content = self._build_html(statistics, timeline_entries, breakpoints)

        with open(output_path, "w", encoding="utf-8") as f:
            f.write(html_content)

    def _build_html(self, statistics, timeline_entries, breakpoints) -> str:
        """构建 HTML 内容"""
        html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>医嘱审计追踪报告</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            margin: 0;
            padding: 20px;
            background-color: #f5f5f5;
        }}
        .container {{
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            padding: 20px;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        h1 {{
            color: #333;
            border-bottom: 2px solid #007bff;
            padding-bottom: 10px;
        }}
        h2 {{
            color: #555;
            margin-top: 30px;
        }}
        .summary {{
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 15px;
            margin: 20px 0;
        }}
        .summary-card {{
            background: #f8f9fa;
            padding: 15px;
            border-radius: 5px;
            border-left: 4px solid #007bff;
        }}
        .summary-card h3 {{
            margin: 0 0 10px 0;
            color: #666;
            font-size: 14px;
        }}
        .summary-card .value {{
            font-size: 24px;
            font-weight: bold;
            color: #333;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin: 20px 0;
        }}
        th, td {{
            padding: 12px;
            text-align: left;
            border-bottom: 1px solid #ddd;
        }}
        th {{
            background-color: #007bff;
            color: white;
            font-weight: 600;
        }}
        tr:hover {{
            background-color: #f5f5f5;
        }}
        .severity-critical {{
            color: #dc3545;
            font-weight: bold;
        }}
        .severity-error {{
            color: #fd7e14;
            font-weight: bold;
        }}
        .severity-warning {{
            color: #ffc107;
        }}
        .timeline {{
            background: #f8f9fa;
            padding: 15px;
            border-radius: 5px;
            margin: 10px 0;
        }}
        .timeline-event {{
            padding: 5px 10px;
            margin: 5px 0;
            border-left: 3px solid #007bff;
            background: white;
        }}
        .timeline-event.missing {{
            border-left-color: #ffc107;
            color: #856404;
        }}
        .timeline-event.error {{
            border-left-color: #dc3545;
            background: #fff5f5;
        }}
        @media print {{
            body {{
                background: white;
            }}
            .container {{
                box-shadow: none;
            }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <h1>医嘱审计追踪报告</h1>

        <div class="summary">
            <div class="summary-card">
                <h3>总医嘱数</h3>
                <div class="value">{statistics['total_orders']}</div>
            </div>
            <div class="summary-card">
                <h3>总断点数</h3>
                <div class="value">{statistics['total_breakpoints']}</div>
            </div>
            <div class="summary-card">
                <h3>有断点医嘱数</h3>
                <div class="value">{statistics['orders_with_breakpoints']}</div>
            </div>
        </div>

        <h2>断点统计</h2>
        <table>
            <thead>
                <tr>
                    <th>类型</th>
                    <th>数量</th>
                </tr>
            </thead>
            <tbody>
"""

        for bp_type, count in statistics["breakpoint_by_type"].items():
            html += f"                <tr><td>{bp_type}</td><td>{count}</td></tr>\n"

        html += """            </tbody>
        </table>

        <h2>断点详情</h2>
        <table>
            <thead>
                <tr>
                    <th>医嘱ID</th>
                    <th>类型</th>
                    <th>事件</th>
                    <th>严重程度</th>
                    <th>描述</th>
                    <th>建议</th>
                </tr>
            </thead>
            <tbody>
"""

        for bp in breakpoints:
            severity_class = f"severity-{bp.severity.value}"
            html += f"""                <tr>
                    <td>{bp.order_id}</td>
                    <td>{bp.breakpoint_type.value}</td>
                    <td>{bp.event_type}</td>
                    <td class="{severity_class}">{bp.severity.value}</td>
                    <td>{bp.description}</td>
                    <td>{bp.suggestion}</td>
                </tr>
"""

        html += """            </tbody>
        </table>

        <h2>时间线详情</h2>
"""

        for entry in timeline_entries[:20]:  # 只显示前20条
            html += f"""
        <div class="timeline">
            <strong>医嘱: {entry.order_id}</strong> (患者: {entry.patient_id}, 状态: {entry.status})
"""
            for event in entry.events:
                event_class = "timeline-event"
                if event.status == "missing":
                    event_class += " missing"
                    event_str = f"{event.event_type} (缺失)"
                else:
                    event_str = event.event_type

                html += f"""            <div class="{event_class}">
                {event_str} @ {event.timestamp.strftime('%Y-%m-%d %H:%M:%S')} - {event.system_source}
            </div>
"""
            html += "        </div>\n"

        html += """    </div>
</body>
</html>
"""
        return html