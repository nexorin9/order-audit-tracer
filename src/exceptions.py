"""异常定义模块

定义项目特有的异常类型。
"""

from .data_adapter import DataAdapterException


class AlignmentException(Exception):
    """对齐失败异常"""

    def __init__(self, message: str, suggestion: str = ""):
        self.message = message
        self.suggestion = suggestion
        super().__init__(self.message)


class DetectionException(Exception):
    """检测失败异常"""

    def __init__(self, message: str, suggestion: str = ""):
        self.message = message
        self.suggestion = suggestion
        super().__init__(self.message)


def handle_cli_exception(e: Exception) -> None:
    """
    将异常转换为用户友好的错误信息

    Args:
        e: 捕获的异常
    """
    import click

    if isinstance(e, DataAdapterException):
        click.echo(f"数据加载失败: {e}", err=True)
        click.echo("建议: 请检查数据文件路径是否正确，或确认文件格式为 CSV/JSON", err=True)
    elif isinstance(e, AlignmentException):
        click.echo(f"时序对齐失败: {e}", err=True)
        if e.suggestion:
            click.echo(f"建议: {e.suggestion}", err=True)
    elif isinstance(e, DetectionException):
        click.echo(f"断点检测失败: {e}", err=True)
        if e.suggestion:
            click.echo(f"建议: {e.suggestion}", err=True)
    elif isinstance(e, FileNotFoundError):
        click.echo(f"文件未找到: {e}", err=True)
        click.echo("建议: 请检查文件路径是否正确", err=True)
    elif isinstance(e, PermissionError):
        click.echo(f"权限不足: {e}", err=True)
        click.echo("建议: 请检查文件读写权限", err=True)
    else:
        click.echo(f"未知错误: {e}", err=True)
        click.echo("建议: 如问题持续，请联系技术支持", err=True)