import click
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text
from rich import print as rprint
from datetime import datetime
from ..config import ConfigManager
from ..models import DataStore, Announcement

console = Console()


@click.command()
@click.option("--circle", "-c", multiple=True, help="目标圈子 ID,可重复指定")
@click.option("--all-circles", "-a", is_flag=True, help="发送到所有圈子")
@click.option("--title", "-t", prompt="公告标题", help="公告标题")
@click.option("--content", "-m", help="公告内容,也可通过 --content-file 读取")
@click.option("--content-file", "-f", type=click.Path(exists=True), help="从文件读取公告内容")
@click.option("--send", "-s", is_flag=True, help="直接发送,不预览")
@click.option("--preview-count", "-n", type=int, default=3, help="预览发送给多少个测试用户")
def notice(circle, all_circles, title, content, content_file, send, preview_count):
    """向指定圈子发送公告预览"""
    config_mgr = ConfigManager()
    if not config_mgr.is_logged_in():
        rprint("[red]✗ 请先使用 login 命令登录[/red]")
        return
    
    store = DataStore(config_mgr)
    
    if content_file:
        with open(content_file, "r", encoding="utf-8") as f:
            content = f.read()
    
    if not content:
        content = click.edit(require_save=True, text="在这里输入公告内容...\n") or ""
    
    if not content.strip():
        rprint("[red]✗ 公告内容不能为空[/red]")
        return
    
    target_circles = []
    if all_circles:
        target_circles = list(store.circles.keys())
    elif circle:
        for cid in circle:
            if cid in store.circles:
                target_circles.append(cid)
            else:
                rprint(f"[yellow]⚠ 圈子 {cid} 不存在,已跳过[/yellow]")
    else:
        rprint("[yellow]⚠ 请指定目标圈子 (--circle 或 --all-circles)[/yellow]")
        return
    
    if not target_circles:
        rprint("[red]✗ 没有有效的目标圈子[/red]")
        return
    
    config = config_mgr.load_config()
    admin_name = config.username if config else "admin"
    
    preview_text = Text()
    preview_text.append("📢 " + title + "\n\n", style="bold magenta")
    preview_text.append(content + "\n\n")
    preview_text.append("— " + admin_name + " 管理员", style="dim italic")
    
    preview_panel = Panel(
        preview_text,
        title="📝 公告预览",
        border_style="magenta",
        padding=(1, 2)
    )
    console.print(preview_panel)
    
    table = Table(title="🎯 发送目标", show_lines=True)
    table.add_column("圈子 ID", style="cyan")
    table.add_column("圈子名称", style="magenta")
    table.add_column("成员数", justify="right", style="green")
    table.add_column("活跃用户", justify="right", style="yellow")
    
    active_users = store.get_active_users(days=7)
    for cid in target_circles:
        circle_posts = store.get_posts_by_circle(cid)
        circle_authors = set(p.author_id for p in circle_posts)
        circle_active = sum(1 for u in active_users if u.id in circle_authors)
        table.add_row(cid, store.circles[cid], str(len(circle_authors)), str(circle_active))
    
    console.print(table)
    
    if send:
        confirm = True
    else:
        confirm = click.confirm(f"是否向 {len(target_circles)} 个圈子发送此公告?", default=False)
    
    if confirm:
        now = datetime.now().isoformat()
        for cid in target_circles:
            announcement = Announcement(
                id=f"an{len(store.announcements) + 1:03d}",
                title=title,
                content=content,
                circle_id=cid,
                created_by=admin_name,
                created_at=now,
                is_published=True
            )
            store.announcements[announcement.id] = announcement
        
        store.save()
        
        console.print()
        success = Panel.fit(
            f"[bold green]✓ 公告已发送[/bold green]\n\n"
            f"标题: [cyan]{title}[/cyan]\n"
            f"目标圈子: [magenta]{len(target_circles)}[/magenta] 个\n"
            f"接收用户: [yellow]约 {len(active_users)}[/yellow] 人\n"
            f"发送时间: [blue]{now[:19].replace('T', ' ')}[/blue]",
            border_style="green"
        )
        console.print(success)
    else:
        rprint("[dim]ℹ 已取消发送[/dim]")
