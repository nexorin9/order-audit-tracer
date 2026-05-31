"""数据适配器模块

支持从多种格式（CSV、JSON）加载医嘱数据，并转换为统一的 OrderEvent 格式。
"""

import csv
import json
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Dict, Any

from .models import OrderEvent


class DataAdapterException(Exception):
    """数据适配器异常"""
    pass


class DataAdapter(ABC):
    """数据适配器基类"""

    def __init__(self, file_path: str):
        self.file_path = Path(file_path)
        self._raw_data: List[Dict[str, Any]] = []

    @abstractmethod
    def load(self) -> None:
        """加载数据文件"""
        pass

    @abstractmethod
    def validate_data(self) -> bool:
        """校验数据格式是否正确"""
        pass

    @abstractmethod
    def to_order_events(self) -> List[OrderEvent]:
        """将数据转换为统一的事件列表"""
        pass

    def get_data(self) -> List[Dict[str, Any]]:
        """获取原始数据"""
        return self._raw_data


class CSVAdapter(DataAdapter):
    """CSV 格式数据适配器

    支持三种数据源：
    - HIS 医嘱数据
    - 药房发药数据
    - 护理执行数据
    """

    def __init__(self, file_path: str, data_type: str = "orders"):
        """
        初始化 CSV 适配器

        Args:
            file_path: CSV 文件路径
            data_type: 数据类型
                - "orders": HIS 医嘱数据
                - "dispense": 药房发药数据
                - "execution": 护理执行数据
        """
        super().__init__(file_path)
        self.data_type = data_type
        self._required_columns: Dict[str, List[str]] = {
            "orders": ["order_id", "patient_id", "order_type", "create_time", "status"],
            "dispense": ["prescription_id", "order_id", "dispense_time", "dispenser", "status"],
            "execution": ["execution_id", "order_id", "execute_time", "nurse", "result"],
        }

    def load(self) -> None:
        """加载 CSV 文件"""
        try:
            with open(self.file_path, 'r', encoding='utf-8-sig') as f:
                reader = csv.DictReader(f)
                self._raw_data = list(reader)
        except FileNotFoundError:
            raise DataAdapterException(f"文件未找到: {self.file_path}")
        except csv.Error as e:
            raise DataAdapterException(f"CSV 解析错误: {e}")
        except Exception as e:
            raise DataAdapterException(f"加载文件失败: {e}")

    def validate_data(self) -> bool:
        """校验 CSV 数据格式"""
        if not self._raw_data:
            raise DataAdapterException(f"数据为空: {self.file_path}")

        required = self._required_columns.get(self.data_type, [])
        first_row = self._raw_data[0]

        missing_columns = [col for col in required if col not in first_row]
        if missing_columns:
            raise DataAdapterException(
                f"缺少必需列: {missing_columns}，当前列: {list(first_row.keys())}"
            )

        return True

    def to_order_events(self) -> List[OrderEvent]:
        """将 CSV 数据转换为 OrderEvent 列表"""
        events = []

        for row in self._raw_data:
            try:
                if self.data_type == "orders":
                    event = self._parse_order_event(row)
                elif self.data_type == "dispense":
                    event = self._parse_dispense_event(row)
                elif self.data_type == "execution":
                    event = self._parse_execution_event(row)
                else:
                    continue

                if event:
                    events.append(event)
            except Exception as e:
                # 跳过无效行，记录警告
                continue

        return events

    def _parse_order_event(self, row: Dict[str, str]) -> Optional[OrderEvent]:
        """解析 HIS 医嘱数据行"""
        try:
            timestamp = self._parse_datetime(row.get("create_time", ""))
            if timestamp is None:
                return None

            return OrderEvent(
                event_id=row.get("order_id", ""),
                patient_id=row.get("patient_id", ""),
                order_id=row.get("order_id", ""),
                event_type=self._normalize_event_type(row.get("status", "pending")),
                timestamp=timestamp,
                system_source="HIS",
                operator=row.get("doctor", None),
                status=row.get("status", "pending"),
            )
        except Exception:
            return None

    def _parse_dispense_event(self, row: Dict[str, str]) -> Optional[OrderEvent]:
        """解析药房发药数据行"""
        try:
            timestamp = self._parse_datetime(row.get("dispense_time", ""))
            if timestamp is None:
                return None

            return OrderEvent(
                event_id=row.get("prescription_id", ""),
                patient_id=row.get("patient_id", ""),
                order_id=row.get("order_id", ""),
                event_type=self._normalize_dispense_event_type(row.get("status", "pending")),
                timestamp=timestamp,
                system_source="药房",
                operator=row.get("dispenser", None),
                status=row.get("status", "pending"),
            )
        except Exception:
            return None

    def _parse_execution_event(self, row: Dict[str, str]) -> Optional[OrderEvent]:
        """解析护理执行数据行"""
        try:
            timestamp = self._parse_datetime(row.get("execute_time", ""))
            if timestamp is None:
                return None

            return OrderEvent(
                event_id=row.get("execution_id", ""),
                patient_id=row.get("patient_id", ""),
                order_id=row.get("order_id", ""),
                event_type=self._normalize_execution_event_type(row.get("result", "pending")),
                timestamp=timestamp,
                system_source="护理",
                operator=row.get("nurse", None),
                status=row.get("result", "pending"),
            )
        except Exception:
            return None

    def _parse_datetime(self, time_str: str) -> Optional[datetime]:
        """解析时间字符串为 datetime 对象"""
        if not time_str:
            return None

        formats = [
            "%Y-%m-%d %H:%M:%S",
            "%Y/%m/%d %H:%M:%S",
            "%Y-%m-%d %H:%M",
            "%Y/%m/%d %H:%M",
            "%Y-%m-%d",
            "%Y/%m/%d",
        ]

        for fmt in formats:
            try:
                return datetime.strptime(time_str.strip(), fmt)
            except ValueError:
                continue

        return None

    def _normalize_event_type(self, status: str) -> str:
        """将医嘱状态标准化为事件类型"""
        status_map = {
            "created": "ORDER_CREATED",
            "pending": "ORDER_PENDING",
            "sent": "PRESCRIPTION_SENT",
            "checked": "PRESCRIPTION_CHECKED",
            "dispensed": "DISPENSED",
            "executed": "EXECUTED",
            "recorded": "RECORDED",
            "cancelled": "ORDER_CANCELLED",
            "completed": "ORDER_COMPLETED",
        }
        return status_map.get(status.lower(), f"ORDER_{status.upper()}")

    def _normalize_dispense_event_type(self, status: str) -> str:
        """将药房发药状态标准化为事件类型"""
        status_map = {
            "pending": "DISPENSE_PENDING",
            "preparing": "DISPENSE_PREPARING",
            "ready": "DISPENSE_READY",
            "dispensed": "DISPENSED",
            "returned": "DISPENSE_RETURNED",
            "cancelled": "DISPENSE_CANCELLED",
        }
        return status_map.get(status.lower(), f"DISPENSE_{status.upper()}")

    def _normalize_execution_event_type(self, result: str) -> str:
        """将护理执行结果标准化为事件类型"""
        result_map = {
            "pending": "EXECUTION_PENDING",
            "ready": "EXECUTION_READY",
            "executed": "EXECUTED",
            "completed": "EXECUTION_COMPLETED",
            "skipped": "EXECUTION_SKIPPED",
            "cancelled": "EXECUTION_CANCELLED",
            "failed": "EXECUTION_FAILED",
        }
        return result_map.get(result.lower(), f"EXECUTION_{result.upper()}")


