"""pytest 配置和共享 fixtures"""
import pytest
import csv
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Any

from src.models import OrderEvent, TimelineEntry, Breakpoint, BreakpointType, Severity
from src.data_adapter import CSVAdapter, JSONAdapter, DataAdapterFactory
from src.timeline_aligner import TimelineAligner, DetailedTimelineAligner


@pytest.fixture
def sample_order_event():
    """创建示例医嘱事件"""
    return OrderEvent(
        event_id="EVT001",
        patient_id="P001",
        order_id="ORD001",
        event_type="ORDER_CREATED",
        timestamp=datetime(2024, 1, 15, 9, 0, 0),
        system_source="HIS",
        operator="张三",
        status="pending"
    )


@pytest.fixture
def sample_order_events():
    """创建多个示例医嘱事件"""
    base_time = datetime(2024, 1, 15, 9, 0, 0)
    return [
        OrderEvent(
            event_id="EVT001",
            patient_id="P001",
            order_id="ORD001",
            event_type="ORDER_CREATED",
            timestamp=base_time,
            system_source="HIS",
            operator="张三",
            status="pending"
        ),
        OrderEvent(
            event_id="EVT002",
            patient_id="P001",
            order_id="ORD001",
            event_type="PRESCRIPTION_SENT",
            timestamp=base_time + timedelta(minutes=3),
            system_source="HIS",
            operator="张三",
            status="sent"
        ),
        OrderEvent(
            event_id="EVT003",
            patient_id="P001",
            order_id="ORD001",
            event_type="DISPENSED",
            timestamp=base_time + timedelta(minutes=15),
            system_source="药房",
            operator="李四",
            status="dispensed"
        ),
        OrderEvent(
            event_id="EVT004",
            patient_id="P001",
            order_id="ORD001",
            event_type="EXECUTED",
            timestamp=base_time + timedelta(minutes=25),
            system_source="护理",
            operator="王五",
            status="executed"
        ),
    ]


@pytest.fixture
def temp_csv_file(tmp_path, sample_order_events) -> Path:
    """创建临时 CSV 文件用于测试"""
    csv_file = tmp_path / "test_orders.csv"

    # 写入 CSV 数据
    with open(csv_file, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=[
            "order_id", "patient_id", "order_type", "create_time", "status", "doctor"
        ])
        writer.writeheader()
        for event in sample_order_events:
            writer.writerow({
                "order_id": event.event_id,
                "patient_id": event.patient_id,
                "order_type": "MEDICAL",
                "create_time": event.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
                "status": "pending",
                "doctor": event.operator
            })

    return csv_file


@pytest.fixture
def temp_json_file(tmp_path, sample_order_events) -> Path:
    """创建临时 JSON 文件用于测试"""
    json_file = tmp_path / "test_orders.json"

    data = []
    for event in sample_order_events:
        data.append({
            "event_id": event.event_id,
            "patient_id": event.patient_id,
            "order_id": event.order_id,
            "event_type": event.event_type,
            "timestamp": event.timestamp.isoformat(),
            "system_source": event.system_source,
            "operator": event.operator,
            "status": event.status
        })

    with open(json_file, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    return json_file


@pytest.fixture
def timeline_aligner():
    """创建时序对齐引擎实例"""
    return TimelineAligner()


@pytest.fixture
def detailed_timeline_aligner():
    """创建增强版时序对齐引擎实例"""
    return DetailedTimelineAligner()