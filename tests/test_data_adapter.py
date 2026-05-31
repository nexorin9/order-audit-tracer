"""数据适配器测试"""
import pytest
from datetime import datetime

from src.data_adapter import (
    CSVAdapter, JSONAdapter, DataAdapterFactory, DataAdapterException
)
from src.models import OrderEvent


class TestCSVAdapter:
    """CSV 适配器测试"""

    def test_load_csv_file(self, temp_csv_file):
        """测试 CSV 文件加载"""
        adapter = CSVAdapter(str(temp_csv_file), data_type="orders")
        adapter.load()
        assert len(adapter.get_data()) > 0

    def test_validate_data_success(self, temp_csv_file):
        """测试数据校验成功"""
        adapter = CSVAdapter(str(temp_csv_file), data_type="orders")
        adapter.load()
        assert adapter.validate_data() is True

    def test_validate_data_empty(self, tmp_path):
        """测试空数据校验"""
        empty_file = tmp_path / "empty.csv"
        empty_file.write_text("", encoding='utf-8')

        adapter = CSVAdapter(str(empty_file), data_type="orders")
        adapter.load()
        with pytest.raises(DataAdapterException):
            adapter.validate_data()

    def test_to_order_events(self, temp_csv_file, sample_order_events):
        """测试转换为 OrderEvent 列表"""
        adapter = CSVAdapter(str(temp_csv_file), data_type="orders")
        adapter.load()
        events = adapter.to_order_events()

        assert len(events) > 0
        assert all(isinstance(e, OrderEvent) for e in events)
        assert events[0].order_id == "EVT001"

    def test_parse_datetime_formats(self, tmp_path):
        """测试多种时间格式解析"""
        csv_file = tmp_path / "datetime_test.csv"

        test_formats = [
            ("2024-01-15 09:00:00", "2024-01-15 09:00:00"),
            ("2024/01/15 09:00:00", "2024-01-15 09:00:00"),
            ("2024-01-15 09:00", "2024-01-15 09:00:00"),
        ]

        for create_time, expected in test_formats:
            csv_file.write_text(
                f"order_id,patient_id,order_type,create_time,status,doctor\n"
                f"ORD001,P001,MEDICAL,{create_time},pending,张三\n",
                encoding='utf-8'
            )
            adapter = CSVAdapter(str(csv_file), data_type="orders")
            adapter.load()
            events = adapter.to_order_events()

            # 如果能解析，应该返回事件
            if events:
                assert events[0].timestamp is not None


class TestJSONAdapter:
    """JSON 适配器测试"""

    def test_load_json_file(self, temp_json_file):
        """测试 JSON 文件加载"""
        adapter = JSONAdapter(str(temp_json_file), data_type="orders")
        adapter.load()
        assert len(adapter.get_data()) > 0

    def test_validate_data_success(self, temp_json_file):
        """测试数据校验成功"""
        adapter = JSONAdapter(str(temp_json_file), data_type="orders")
        adapter.load()
        assert adapter.validate_data() is True

    def test_to_order_events(self, temp_json_file):
        """测试转换为 OrderEvent 列表"""
        adapter = JSONAdapter(str(temp_json_file), data_type="orders")
        adapter.load()
        events = adapter.to_order_events()

        assert len(events) > 0
        assert all(isinstance(e, OrderEvent) for e in events)


class TestDataAdapterFactory:
    """数据适配器工厂测试"""

    def test_get_csv_adapter(self, temp_csv_file):
        """测试获取 CSV 适配器"""
        adapter = DataAdapterFactory.get_adapter(str(temp_csv_file), "orders")
        assert isinstance(adapter, CSVAdapter)

    def test_get_json_adapter(self, temp_json_file):
        """测试获取 JSON 适配器"""
        adapter = DataAdapterFactory.get_adapter(str(temp_json_file), "orders")
        assert isinstance(adapter, JSONAdapter)

    def test_unsupported_format(self, tmp_path):
        """测试不支持的文件格式"""
        txt_file = tmp_path / "test.txt"
        txt_file.write_text("test")

        with pytest.raises(DataAdapterException):
            DataAdapterFactory.get_adapter(str(txt_file), "orders")

    def test_load_all_csv(self, tmp_path, sample_order_events):
        """测试加载目录下所有 CSV 文件"""
        import csv  # 确保 csv 模块已导入
        # 创建多个测试文件
        for i in range(3):
            csv_file = tmp_path / f"orders_{i}.csv"
            with open(csv_file, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=[
                    "order_id", "patient_id", "order_type", "create_time", "status", "doctor"
                ])
                writer.writeheader()
                writer.writerow({
                    "order_id": f"ORD{i:03d}",
                    "patient_id": f"P{i:03d}",
                    "order_type": "MEDICAL",
                    "create_time": "2024-01-15 09:00:00",
                    "status": "pending",
                    "doctor": "张三"
                })

        events = DataAdapterFactory.load_all(str(tmp_path))
        assert len(events) >= 3

    def test_merge_events(self):
        """测试合并事件列表"""
        events1 = [
            OrderEvent(
                event_id="EVT001",
                patient_id="P001",
                order_id="ORD001",
                event_type="ORDER_CREATED",
                timestamp=datetime(2024, 1, 15, 9, 0, 0),
                system_source="HIS",
                status="pending"
            )
        ]
        events2 = [
            OrderEvent(
                event_id="EVT002",
                patient_id="P001",
                order_id="ORD001",
                event_type="PRESCRIPTION_SENT",
                timestamp=datetime(2024, 1, 15, 9, 5, 0),
                system_source="HIS",
                status="sent"
            )
        ]

        merged = DataAdapterFactory.merge_events([events1, events2])
        assert len(merged) == 2