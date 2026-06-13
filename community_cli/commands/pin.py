import click
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich import print as rprint
from ..config import ConfigManager
from ..models import DataStore

console = Console()


@click.command()
@click.option("--post-id", "-p", multiple=True, help="帖子 ID,可重复指定")
@click.option("--pin", "action", flag_value="pin", default=True, help="置顶帖子 (默认)")
@click.option("--unpin", "action", flag_value="unpin", help="取消置顶")
@click.option("--feature", "action", flag_value="feature", help="设为精华")
@click.option("--unfeature", "action", flag_value="unfeature", help="取消精华")
@click.option("--circle", "-c", help="指定社区 ID")
@click.option("--top", "-n", type=int, help="按热度自动选择前 N 个帖子")
@click.option("--days", "-d", type=int, default=7, help="自动选择时统计最近多少天")
def pin(post_id, action, circle, top, days):
    """批量置顶或取消精华"""
    config_mgr = ConfigManager()
    if not config_mgr.is_logged_in():
        rprint("[red]✗ 请先使用 login 命令登录[/red]")
        return
    
    store = DataStore(config_mgr)
    target_circle = circle or config_mgr.get_current_community()
    
    target_posts = []
    
    if top:
        from datetime import datetime, timedelta
        cutoff = (datetime.now() - timedelta(days=days)).isoformat()
        
        candidate_posts = []
        for post in store.posts.values():
            if post.created_at >= cutoff:
                if not target_circle or post.circle_id == target_circle:
                    score = post.view_count + post.like_count * 10 + post.comment_count * 5
                    candidate_posts.append((score, post))
        
        candidate_posts.sort(key=lambda x: x[0], reverse=True)
        target_posts = [p for _, p in candidate_posts[:top]]
    elif post_id:
        for pid in post_id:
            if pid in store.posts:
                post = store.posts[pid]
                if not target_circle or post.circle_id == target_circle:
                    target_posts.append(post)
            else:
                rprint(f"[yellow]⚠ 帖子 {pid} 不存在,已跳过[/yellow]")
    else:
        rprint("[yellow]⚠ 请指定帖子 ID (--post-id) 或使用自动模式 (--top)[/yellow]")
        return
    
    if not target_posts:
        rprint("[yellow]⚠ 没有找到符合条件的帖子[/yellow]")
        return
    
    action_names = {
        "pin": "置顶",
        "unpin": "取消置顶",
        "feature": "精华",
        "unfeature": "取消精华",
    }
    
    results = []
    for post in target_posts:
        old_pin = post.is_pinned
        old_feature = post.is_featured
        
        if action == "pin":
            store.update_post(post.id, is_pinned=True)
            new_pin, new_feature = True, post.is_featured
        elif action == "unpin":
            store.update_post(post.id, is_pinned=False)
            new_pin, new_feature = False, post.is_featured
        elif action == "feature":
            store.update_post(post.id, is_featured=True)
            new_pin, new_feature = post.is_pinned, True
        elif action == "unfeature":
            store.update_post(post.id, is_featured=False)
            new_pin, new_feature = post.is_pinned, False
        
        results.append({
            "post": post,
            "old_pin": old_pin,
            "old_feature": old_feature,
            "new_pin": new_pin,
            "new_feature": new_feature,
        })
    
    table = Table(title=f"📌 {action_names[action]} 操作结果", show_lines=True)
    table.add_column("帖子 ID", style="cyan")
    table.add_column("标题", style="magenta", overflow="fold")
    table.add_column("作者", style="green")
    table.add_column("热度", justify="right", style="yellow")
    table.add_column("置顶", justify="center")
    table.add_column("精华", justify="center")
    
    for r in results:
        post = r["post"]
        score = post.view_count + post.like_count * 10 + post.comment_count * 5
        
        pin_old = "📌" if r["old_pin"] else "  "
        pin_new = "📌" if r["new_pin"] else "  "
        pin_display = f"{pin_old} → {pin_new}" if r["old_pin"] != r["new_pin"] else pin_new
        
        feature_old = "⭐" if r["old_feature"] else "  "
        feature_new = "⭐" if r["new_feature"] else "  "
        feature_display = f"{feature_old} → {feature_new}" if r["old_feature"] != r["new_feature"] else feature_new
        
        table.add_row(
            post.id, post.title, post.author_name,
            f"{score:,}", pin_display, feature_display
        )
    
    console.print(table)
    
    changed = sum(
        1 for r in results
        if r["old_pin"] != r["new_pin"] or r["old_feature"] != r["new_feature"]
    )
    
    summary = Panel.fit(
        f"[bold]批量{action_names[action]}完成[/bold]\n\n"
        f"处理帖子: [cyan]{len(target_posts)}[/cyan] 条\n"
        f"状态变更: [green]{changed}[/green] 条\n"
        f"跳过已存在: [dim]{len(target_posts) - changed}[/dim] 条",
        border_style="green"
    )
    console.print(summary)
