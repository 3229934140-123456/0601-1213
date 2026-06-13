import click
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich import print as rprint
from datetime import datetime, timedelta
from ..config import ConfigManager
from ..models import DataStore

console = Console()


@click.command()
@click.option("--user-id", "-u", multiple=True, help="用户 ID,可重复指定")
@click.option("--username", "-n", multiple=True, help="用户名,可重复指定")
@click.option("--hours", "-h", type=int, help="禁言时长(小时)")
@click.option("--days", "-d", type=int, help="禁言时长(天)")
@click.option("--reason", "-r", default="", help="禁言原因")
@click.option("--unmute", is_flag=True, help="取消禁言")
@click.option("--list", "-l", "list_muted", is_flag=True, help="列出当前被禁言的用户")
def mute(user_id, username, hours, days, reason, unmute, list_muted):
    """对成员限时禁言并写原因"""
    config_mgr = ConfigManager()
    if not config_mgr.is_logged_in():
        rprint("[red]✗ 请先使用 login 命令登录[/red]")
        return
    
    store = DataStore(config_mgr)
    
    if list_muted:
        muted_users = [u for u in store.users.values() if u.is_muted]
        if not muted_users:
            rprint("[dim]ℹ 当前没有被禁言的用户[/dim]")
            return
        
        table = Table(title="🔇 当前禁言列表", show_lines=True)
        table.add_column("用户 ID", style="cyan")
        table.add_column("用户名", style="magenta")
        table.add_column("昵称", style="green")
        table.add_column("禁言原因", style="red", overflow="fold")
        table.add_column("到期时间", style="yellow")
        table.add_column("剩余", justify="right", style="blue")
        
        now = datetime.now()
        for user in muted_users:
            mute_until = datetime.fromisoformat(user.mute_until) if user.mute_until else None
            remaining = ""
            if mute_until:
                delta = mute_until - now
                if delta.total_seconds() > 0:
                    remaining = f"{delta.days}天{delta.seconds//3600}时"
                else:
                    remaining = "[red]已过期[/red]"
            
            table.add_row(
                user.id, user.username, user.nickname,
                user.mute_reason or "-",
                mute_until.strftime("%Y-%m-%d %H:%M") if mute_until else "永久",
                remaining
            )
        
        console.print(table)
        return
    
    if not user_id and not username:
        rprint("[yellow]⚠ 请指定用户 ID (--user-id) 或用户名 (--username)[/yellow]")
        return
    
    if not unmute and not hours and not days:
        rprint("[yellow]⚠ 请指定禁言时长 (--hours 或 --days)[/yellow]")
        return
    
    if not unmute and not reason:
        reason = click.prompt("禁言原因")
    
    target_users = []
    
    for uid in user_id:
        if uid in store.users:
            target_users.append(store.users[uid])
        else:
            rprint(f"[yellow]⚠ 用户 ID {uid} 不存在,已跳过[/yellow]")
    
    for uname in username:
        found = False
        for user in store.users.values():
            if user.username == uname:
                target_users.append(user)
                found = True
                break
        if not found:
            rprint(f"[yellow]⚠ 用户名 {uname} 不存在,已跳过[/yellow]")
    
    if not target_users:
        rprint("[yellow]⚠ 没有找到符合条件的用户[/yellow]")
        return
    
    duration_hours = (days or 0) * 24 + (hours or 0)
    now = datetime.now()
    
    results = []
    for user in target_users:
        old_muted = user.is_muted
        old_reason = user.mute_reason
        old_until = user.mute_until
        
        if unmute:
            user.is_muted = False
            user.mute_until = None
            user.mute_reason = None
            action = "取消禁言"
        else:
            user.is_muted = True
            user.mute_until = (now + timedelta(hours=duration_hours)).isoformat()
            user.mute_reason = reason
            user.violation_count = user.violation_count + 1
            action = "禁言"
        
        results.append({
            "user": user,
            "action": action,
            "old_muted": old_muted,
            "old_reason": old_reason,
            "old_until": old_until,
            "duration": duration_hours,
        })
    
    store.save()
    
    table = Table(title=f"🔇 禁言操作结果", show_lines=True)
    table.add_column("用户 ID", style="cyan")
    table.add_column("用户名", style="magenta")
    table.add_column("操作", style="yellow")
    table.add_column("时长", style="blue")
    table.add_column("原因", style="red", overflow="fold")
    table.add_column("到期时间", style="green")
    
    for r in results:
        user = r["user"]
        duration = f"{r['duration']//24}天{r['duration']%24}小时" if r["duration"] >= 24 else f"{r['duration']}小时"
        mute_until = datetime.fromisoformat(user.mute_until) if user.mute_until else None
        
        table.add_row(
            user.id, user.username, r["action"],
            duration if not unmute else "-",
            user.mute_reason or "-",
            mute_until.strftime("%Y-%m-%d %H:%M") if mute_until else "-"
        )
    
    console.print(table)
    
    summary = Panel.fit(
        f"[bold]禁言操作完成[/bold]\n\n"
        f"处理用户: [cyan]{len(target_users)}[/cyan] 人\n"
        f"操作类型: [yellow]{'取消禁言' if unmute else '禁言'}[/yellow]\n"
        f"禁言时长: [blue]{duration_hours}小时[/blue]" if not unmute else "",
        border_style="red"
    )
    console.print(summary)
