import click
import sys
import io
from rich.console import Console
from rich.panel import Panel
from rich import print as rprint
from . import __version__
from .commands.login import login
from .commands.scan import scan
from .commands.tag import tag
from .commands.pin import pin
from .commands.mute import mute
from .commands.export import export
from .commands.notice import notice
from .commands.clean import clean
from .commands.stat import stat
from .commands.review import review
from .config import ConfigManager

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

console = Console()


@click.group(
    context_settings={"help_option_names": ["-h", "--help"]},
    invoke_without_command=True
)
@click.version_option(__version__, "-v", "--version")
@click.pass_context
def main(ctx):
    """社区管理员命令行工具 - 批量整理群组内容
    
    提供 10 个核心命令:
    \b
    * login   绑定账号和选择社区
    * scan    扫描新帖、评论、举报
    * tag     按关键词给话题打标签
    * pin     批量置顶或取消精华
    * mute    对成员限时禁言并写原因
    * export  导出成员、活跃度和违规记录(支持报表模式)
    * notice  公告管理:发送、草稿箱、发送记录
    * clean   查找重复帖、过期活动和无效邀请
    * stat    输出互动趋势、热门作者和待处理清单
    * review  交互式审核队列,汇总待处理项并逐条审核
    """
    if ctx.invoked_subcommand is None:
        config_mgr = ConfigManager()
        login_status = "[green]已登录[/green]" if config_mgr.is_logged_in() else "[red]未登录[/red]"
        community = config_mgr.get_current_community()
        community_name = config_mgr.get_community_name(community) if community else "未选择"
        
        banner = Panel.fit(
            f"[bold cyan]社区管理员 CLI 工具[/bold cyan] v{__version__}\n\n"
            f"登录状态: {login_status}\n"
            f"当前社区: [magenta]{community_name}[/magenta]\n\n"
            f"使用 [yellow]--help[/yellow] 查看所有命令\n"
            f"或 [yellow]community-cli <command> --help[/yellow] 查看命令详情",
            border_style="cyan"
        )
        console.print(banner)


main.add_command(login)
main.add_command(scan)
main.add_command(tag)
main.add_command(pin)
main.add_command(mute)
main.add_command(export)
main.add_command(notice)
main.add_command(clean)
main.add_command(stat)
main.add_command(review)


if __name__ == "__main__":
    main()
