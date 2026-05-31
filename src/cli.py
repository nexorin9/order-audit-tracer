"""CLI 模块

提供命令行接口，支持 analyze、view、stats、filter 等子命令。
"""

import sys
from typing import Optional

import click

from .config import default_config


@click.group()
@click.version_option(version="0.1.0")
@click.option(
    "--config",
    type=click.Path(exists=True),
    help="指定配置文件路径",
)
@click.option(
    "--verbose",
    "-v",
    is_flag=True,
    help="显示详细日志",
)
@click.option(
    "--quiet",
    "-q",
    is_flag=True,
    help="静默模式，只显示错误",
)
@click.pass_context
def cli(
    ctx: click.Context,
    config: Optional[str],
    verbose: bool,
    quiet: bool,
) -> None:
    """
    Order Audit Tracer - 医嘱闭环审计痕迹对比系统

    将HIS医嘱、药房发药、护理执行记录时间线自动对齐，
    标出异常断点供人工复核。纯规则引擎，不依赖LLM。
    """
    # 设置日志级别
    if verbose:
        import logging
        logging.getLogger().setLevel(logging.DEBUG)

    if quiet:
        import logging
        logging.getLogger().setLevel(logging.ERROR)

    # 存储配置到 context
    ctx.ensure_object(dict)

    if config:
        # 从配置文件加载
        try:
            ctx.obj["config"] = default_config.from_yaml(config)
        except Exception as e:
            click.echo(f"加载配置文件失败: {e}", err=True)
            sys.exit(1)
    else:
        ctx.obj["config"] = default_config


# 延迟导入子命令，避免循环依赖
def _import_subcommands():
    # 这些导入在函数内进行，避免循环依赖
    pass


# 注册子命令
from .cli_analyze import analyze
from .cli_view import view
from .cli_stats import stats
from .cli_filter import filter_cmd
from .cli_export import export
from .cli_generate_config import generate_config

cli.add_command(analyze)
cli.add_command(view)
cli.add_command(stats)
cli.add_command(filter_cmd, name="filter")
cli.add_command(export)
cli.add_command(generate_config, name="generate-config")


def main():
    """CLI 入口函数"""
    cli(obj={})


if __name__ == "__main__":
    main()