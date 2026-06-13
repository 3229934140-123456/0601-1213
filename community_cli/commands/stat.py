import click
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import BarColumn, Progress, TextColumn
from rich import print as rprint
from datetime import datetime, timedelta
from collections import Counter, defaultdict
from ..config import ConfigManager
from ..models import DataStore

console = Console()


@click.command()
@click.option("--days", "-d", type=int, default=30, help="统计最近多少天")
@click.option("--top", "-n", type=int, default=5, help="热门作者排行数量")
@click.option("--circle", "-c", help="指定社区 ID")
@click.option("--trend", is_flag=True, help="只显示互动趋势")
@click.option("--authors", is_flag=True, help="只显示热门作者")
@click.option("--pending", is_flag=True, help="只显示待处理清单")
def stat(days, top, circle, trend, authors, pending):
    """输出互动趋势、热门作者和待处理清单"""
    config_mgr = ConfigManager()
    if not config_mgr.is_logged_in():
        rprint("[red]✗ 请先使用 login 命令登录[/red]")
        return
    
    store = DataStore(config_mgr)
    target_circle = circle or config_mgr.get_current_community()
    now = datetime.now()
    cutoff = (now - timedelta(days=days)).isoformat()
    
    show_all = not (trend or authors or pending)
    
    relevant_posts = [p for p in store.posts.values() if p.created_at >= cutoff and (not target_circle or p.circle_id == target_circle)]
    relevant_comments = []
    for c in store.comments.values():
        if c.created_at >= cutoff:
            post = store.posts.get(c.post_id)
            if post and (not target_circle or post.circle_id == target_circle):
                relevant_comments.append(c)
    
    circle_name = store.circles.get(target_circle, target_circle) if target_circle else "所有社区"
    
    total_posts = len(relevant_posts)
    total_comments = len(relevant_comments)
    total_likes = sum(p.like_count for p in relevant_posts) + sum(c.like_count for c in relevant_comments)
    
    author_stats = defaultdict(lambda: {"posts": 0, "comments": 0, "likes": 0, "score": 0})
    for post in relevant_posts:
        stats = author_stats[post.author_id]
        stats["posts"] += 1
        stats["likes"] += post.like_count
        stats["score"] += post.like_count * 2 + post.comment_count * 3
    for comment in relevant_comments:
        stats = author_stats[comment.author_id]
        stats["comments"] += 1
        stats["likes"] += comment.like_count
        stats["score"] += comment.like_count
    
    pending_reports = store.get_reports_pending()
    if target_circle:
        filtered_reports = []
        for r in pending_reports:
            if r.target_type == "post":
                p = store.posts.get(r.target_id)
                if p and p.circle_id == target_circle:
                    filtered_reports.append(r)
            elif r.target_type == "comment":
                c = store.comments.get(r.target_id)
                if c:
                    p = store.posts.get(c.post_id)
                    if p and p.circle_id == target_circle:
                        filtered_reports.append(r)
            else:
                filtered_reports.append(r)
        pending_reports = filtered_reports
    
    pending_posts = [p for p in store.posts.values() if p.status == "reported" and (not target_circle or p.circle_id == target_circle)]
    muted_users = [u for u in store.users.values() if u.is_muted]
    new_users = [u for u in store.users.values() if u.join_date >= (now - timedelta(days=7)).isoformat()]
    
    header = Panel.fit(
        f"[bold]社区运营统计[/bold]\n\n"
        f"社区: [cyan]{circle_name}[/cyan]\n"
        f"统计周期: [magenta]最近 {days} 天[/magenta]\n"
        f"生成时间: [blue]{now.strftime('%Y-%m-%d %H:%M:%S')}[/blue]",
        border_style="cyan"
    )
    console.print(header)
    
    if show_all or trend:
        console.print()
        rprint("[bold magenta]📈 互动趋势[/bold magenta]")
        
        daily_posts = defaultdict(int)
        daily_comments = defaultdict(int)
        daily_likes = defaultdict(int)
        
        for post in relevant_posts:
            day = post.created_at[:10]
            daily_posts[day] += 1
            daily_likes[day] += post.like_count
        
        for comment in relevant_comments:
            day = comment.created_at[:10]
            daily_comments[day] += 1
            daily_likes[day] += comment.like_count
        
        date_range = sorted(set(list(daily_posts.keys()) + list(daily_comments.keys())))
        
        trend_table = Table(show_lines=True)
        trend_table.add_column("日期", style="cyan")
        trend_table.add_column("帖子", justify="right")
        trend_table.add_column("评论", justify="right")
        trend_table.add_column("点赞", justify="right")
        trend_table.add_column("趋势", justify="left")
        
        max_posts = max(daily_posts.values()) if daily_posts else 1
        max_comments = max(daily_comments.values()) if daily_comments else 1
        
        for day in date_range[-14:]:
            posts = daily_posts.get(day, 0)
            comments = daily_comments.get(day, 0)
            likes = daily_likes.get(day, 0)
            
            bar_len = int((posts + comments) / max(max_posts + max_comments, 1) * 30)
            bar = "█" * bar_len
            
            trend_table.add_row(
                day,
                f"[green]{posts}[/green]",
                f"[yellow]{comments}[/yellow]",
                f"[magenta]{likes}[/magenta]",
                f"[cyan]{bar}[/cyan]"
            )
        
        console.print(trend_table)
        
        avg_daily_posts = total_posts / max(days, 1)
        avg_daily_comments = total_comments / max(days, 1)
        
        trend_summary = Table.grid(padding=(0, 2))
        trend_summary.add_column(style="bold")
        trend_summary.add_column(justify="right")
        trend_summary.add_row("总发帖数:", f"[green]{total_posts}[/green]")
        trend_summary.add_row("总评论数:", f"[yellow]{total_comments}[/yellow]")
        trend_summary.add_row("总点赞数:", f"[magenta]{total_likes}[/magenta]")
        trend_summary.add_row("日均发帖:", f"[green]{avg_daily_posts:.1f}[/green]")
        trend_summary.add_row("日均评论:", f"[yellow]{avg_daily_comments:.1f}[/yellow]")
        
        console.print(trend_summary)
    
    if show_all or authors:
        console.print()
        rprint(f"[bold magenta]🏆 热门作者 Top {top}[/bold magenta]")
        
        sorted_authors = sorted(author_stats.items(), key=lambda x: x[1]["score"], reverse=True)[:top]
        
        author_table = Table(show_lines=True)
        author_table.add_column("排名", justify="center", style="yellow")
        author_table.add_column("作者", style="magenta")
        author_table.add_column("发帖", justify="right", style="green")
        author_table.add_column("评论", justify="right", style="cyan")
        author_table.add_column("获赞", justify="right", style="red")
        author_table.add_column("影响力", justify="right", style="yellow")
        
        medals = ["1st", "2nd", "3rd"] + [f"#{i}" for i in range(4, top + 1)]
        
        for idx, (author_id, stats) in enumerate(sorted_authors):
            user = store.users.get(author_id)
            name = user.nickname if user else author_id
            author_table.add_row(
                medals[idx], name,
                str(stats["posts"]), str(stats["comments"]),
                str(stats["likes"]), str(stats["score"])
            )
        
        console.print(author_table)
    
    if show_all or pending:
        console.print()
        rprint("[bold magenta]📋 待处理清单[/bold magenta]")
        
        pending_table = Table(show_lines=True)
        pending_table.add_column("类型", style="cyan")
        pending_table.add_column("数量", justify="right", style="yellow")
        pending_table.add_column("详情", style="white", overflow="fold")
        
        if pending_reports:
            details = ", ".join([f"{r.id}({r.reason})" for r in pending_reports[:3]])
            if len(pending_reports) > 3:
                details += f" ... 还有 {len(pending_reports) - 3} 条"
            pending_table.add_row("待处理举报", str(len(pending_reports)), details)
        else:
            pending_table.add_row("待处理举报", "[green]0[/green]", "[dim]无[/dim]")
        
        if pending_posts:
            details = ", ".join([f"{p.id}: {p.title[:20]}..." for p in pending_posts[:3]])
            if len(pending_posts) > 3:
                details += f" ... 还有 {len(pending_posts) - 3} 条"
            pending_table.add_row("被举报帖子", f"[yellow]{len(pending_posts)}[/yellow]", details)
        else:
            pending_table.add_row("被举报帖子", "[green]0[/green]", "[dim]无[/dim]")
        
        if new_users:
            details = ", ".join([u.nickname for u in new_users[:5]])
            if len(new_users) > 5:
                details += f" ... 还有 {len(new_users) - 5} 人"
            pending_table.add_row("新注册用户", f"[cyan]{len(new_users)}[/cyan]", details)
        
        if muted_users:
            details = ", ".join([f"{u.nickname}(到{u.mute_until[:10]})" for u in muted_users[:3]])
            if len(muted_users) > 3:
                details += f" ... 还有 {len(muted_users) - 3} 人"
            pending_table.add_row("禁言用户", f"[red]{len(muted_users)}[/red]", details)
        else:
            pending_table.add_row("禁言用户", "[green]0[/green]", "[dim]无[/dim]")
        
        console.print(pending_table)
    
    console.print()
    total_pending = len(pending_reports) + len(pending_posts)
    footer = Panel.fit(
        f"[bold]统计完成[/bold]\n\n"
        f"互动总量: [cyan]{total_posts + total_comments + total_likes:,}[/cyan] 次\n"
        f"活跃作者: [magenta]{len(author_stats)}[/magenta] 人\n"
        f"待处理事项: [yellow]{total_pending}[/yellow] 项",
        border_style="green"
    )
    console.print(footer)