class DataAdapterFactory:
    """数据适配器工厂类

    根据文件路径自动选择合适的数据适配器
    """

    @staticmethod
    def get_adapter(file_path: str, data_type: str = "orders") -> DataAdapter:
        """
        根据文件扩展名返回对应的适配器

        Args:
            file_path: 数据文件路径
            data_type: 数据类型（orders/dispense/execution）

        Returns:
            CSVAdapter 或 JSONAdapter 实例

        Raises:
            DataAdapterException: 不支持的文件格式
        """
        path = Path(file_path)
        suffix = path.suffix.lower()

        if suffix == ".csv":
            return CSVAdapter(file_path, data_type)
        elif suffix == ".json":
            return JSONAdapter(file_path, data_type)
        else:
            raise DataAdapterException(
                f"不支持的文件格式: {suffix}，仅支持 .csv 和 .json"
            )

    @staticmethod
    def load_all(data_dir: str) -> List[OrderEvent]:
        """
        加载目录下所有数据文件

        Args:
            data_dir: 数据目录路径

        Returns:
            合并后的所有事件列表
        """
        data_path = Path(data_dir)
        if not data_path.exists() or not data_path.is_dir():
            raise DataAdapterException(f"数据目录无效: {data_dir}")

        all_events: List[OrderEvent] = []

        # 按文件类型加载
        type_mapping = {
            "orders": ["his_orders", "orders", "sample_orders"],
            "dispense": ["dispense", "pharmacy", "sample_dispense"],
            "execution": ["execution", "nursing", "sample_execution"],
        }

        for csv_file in data_path.glob("*.csv"):
            file_name = csv_file.stem.lower()
            detected_type = None

            for data_type, keywords in type_mapping.items():
                if any(kw in file_name for kw in keywords):
                    detected_type = data_type
                    break

            if detected_type is None:
                detected_type = "orders"

            try:
                adapter = DataAdapterFactory.get_adapter(str(csv_file), detected_type)
                adapter.load()
                events = adapter.to_order_events()
                all_events.extend(events)
            except Exception:
                continue

        for json_file in data_path.glob("*.json"):
            file_name = json_file.stem.lower()
            detected_type = None

            for data_type, keywords in type_mapping.items():
                if any(kw in file_name for kw in keywords):
                    detected_type = data_type
                    break

            if detected_type is None:
                detected_type = "orders"

            try:
                adapter = DataAdapterFactory.get_adapter(str(json_file), detected_type)
                adapter.load()
                events = adapter.to_order_events()
                all_events.extend(events)
            except Exception:
                continue

        return all_events

    @staticmethod
    def merge_events(events_list: List[List[OrderEvent]]) -> List[OrderEvent]:
        """
        合并多个事件列表并去重

        Args:
            events_list: 多个事件列表

        Returns:
            合并并去重后的事件列表
        """
        merged: Dict[str, OrderEvent] = {}

        for events in events_list:
            for event in events:
                key = (
                    event.event_id,
                    event.order_id,
                    event.event_type,
                    event.timestamp,
                )
                if key not in merged:
                    merged[key] = event

        result = list(merged.values())
        result.sort(key=lambda e: e.timestamp)
        return result


