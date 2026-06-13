import click
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich import print as rprint
from datetime import datetime, timedelta
from difflib import SequenceMatcher
import re
from ..config import ConfigManager
from ..models import DataStore

console = Console()


@click.command()
@click.option("--type", "-t", "clean_type", type=click.Choice(["all", "duplicates", "expired", "invalid"]), default="all", help="清理类型")
@click.option("--similarity", "-s", type=float, default=0.85, help="重复帖子相似度阈值 (0-1)")
@click.option("--delete", "-d", is_flag=True, help="直接删除,不确认")
@click.option("--circle", "-c", help="指定社区 ID")
@click.option("--days", "-n", type=int, default=90, help="活动过期天数阈值")
def clean(clean_type, similarity, delete, circle, days):
    """查找重复帖、过期活动和无效邀请"""
    config_mgr = ConfigManager()
    if not config_mgr.is_logged_in():
        rprint("[red]✗ 请先使用 login 命令登录[/red]")
        return
    
    store = DataStore(config_mgr)
    target_circle = circle or config_mgr.get_current_community()
    now = datetime.now()
    
    all_findings = []
    
    if clean_type in ["all", "duplicates"]:
        rprint("[cyan]🔍 正在查找重复帖子...[/cyan]")
        posts = [p for p in store.posts.values() if p.status == "active" and (not target_circle or p.circle_id == target_circle)]
        duplicates = []
        
        for i, post1 in enumerate(posts):
            for post2 in posts[i+1:]:
                if post1.id == post2.id:
                    continue
                text1 = f"{post1.title} {post1.content}"
                text2 = f"{post2.title} {post2.content}"
                sim = SequenceMatcher(None, text1, text2).ratio()
                
                if sim >= similarity:
                    if post1.created_at < post2.created_at:
                        older, newer = post1, post2
                    else:
                        older, newer = post2, post1
                    
                    duplicates.append({
                        "type": "duplicate",
                        "older": older,
                        "newer": newer,
                        "similarity": sim,
                    })
        
        if duplicates:
            table = Table(title="📋 重复帖子", show_lines=True)
            table.add_column("较早帖子 ID", style="cyan")
            table.add_column("较新帖子 ID", style="magenta")
            table.add_column("相似度", justify="right", style="yellow")
            table.add_column("较早标题", style="white", overflow="fold")
            table.add_column("较新标题", style="dim", overflow="fold")
            
            for dup in duplicates:
                table.add_row(
                    dup["older"].id, dup["newer"].id,
                    f"{dup['similarity']:.0%}",
                    dup["older"].title, dup["newer"].title
                )
            console.print(table)
            all_findings.extend(duplicates)
        else:
            rprint("[dim]✓ 未发现重复帖子[/dim]")
    
    if clean_type in ["all", "expired"]:
        rprint("[cyan]🔍 正在查找过期活动...[/cyan]")
        cutoff = (now - timedelta(days=days)).isoformat()
        expired_activities = []
        
        for activity in store.activities.values():
            if target_circle and activity.circle_id != target_circle:
                continue
            if activity.end_time < cutoff and activity.status == "active":
                expired_activities.append({
                    "type": "expired_activity",
                    "activity": activity,
                })
            elif activity.status == "ended" and activity.end_time < (now - timedelta(days=days*2)).isoformat():
                expired_activities.append({
                    "type": "expired_activity",
                    "activity": activity,
                })
        
        if expired_activities:
            table = Table(title="⏰ 过期活动", show_lines=True)
            table.add_column("活动 ID", style="cyan")
            table.add_column("标题", style="magenta", overflow="fold")
            table.add_column("结束时间", style="yellow")
            table.add_column("状态", style="blue")
            table.add_column("已过期", justify="right", style="red")
            
            for ea in expired_activities:
                act = ea["activity"]
                end_time = datetime.fromisoformat(act.end_time)
                expired_days = (now - end_time).days
                table.add_row(
                    act.id, act.title,
                    end_time.strftime("%Y-%m-%d"),
                    act.status, f"{expired_days} 天"
                )
            console.print(table)
            all_findings.extend(expired_activities)
        else:
            rprint("[dim]✓ 未发现过期活动[/dim]")
    
    if clean_type in ["all", "invalid"]:
        rprint("[cyan]🔍 正在查找无效邀请...[/cyan]")
        invalid_invitations = []
        
        for inv in store.invitations.values():
            if target_circle and inv.circle_id != target_circle:
                continue
            if inv.status == "expired":
                invalid_invitations.append({"type": "invalid_invite", "invitation": inv, "reason": "已过期"})
            elif inv.status == "invalid":
                invalid_invitations.append({"type": "invalid_invite", "invitation": inv, "reason": "格式无效"})
            elif not re.match(r"[^@]+@[^@]+\.[^@]+", inv.invitee_email):
                invalid_invitations.append({"type": "invalid_invite", "invitation": inv, "reason": "邮箱格式错误"})
        
        if invalid_invitations:
            table = Table(title="📧 无效邀请", show_lines=True)
            table.add_column("邀请 ID", style="cyan")
            table.add_column("邀请人", style="magenta")
            table.add_column("被邀请邮箱", style="yellow", overflow="fold")
            table.add_column("原因", style="red")
            table.add_column("创建时间", style="blue")
            
            for ii in invalid_invitations:
                inv = ii["invitation"]
                table.add_row(
                    inv.id, inv.inviter_name, inv.invitee_email,
                    ii["reason"], inv.created_at[:10]
                )
            console.print(table)
            all_findings.extend(invalid_invitations)
        else:
            rprint("[dim]✓ 未发现无效邀请[/dim]")
    
    console.print()
    
    if not all_findings:
        rprint("[green]✓ 社区内容整洁,无需清理[/green]")
        return
    
    dup_count = sum(1 for f in all_findings if f["type"] == "duplicate")
    exp_count = sum(1 for f in all_findings if f["type"] == "expired_activity")
    inv_count = sum(1 for f in all_findings if f["type"] == "invalid_invite")
    
    summary = Panel.fit(
        f"[bold]清理检查完成[/bold]\n\n"
        f"重复帖子: [yellow]{dup_count}[/yellow] 组\n"
        f"过期活动: [yellow]{exp_count}[/yellow] 个\n"
        f"无效邀请: [yellow]{inv_count}[/yellow] 个\n"
        f"总计: [red]{len(all_findings)}[/red] 项待处理",
        border_style="yellow"
    )
    console.print(summary)
    
    if delete:
        confirmed = True
    else:
        confirmed = click.confirm(f"是否清理以上 {len(all_findings)} 项内容?", default=False)
    
    if confirmed:
        deleted_count = 0
        for finding in all_findings:
            if finding["type"] == "duplicate":
                newer = finding["newer"]
                newer.status = "deleted"
                store.update_post(newer.id, status="deleted")
                deleted_count += 1
            elif finding["type"] == "expired_activity":
                act = finding["activity"]
                act.status = "archived"
                deleted_count += 1
            elif finding["type"] == "invalid_invite":
                inv = finding["invitation"]
                inv.status = "cleaned"
                deleted_count += 1
        
        store.save()
        rprint(f"[green]✓ 已清理 {deleted_count} 项内容[/green]")
    else:
        rprint("[dim]ℹ 已取消清理[/dim]")
