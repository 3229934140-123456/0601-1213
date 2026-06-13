import click
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn
from rich import print as rprint
from datetime import datetime, timedelta
from ..config import ConfigManager
from ..models import DataStore

console = Console()


@click.command()
@click.option("--hours", "-h", default=24, type=int, help="扫描最近多少小时的内容")
@click.option("--type", "-t", "scan_type", type=click.Choice(["all", "posts", "comments", "reports"]), default="all", help="扫描类型")
@click.option("--circle", "-c", help="指定社区 ID")
def scan(hours, scan_type, circle):
    """扫描新帖、评论、举报"""
    config_mgr = ConfigManager()
    if not config_mgr.is_logged_in():
        rprint("[red]✗ 请先使用 login 命令登录[/red]")
        return
    
    store = DataStore(config_mgr)
    cutoff = datetime.now() - timedelta(hours=hours)
    cutoff_iso = cutoff.isoformat()
    
    target_circle = circle or config_mgr.get_current_community()
    circle_name = store.circles.get(target_circle, target_circle) if target_circle else "所有社区"
    
    rprint(f"[cyan]🔍 扫描范围: 最近 {hours} 小时 / {circle_name}[/cyan]")
    
    new_posts = []
    new_comments = []
    pending_reports = []
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        console=console
    ) as progress:
        if scan_type in ["all", "posts"]:
            task = progress.add_task("扫描新帖...", total=len(store.posts))
            for post in store.posts.values():
                progress.advance(task)
                if post.created_at >= cutoff_iso:
                    if not target_circle or post.circle_id == target_circle:
                        new_posts.append(post)
        
        if scan_type in ["all", "comments"]:
            task = progress.add_task("扫描评论...", total=len(store.comments))
            for comment in store.comments.values():
                progress.advance(task)
                if comment.created_at >= cutoff_iso:
                    post = store.posts.get(comment.post_id)
                    if post and (not target_circle or post.circle_id == target_circle):
                        new_comments.append(comment)
        
        if scan_type in ["all", "reports"]:
            task = progress.add_task("扫描举报...", total=len(store.reports))
            for report in store.reports.values():
                progress.advance(task)
                if report.status == "pending":
                    if report.target_type == "post":
                        post = store.posts.get(report.target_id)
                        if post and (not target_circle or post.circle_id == target_circle):
                            pending_reports.append(report)
                    elif report.target_type == "comment":
                        comment = store.comments.get(report.target_id)
                        if comment:
                            post = store.posts.get(comment.post_id)
                            if post and (not target_circle or post.circle_id == target_circle):
                                pending_reports.append(report)
    
    console.print()
    
    if scan_type in ["all", "posts"]:
        if new_posts:
            table = Table(title=f"📝 新帖 ({len(new_posts)})", show_lines=True)
            table.add_column("ID", style="cyan")
            table.add_column("标题", style="magenta", overflow="fold")
            table.add_column("作者", style="green")
            table.add_column("社区", style="yellow")
            table.add_column("时间", style="blue")
            table.add_column("状态", justify="center")
            
            for post in new_posts:
                status_style = "red" if post.status == "reported" else "green"
                status = "⚠ 被举报" if post.status == "reported" else "✓ 正常"
                table.add_row(
                    post.id, post.title, post.author_name,
                    post.circle_name, post.created_at[:19].replace("T", " "),
                    f"[{status_style}]{status}[/{status_style}]"
                )
            console.print(table)
        else:
            rprint("[dim]📝 新帖: 无[/dim]")
    
    console.print()
    
    if scan_type in ["all", "comments"]:
        if new_comments:
            table = Table(title=f"💬 新评论 ({len(new_comments)})", show_lines=True)
            table.add_column("ID", style="cyan")
            table.add_column("帖子 ID", style="magenta")
            table.add_column("评论者", style="green")
            table.add_column("内容", style="white", overflow="fold", max_width=40)
            table.add_column("时间", style="blue")
            
            for comment in new_comments:
                table.add_row(
                    comment.id, comment.post_id, comment.author_name,
                    comment.content, comment.created_at[:19].replace("T", " ")
                )
            console.print(table)
        else:
            rprint("[dim]💬 新评论: 无[/dim]")
    
    console.print()
    
    if scan_type in ["all", "reports"]:
        if pending_reports:
            table = Table(title=f"🚨 待处理举报 ({len(pending_reports)})", show_lines=True)
            table.add_column("ID", style="cyan")
            table.add_column("类型", style="magenta")
            table.add_column("目标 ID", style="yellow")
            table.add_column("举报人", style="green")
            table.add_column("原因", style="red", overflow="fold")
            table.add_column("时间", style="blue")
            
            for report in pending_reports:
                table.add_row(
                    report.id, report.target_type, report.target_id,
                    report.reporter_name, report.reason,
                    report.created_at[:19].replace("T", " ")
                )
            console.print(table)
        else:
            rprint("[dim]🚨 待处理举报: 无[/dim]")
    
    console.print()
    summary = Panel.fit(
        f"[bold]扫描完成[/bold]\n\n"
        f"📝 新帖: [cyan]{len(new_posts)}[/cyan] 条\n"
        f"💬 新评论: [cyan]{len(new_comments)}[/cyan] 条\n"
        f"🚨 待处理举报: [yellow]{len(pending_reports)}[/yellow] 条",
        border_style="cyan"
    )
    console.print(summary)
