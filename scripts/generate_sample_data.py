"""模拟数据生成器

生成医嘱闭环审计的模拟数据，包括：
- 50条正常医嘱
- 10条异常医嘱（覆盖所有断点类型）
"""

import csv
import random
from datetime import datetime, timedelta
from pathlib import Path


class SampleDataGenerator:
    """模拟数据生成器"""

    # 标准医嘱流程时间窗口（分钟）
    TIME_WINDOWS = {
        "ORDER_CREATED": 5,
        "PRESCRIPTION_SENT": 10,
        "PRESCRIPTION_CHECKED": 5,
        "DISPENSED": 15,
        "EXECUTED": 30,
        "RECORDED": 10,
    }

    def __init__(self, output_dir: str = "data/sample"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # 科室列表
        self.departments = ["心内科", "神经内科", "消化内科", "呼吸内科", "骨科", "普外科"]
        # 医生列表
        self.doctors = ["张医生", "李医生", "王医生", "刘医生", "陈医生", "赵医生"]
        # 护士列表
        self.nurses = ["王护士", "李护士", "赵护士", "刘护士", "陈护士"]
        # 药师列表
        self.dispensers = ["孙药师", "周药师", "吴药师"]

    def generate_orders(self, num_normal: int = 50, num_anomaly: int = 10):
        """生成医嘱数据"""
        orders = []

        # 生成正常医嘱
        base_time = datetime(2026, 6, 1, 8, 0, 0)
        for i in range(num_normal):
            order_id = f"ORD2026060100{i+1:03d}"
            patient_id = f"P{10001+i}"
            dept = random.choice(self.departments)
            doctor = random.choice(self.doctors)
            order_type = random.choice(["注射", "口服", "检查", "手术"])

            # 生成正常流程事件
            events = self._generate_normal_flow(
                order_id, patient_id, dept, doctor, order_type, base_time + timedelta(minutes=i*10)
            )
            orders.extend(events)

        # 生成异常医嘱
        for i in range(num_anomaly):
            order_id = f"ORD2026060101{i+1:03d}"
            patient_id = f"P{1051+i}"
            dept = random.choice(self.departments)
            doctor = random.choice(self.doctors)
            order_type = random.choice(["注射", "口服", "检查", "手术"])

            # 根据异常类型生成不同异常
            anomaly_type = i % 5
            events = self._generate_anomaly_flow(
                order_id, patient_id, dept, doctor, order_type,
                base_time + timedelta(minutes=(num_normal + i) * 10),
                anomaly_type
            )
            orders.extend(events)

        return orders

    def _generate_normal_flow(self, order_id, patient_id, dept, doctor, order_type, start_time):
        """生成正常医嘱流程"""
        events = []
        current_time = start_time

        # 1. 医嘱开立
        current_time = start_time
        events.append({
            "order_id": order_id,
            "patient_id": patient_id,
            "order_type": order_type,
            "create_time": current_time.strftime("%Y-%m-%d %H:%M:%S"),
            "status": "created",
            "doctor": doctor,
            "department": dept
        })

        # 2. 处方发送
        current_time += timedelta(minutes=random.randint(1, self.TIME_WINDOWS["ORDER_CREATED"]))
        events.append({
            "order_id": order_id,
            "patient_id": patient_id,
            "order_type": order_type,
            "create_time": current_time.strftime("%Y-%m-%d %H:%M:%S"),
            "status": "sent",
            "doctor": doctor,
            "department": dept
        })

        # 3. 处方核对
        current_time += timedelta(minutes=random.randint(1, self.TIME_WINDOWS["PRESCRIPTION_SENT"]))
        events.append({
            "order_id": order_id,
            "patient_id": patient_id,
            "order_type": order_type,
            "create_time": current_time.strftime("%Y-%m-%d %H:%M:%S"),
            "status": "checked",
            "doctor": doctor,
            "department": dept
        })

        # 4. 发药
        current_time += timedelta(minutes=random.randint(1, self.TIME_WINDOWS["PRESCRIPTION_CHECKED"]))
        events.append({
            "order_id": order_id,
            "patient_id": patient_id,
            "order_type": order_type,
            "create_time": current_time.strftime("%Y-%m-%d %H:%M:%S"),
            "status": "dispensed",
            "doctor": doctor,
            "department": dept
        })

        # 5. 执行
        current_time += timedelta(minutes=random.randint(5, self.TIME_WINDOWS["DISPENSED"]))
        events.append({
            "order_id": order_id,
            "patient_id": patient_id,
            "order_type": order_type,
            "create_time": current_time.strftime("%Y-%m-%d %H:%M:%S"),
            "status": "executed",
            "doctor": doctor,
            "department": dept
        })

        # 6. 记录
        current_time += timedelta(minutes=random.randint(1, self.TIME_WINDOWS["EXECUTED"]))
        events.append({
            "order_id": order_id,
            "patient_id": patient_id,
            "order_type": order_type,
            "create_time": current_time.strftime("%Y-%m-%d %H:%M:%S"),
            "status": "recorded",
            "doctor": doctor,
            "department": dept
        })

        return events

    def _generate_anomaly_flow(self, order_id, patient_id, dept, doctor, order_type, start_time, anomaly_type):
        """生成异常医嘱流程

        异常类型:
        0: 时间矛盾（下一环节时间早于上一环节）
        1: 缺失环节（缺少关键节点）
        2: 顺序异常（环节顺序不符合标准流程）
        3: 时间窗口异常（超过预设阈值）
        4: 状态矛盾（医嘱取消但已执行）
        """
        events = []

        if anomaly_type == 0:
            # 时间矛盾：发药时间早于处方发送时间
            events.append({
                "order_id": order_id,
                "patient_id": patient_id,
                "order_type": order_type,
                "create_time": start_time.strftime("%Y-%m-%d %H:%M:%S"),
                "status": "created",
                "doctor": doctor,
                "department": dept
            })
            events.append({
                "order_id": order_id,
                "patient_id": patient_id,
                "order_type": order_type,
                "create_time": (start_time + timedelta(minutes=15)).strftime("%Y-%m-%d %H:%M:%S"),
                "status": "sent",
                "doctor": doctor,
                "department": dept
            })
            # 发药时间倒填，早于发送时间
            events.append({
                "order_id": order_id,
                "patient_id": patient_id,
                "order_type": order_type,
                "create_time": (start_time + timedelta(minutes=10)).strftime("%Y-%m-%d %H:%M:%S"),
                "status": "dispensed",
                "doctor": doctor,
                "department": dept
            })

        elif anomaly_type == 1:
            # 缺失环节：缺少处方发送
            events.append({
                "order_id": order_id,
                "patient_id": patient_id,
                "order_type": order_type,
                "create_time": start_time.strftime("%Y-%m-%d %H:%M:%S"),
                "status": "created",
                "doctor": doctor,
                "department": dept
            })
            # 直接跳到发药，缺少 sent 和 checked
            events.append({
                "order_id": order_id,
                "patient_id": patient_id,
                "order_type": order_type,
                "create_time": (start_time + timedelta(minutes=20)).strftime("%Y-%m-%d %H:%M:%S"),
                "status": "dispensed",
                "doctor": doctor,
                "department": dept
            })
            events.append({
                "order_id": order_id,
                "patient_id": patient_id,
                "order_type": order_type,
                "create_time": (start_time + timedelta(minutes=30)).strftime("%Y-%m-%d %H:%M:%S"),
                "status": "executed",
                "doctor": doctor,
                "department": dept
            })

        elif anomaly_type == 2:
            # 顺序异常：先执行后发药
            events.append({
                "order_id": order_id,
                "patient_id": patient_id,
                "order_type": order_type,
                "create_time": start_time.strftime("%Y-%m-%d %H:%M:%S"),
                "status": "created",
                "doctor": doctor,
                "department": dept
            })
            events.append({
                "order_id": order_id,
                "patient_id": patient_id,
                "order_type": order_type,
                "create_time": (start_time + timedelta(minutes=20)).strftime("%Y-%m-%d %H:%M:%S"),
                "status": "executed",  # 执行在发药之前
                "doctor": doctor,
                "department": dept
            })
            events.append({
                "order_id": order_id,
                "patient_id": patient_id,
                "order_type": order_type,
                "create_time": (start_time + timedelta(minutes=10)).strftime("%Y-%m-%d %H:%M:%S"),
                "status": "dispensed",
                "doctor": doctor,
                "department": dept
            })

        elif anomaly_type == 3:
            # 时间窗口异常：开立到发药超过24小时
            events.append({
                "order_id": order_id,
                "patient_id": patient_id,
                "order_type": order_type,
                "create_time": start_time.strftime("%Y-%m-%d %H:%M:%S"),
                "status": "created",
                "doctor": doctor,
                "department": dept
            })
            events.append({
                "order_id": order_id,
                "patient_id": patient_id,
                "order_type": order_type,
                "create_time": (start_time + timedelta(hours=25)).strftime("%Y-%m-%d %H:%M:%S"),  # 超过24小时
                "status": "dispensed",
                "doctor": doctor,
                "department": dept
            })

        elif anomaly_type == 4:
            # 状态矛盾：医嘱取消但已执行
            events.append({
                "order_id": order_id,
                "patient_id": patient_id,
                "order_type": order_type,
                "create_time": start_time.strftime("%Y-%m-%d %H:%M:%S"),
                "status": "created",
                "doctor": doctor,
                "department": dept
            })
            events.append({
                "order_id": order_id,
                "patient_id": patient_id,
                "order_type": order_type,
                "create_time": (start_time + timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M:%S"),
                "status": "cancelled",
                "doctor": doctor,
                "department": dept
            })
            events.append({
                "order_id": order_id,
                "patient_id": patient_id,
                "order_type": order_type,
                "create_time": (start_time + timedelta(minutes=15)).strftime("%Y-%m-%d %H:%M:%S"),
                "status": "dispensed",
                "doctor": doctor,
                "department": dept
            })
            events.append({
                "order_id": order_id,
                "patient_id": patient_id,
                "order_type": order_type,
                "create_time": (start_time + timedelta(minutes=20)).strftime("%Y-%m-%d %H:%M:%S"),
                "status": "executed",  # 已取消但仍执行
                "doctor": doctor,
                "department": dept
            })

        return events

    def generate_dispense_data(self, orders):
        """生成药房发药数据"""
        dispense_records = []

        for order in orders:
            if order["status"] in ["dispensed", "executed", "recorded"]:
                # 找到对应的发药记录
                dispense_time = datetime.strptime(order["create_time"], "%Y-%m-%d %H:%M:%S")
                dispense_records.append({
                    "prescription_id": f"RX{order['order_id'][3:]}",
                    "order_id": order["order_id"],
                    "patient_id": order["patient_id"],
                    "dispense_time": dispense_time.strftime("%Y-%m-%d %H:%M:%S"),
                    "dispenser": random.choice(self.dispensers),
                    "status": "dispensed" if order["status"] in ["dispensed", "executed", "recorded"] else "pending"
                })

        return dispense_records

    def generate_execution_data(self, orders):
        """生成护理执行数据"""
        execution_records = []

        for order in orders:
            if order["status"] in ["executed", "recorded"]:
                execute_time = datetime.strptime(order["create_time"], "%Y-%m-%d %H:%M:%S")
                execution_records.append({
                    "execution_id": f"EXEC{order['order_id'][3:]}",
                    "order_id": order["order_id"],
                    "patient_id": order["patient_id"],
                    "execute_time": execute_time.strftime("%Y-%m-%d %H:%M:%S"),
                    "nurse": random.choice(self.nurses),
                    "result": "executed" if order["status"] in ["executed", "recorded"] else "pending"
                })

        return execution_records

    def save_to_csv(self, data, filename, fieldnames):
        """保存数据到CSV文件"""
        filepath = self.output_dir / filename
        with open(filepath, 'w', encoding='utf-8-sig', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(data)
        print(f"已生成: {filepath}")

    def run(self):
        """运行数据生成器"""
        print("开始生成模拟数据...")

        # 生成医嘱数据
        orders = self.generate_orders(num_normal=50, num_anomaly=10)
        self.save_to_csv(orders, "sample_orders.csv", [
            "order_id", "patient_id", "order_type", "create_time", "status", "doctor", "department"
        ])

        # 生成药房发药数据
        dispense_data = self.generate_dispense_data(orders)
        self.save_to_csv(dispense_data, "sample_dispense.csv", [
            "prescription_id", "order_id", "patient_id", "dispense_time", "dispenser", "status"
        ])

        # 生成护理执行数据
        execution_data = self.generate_execution_data(orders)
        self.save_to_csv(execution_data, "sample_execution.csv", [
            "execution_id", "order_id", "patient_id", "execute_time", "nurse", "result"
        ])

        print(f"数据生成完成！共生成 {len(orders)} 条医嘱记录")


if __name__ == "__main__":
    generator = SampleDataGenerator()
    generator.run()