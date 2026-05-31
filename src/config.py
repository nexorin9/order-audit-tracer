"""Configuration module for Order Audit Tracer."""

from dataclasses import dataclass, field
from typing import Dict, List, Optional
import os


@dataclass
class TimeWindowConfig:
    """时间窗口配置"""
    # 各环节期望时间窗口（分钟）
    order_to_prescription: int = 5  # 医嘱开立 -> 处方发送
    prescription_to_check: int = 10  # 处方发送 -> 处方核对
    check_to_dispense: int = 15  # 处方核对 -> 发药
    dispense_to_execute: int = 10  # 发药 -> 执行
    execute_to_record: int = 5  # 执行 -> 记录

    # 告警阈值（超过此时间触发 WARNING）
    warning_multiplier: float = 1.5
    # 错误阈值（超过此时间触发 ERROR）
    error_multiplier: float = 2.0
    # 严重告警阈值（超过此时间触发 CRITICAL）
    critical_multiplier: float = 3.0


@dataclass
class BreakpointConfig:
    """断点检测规则配置"""
    # 是否启用各类检测器
    enable_time_contradiction: bool = True
    enable_missing_step: bool = True
    enable_order_anomaly: bool = True
    enable_time_window: bool = True
    enable_status_conflict: bool = True

    # 严重程度阈值
    time_window: TimeWindowConfig = field(default_factory=TimeWindowConfig)


@dataclass
class OutputConfig:
    """输出配置"""
    output_dir: str = "output"
    default_format: str = "json"
    json_indent: int = 2
    csv_encoding: str = "utf-8-sig"


@dataclass
class LogConfig:
    """日志配置"""
    log_dir: str = "logs"
    log_level: str = "INFO"  # DEBUG, INFO, WARNING, ERROR
    log_file: str = "order-audit-tracer.log"
    console_output: bool = True


@dataclass
class Config:
    """主配置类"""
    # 数据源配置
    supported_formats: List[str] = field(default_factory=lambda: ["csv", "json"])

    # 断点检测配置
    breakpoint: BreakpointConfig = field(default_factory=BreakpointConfig)

    # 输出配置
    output: OutputConfig = field(default_factory=OutputConfig)

    # 日志配置
    log: LogConfig = field(default_factory=LogConfig)

    @classmethod
    def from_dict(cls, config_dict: Dict) -> "Config":
        """从字典创建配置"""
        breakpoint_config = config_dict.get("breakpoint", {})
        time_window_config = breakpoint_config.get("time_window", {})

        return cls(
            breakpoint=BreakpointConfig(
                enable_time_contradiction=breakpoint_config.get("enable_time_contradiction", True),
                enable_missing_step=breakpoint_config.get("enable_missing_step", True),
                enable_order_anomaly=breakpoint_config.get("enable_order_anomaly", True),
                enable_time_window=breakpoint_config.get("enable_time_window", True),
                enable_status_conflict=breakpoint_config.get("enable_status_conflict", True),
                time_window=TimeWindowConfig(
                    order_to_prescription=time_window_config.get("order_to_prescription", 5),
                    prescription_to_check=time_window_config.get("prescription_to_check", 10),
                    check_to_dispense=time_window_config.get("check_to_dispense", 15),
                    dispense_to_execute=time_window_config.get("dispense_to_execute", 10),
                    execute_to_record=time_window_config.get("execute_to_record", 5),
                    warning_multiplier=time_window_config.get("warning_multiplier", 1.5),
                    error_multiplier=time_window_config.get("error_multiplier", 2.0),
                    critical_multiplier=time_window_config.get("critical_multiplier", 3.0),
                )
            ),
            output=OutputConfig(
                output_dir=config_dict.get("output", {}).get("output_dir", "output"),
                default_format=config_dict.get("output", {}).get("default_format", "json"),
                json_indent=config_dict.get("output", {}).get("json_indent", 2),
                csv_encoding=config_dict.get("output", {}).get("csv_encoding", "utf-8-sig"),
            ),
            log=LogConfig(
                log_dir=config_dict.get("log", {}).get("log_dir", "logs"),
                log_level=config_dict.get("log", {}).get("log_level", "INFO"),
                log_file=config_dict.get("log", {}).get("log_file", "order-audit-tracer.log"),
                console_output=config_dict.get("log", {}).get("console_output", True),
            )
        )

    @classmethod
    def from_yaml(cls, yaml_path: str) -> "Config":
        """从 YAML 文件加载配置"""
        import yaml
        with open(yaml_path, 'r', encoding='utf-8') as f:
            config_dict = yaml.safe_load(f)
        return cls.from_dict(config_dict or {})

    def to_yaml(self, yaml_path: str) -> None:
        """保存配置到 YAML 文件"""
        import yaml
        config_dict = {
            "breakpoint": {
                "enable_time_contradiction": self.breakpoint.enable_time_contradiction,
                "enable_missing_step": self.breakpoint.enable_missing_step,
                "enable_order_anomaly": self.breakpoint.enable_order_anomaly,
                "enable_time_window": self.breakpoint.enable_time_window,
                "enable_status_conflict": self.breakpoint.enable_status_conflict,
                "time_window": {
                    "order_to_prescription": self.breakpoint.time_window.order_to_prescription,
                    "prescription_to_check": self.breakpoint.time_window.prescription_to_check,
                    "check_to_dispense": self.breakpoint.time_window.check_to_dispense,
                    "dispense_to_execute": self.breakpoint.time_window.dispense_to_execute,
                    "execute_to_record": self.breakpoint.time_window.execute_to_record,
                    "warning_multiplier": self.breakpoint.time_window.warning_multiplier,
                    "error_multiplier": self.breakpoint.time_window.error_multiplier,
                    "critical_multiplier": self.breakpoint.time_window.critical_multiplier,
                }
            },
            "output": {
                "output_dir": self.output.output_dir,
                "default_format": self.output.default_format,
                "json_indent": self.output.json_indent,
                "csv_encoding": self.output.csv_encoding,
            },
            "log": {
                "log_dir": self.log.log_dir,
                "log_level": self.log.log_level,
                "log_file": self.log.log_file,
                "console_output": self.log.console_output,
            }
        }
        with open(yaml_path, 'w', encoding='utf-8') as f:
            yaml.dump(config_dict, f, allow_unicode=True)


# 全局默认配置实例
default_config = Config()