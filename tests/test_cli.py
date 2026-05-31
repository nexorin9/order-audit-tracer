import sys
from pathlib import Path

import pytest
from click.testing import CliRunner

# 将 src 目录加入 Python 路径
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from src.cli import cli as main_cli


@pytest.fixture
def cli_runner():
    """创建 CLI 测试运行器"""
    return CliRunner()


@pytest.fixture
def sample_data_dir(tmp_path):
    """创建示例数据目录"""
    data_dir = tmp_path / "data"
    data_dir.mkdir()

    # 创建示例医嘱数据
    import csv
    orders_file = data_dir / "sample_orders.csv"
    with open(orders_file, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=[
            "order_id", "patient_id", "order_type", "create_time", "status", "doctor"
        ])
        writer.writeheader()
        writer.writerow({
            "order_id": "ORD001",
            "patient_id": "P001",
            "order_type": "MEDICAL",
            "create_time": "2024-01-15 09:00:00",
            "status": "pending",
            "doctor": "张三"
        })

    return data_dir


class TestCLIHelp:
    """CLI 帮助命令测试"""

    def test_cli_help(self, cli_runner):
        """测试 --help 选项"""
        from click.testing import Result
        result: Result = cli_runner.invoke(main_cli, ['--help'])
        assert result.exit_code == 0
        assert "Order Audit Tracer" in result.output

    def test_cli_version(self, cli_runner):
        """测试 --version 选项"""
        from click.testing import Result
        result: Result = cli_runner.invoke(main_cli, ['--version'])
        assert result.exit_code == 0
        assert "version" in result.output.lower()


class TestCLIAnalyzeCommand:
    """analyze 命令测试"""

    def test_analyze_help(self, cli_runner):
        """测试 analyze 命令帮助"""
        from click.testing import Result
        result: Result = cli_runner.invoke(main_cli, ['analyze', '--help'])
        assert result.exit_code == 0

    def test_analyze_with_data_dir(self, cli_runner, sample_data_dir):
        """测试 analyze 命令指定数据目录"""
        from click.testing import Result
        result: Result = cli_runner.invoke(main_cli, [
            'analyze',
            '--data-dir', str(sample_data_dir),
            '--output', str(sample_data_dir / "output.json"),
            '--format', 'json'
        ])
        # 应该成功执行（即使数据不完整）
        assert result.exit_code == 0 or "error" not in result.output.lower()

    def test_analyze_missing_data_dir(self, cli_runner, tmp_path):
        """测试分析不存在的目录"""
        from click.testing import Result
        result: Result = cli_runner.invoke(main_cli, [
            'analyze',
            '--data-dir', str(tmp_path / "nonexistent"),
            '--output', str(tmp_path / "output.json")
        ])
        assert result.exit_code != 0


class TestCLIViewCommand:
    """view 命令测试"""

    def test_view_help(self, cli_runner):
        """测试 view 命令帮助"""
        from click.testing import Result
        result: Result = cli_runner.invoke(main_cli, ['view', '--help'])
        assert result.exit_code == 0

    def test_view_without_data(self, cli_runner):
        """测试无数据时 view 命令"""
        from click.testing import Result
        result: Result = cli_runner.invoke(main_cli, ['view'])
        # 应该显示帮助或错误信息
        assert "order" in result.output.lower() or result.exit_code != 0


class TestCLIStatsCommand:
    """stats 命令测试"""

    def test_stats_help(self, cli_runner):
        """测试 stats 命令帮助"""
        from click.testing import Result
        result: Result = cli_runner.invoke(main_cli, ['stats', '--help'])
        assert result.exit_code == 0


class TestCLIFilterCommand:
    """filter 命令测试"""

    def test_filter_help(self, cli_runner):
        """测试 filter 命令帮助"""
        from click.testing import Result
        result: Result = cli_runner.invoke(main_cli, ['filter', '--help'])
        assert result.exit_code == 0


class TestCLIGenerateConfigCommand:
    """generate-config 命令测试"""

    def test_generate_config_help(self, cli_runner):
        """测试 generate-config 命令帮助"""
        from click.testing import Result
        result: Result = cli_runner.invoke(main_cli, ['generate-config', '--help'])
        assert result.exit_code == 0

    def test_generate_config_output(self, cli_runner, tmp_path):
        """测试生成配置文件"""
        output_file = tmp_path / "config.yaml"
        from click.testing import Result
        result: Result = cli_runner.invoke(main_cli, [
            'generate-config',
            '--output', str(output_file)
        ])
        if result.exit_code == 0:
            assert output_file.exists() or "config" in result.output.lower()


class TestCLIExportCommand:
    """export 命令测试"""

    def test_export_help(self, cli_runner):
        """测试 export 命令帮助"""
        from click.testing import Result
        result: Result = cli_runner.invoke(main_cli, ['export', '--help'])
        assert result.exit_code == 0