class JSONAdapter(DataAdapter):
    """JSON 格式数据适配器"""

    def __init__(self, file_path: str, data_type: str = "orders"):
        super().__init__(file_path)
        self.data_type = data_type

    def load(self) -> None:
        """加载 JSON 文件"""
        try:
            with open(self.file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                if isinstance(data, list):
                    self._raw_data = data
                elif isinstance(data, dict):
                    self._raw_data = [data]
                else:
                    raise DataAdapterException("JSON 数据格式无效")
        except FileNotFoundError:
            raise DataAdapterException(f"文件未找到: {self.file_path}")
        except json.JSONDecodeError as e:
            raise DataAdapterException(f"JSON 解析错误: {e}")
        except Exception as e:
            raise DataAdapterException(f"加载文件失败: {e}")

    def validate_data(self) -> bool:
        """校验 JSON 数据格式"""
        if not self._raw_data:
            raise DataAdapterException(f"数据为空: {self.file_path}")

        required_fields = ["event_id", "order_id", "timestamp"]
        first_row = self._raw_data[0]

        missing = [f for f in required_fields if f not in first_row]
        if missing:
            raise DataAdapterException(f"缺少必需字段: {missing}")

        return True

    def to_order_events(self) -> List[OrderEvent]:
        """将 JSON 数据转换为 OrderEvent 列表"""
        events = []

        for row in self._raw_data:
            try:
                timestamp = self._parse_datetime(row.get("timestamp", ""))
                if timestamp is None:
                    continue

                event = OrderEvent(
                    event_id=row.get("event_id", ""),
                    patient_id=row.get("patient_id", ""),
                    order_id=row.get("order_id", ""),
                    event_type=row.get("event_type", "UNKNOWN"),
                    timestamp=timestamp,
                    system_source=row.get("system_source", "UNKNOWN"),
                    operator=row.get("operator", None),
                    status=row.get("status", "pending"),
                )
                events.append(event)
            except Exception:
                continue

        return events

    def _parse_datetime(self, time_str: str) -> Optional[datetime]:
        """解析时间字符串为 datetime 对象"""
        if not time_str:
            return None

        formats = [
            "%Y-%m-%d %H:%M:%S",
            "%Y/%m/%d %H:%M:%S",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%dT%H:%M:%S.%f",
            "%Y-%m-%d",
        ]

        for fmt in formats:
            try:
                return datetime.strptime(time_str.strip(), fmt)
            except ValueError:
                continue

        return None