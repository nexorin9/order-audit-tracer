"""generate-config 子命令

生成默认配置文件。
"""

import click


@click.command(name="generate-config")
@click.option(
    "--output",
    "-o",
    type=click.Path(),
    default="config.yaml",
    help="输出文件路径",
)
@click.pass_context
def generate_config(
    ctx: click.Context,
    output: str,
) -> None:
    """
    生成默认配置文件
    """
    from .config import default_config

    try:
        default_config.to_yaml(output)
        click.echo(f"配置文件已生成: {output}")
    except Exception as e:
        click.echo(f"生成配置文件失败: {e}", err=True)
        raise click.Abort()


# 别名
generate_config_cmd = generate_config