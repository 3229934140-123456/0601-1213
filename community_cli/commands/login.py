import click
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich import print as rprint
from ..config import ConfigManager, UserConfig
from ..models import DataStore

console = Console()


@click.command()
@click.option("--username", "-u", prompt="用户名", help="管理员账号用户名")
@click.option("--token", "-t", prompt="访问令牌", hide_input=True, help="API 访问令牌")
@click.option("--community", "-c", help="选择默认社区 ID")
def login(username, token, community):
    """绑定管理员账号并选择社区"""
    config_mgr = ConfigManager()
    config = UserConfig(username=username, token=token, communities={})
    
    store = DataStore(config_mgr)
    
    if community:
        if community in store.circles:
            config.current_community = community
            config.communities[community] = store.circles[community]
            rprint(f"[green]✓ 已选择社区: {store.circles[community]} ({community})[/green]")
        else:
            rprint(f"[yellow]⚠ 社区 {community} 不存在，已跳过[/yellow]")
    else:
        table = Table(title="可用社区", show_lines=True)
        table.add_column("社区 ID", style="cyan")
        table.add_column("社区名称", style="magenta")
        table.add_column("帖子数", justify="right")
        table.add_column("成员数", justify="right")
        
        for cid, cname in store.circles.items():
            post_count = len(store.get_posts_by_circle(cid))
            user_count = len(store.users)
            table.add_row(cid, cname, str(post_count), str(user_count))
        
        console.print(table)
        
        selection = click.prompt("请选择社区 ID", type=str)
        if selection in store.circles:
            config.current_community = selection
            config.communities[selection] = store.circles[selection]
            rprint(f"[green]✓ 已选择社区: {store.circles[selection]} ({selection})[/green]")
        else:
            rprint(f"[red]✗ 无效的社区 ID[/red]")
            return
    
    config_mgr.save_config(config)
    
    panel = Panel.fit(
        f"[bold green]登录成功[/bold green]\n\n"
        f"用户名: [cyan]{username}[/cyan]\n"
        f"当前社区: [magenta]{config.communities.get(config.current_community, config.current_community)}[/magenta]\n\n"
        f"[dim]配置已保存到 ~/.community_cli/config.json[/dim]",
        border_style="green"
    )
    console.print(panel)
