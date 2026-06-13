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
@click.option("--title", "-t", help="公告标题")
@click.option("--content", "-m", help="公告内容,也可通过 --content-file 读取")
@click.option("--content-file", "-f", type=click.Path(exists=True), help="从文件读取公告内容")
@click.option("--draft", is_flag=True, help="保存为草稿而不发送")
@click.option("--edit-draft", type=str, default=None, help="编辑指定 ID 的草稿并发送")
@click.option("--list-drafts", is_flag=True, help="查看草稿箱")
@click.option("--history", is_flag=True, help="查看发送记录")
@click.option("--send", "-s", is_flag=True, help="直接发送,不预览")
def notice(circle, all_circles, title, content, content_file, draft, edit_draft, list_drafts, history, send):
    """公告管理: 发送公告、草稿箱、发送记录"""
    config_mgr = ConfigManager()
    if not config_mgr.is_logged_in():
        rprint("[red]✗ 请先使用 login 命令登录[/red]")
        return

    store = DataStore(config_mgr)
    config = config_mgr.load_config()
    admin_name = config.username if config else "admin"

    if list_drafts:
        drafts = [a for a in store.announcements.values() if not a.is_published]
        if not drafts:
            rprint("[dim]ℹ 草稿箱为空[/dim]")
            return

        table = Table(title="📝 草稿箱", show_lines=True)
        table.add_column("ID", style="cyan")
        table.add_column("标题", style="magenta", overflow="fold")
        table.add_column("内容预览", style="white", overflow="fold", max_width=40)
        table.add_column("目标圈子", style="yellow")
        table.add_column("创建时间", style="blue")
        table.add_column("创建者", style="green")

        for a in drafts:
            preview = a.content[:50] + "..." if len(a.content) > 50 else a.content
            circle_name = store.circles.get(a.circle_id, a.circle_id)
            table.add_row(
                a.id, a.title, preview,
                circle_name,
                a.created_at[:19].replace("T", " ") if a.created_at else "",
                a.created_by
            )

        console.print(table)
        rprint("\n[dim]提示: 使用 --edit-draft <ID> 编辑并发送草稿[/dim]")
        return

    if history:
        sent = [a for a in store.announcements.values() if a.is_published]
        if not sent:
            rprint("[dim]ℹ 暂无发送记录[/dim]")
            return

        table = Table(title="📨 发送记录", show_lines=True)
        table.add_column("ID", style="cyan")
        table.add_column("标题", style="magenta", overflow="fold")
        table.add_column("目标圈子", style="yellow")
        table.add_column("覆盖人数", justify="right", style="green")
        table.add_column("发送时间", style="blue")
        table.add_column("发送者", style="green")

        active_users = store.get_active_users(days=7)
        for a in sent:
            circle_posts = store.get_posts_by_circle(a.circle_id)
            circle_authors = set(p.author_id for p in circle_posts)
            reach = sum(1 for u in active_users if u.id in circle_authors)
            circle_name = store.circles.get(a.circle_id, a.circle_id)
            table.add_row(
                a.id, a.title, circle_name,
                str(reach),
                a.created_at[:19].replace("T", " ") if a.created_at else "",
                a.created_by
            )

        console.print(table)
        return

    if edit_draft:
        announcement = store.announcements.get(edit_draft)
        if not announcement:
            rprint(f"[red]✗ 草稿 {edit_draft} 不存在[/red]")
            return
        if announcement.is_published:
            rprint(f"[red]✗ {edit_draft} 已发送,不能编辑[/red]")
            return

        if title:
            announcement.title = title
        if content:
            announcement.content = content
        elif content_file:
            with open(content_file, "r", encoding="utf-8") as f:
                announcement.content = f.read()

        rprint(f"[green]✓ 已更新草稿 {edit_draft}[/green]")

        target_circles = [announcement.circle_id]
        title = announcement.title
        content = announcement.content
    else:
        if not title:
            title = click.prompt("公告标题")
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

    preview_text = Text()
    preview_text.append(title + "\n\n", style="bold magenta")
    preview_text.append(content + "\n\n")
    preview_text.append("-- " + admin_name + " (管理员)", style="dim italic")

    preview_panel = Panel(
        preview_text,
        title="公告预览",
        border_style="magenta",
        padding=(1, 2)
    )
    console.print(preview_panel)

    if draft:
        now = datetime.now().isoformat()
        for cid in target_circles:
            draft_id = f"an{len(store.announcements) + 1:03d}"
            announcement = Announcement(
                id=draft_id,
                title=title,
                content=content,
                circle_id=cid,
                created_by=admin_name,
                created_at=now,
                is_published=False
            )
            store.announcements[draft_id] = announcement

        store.save()
        rprint(f"[green]✓ 已保存到草稿箱 ({len(target_circles)} 个圈子)[/green]")
        return

    table = Table(title="发送目标", show_lines=True)
    table.add_column("圈子 ID", style="cyan")
    table.add_column("圈子名称", style="magenta")
    table.add_column("成员数", justify="right", style="green")
    table.add_column("活跃用户", justify="right", style="yellow")
    table.add_column("覆盖人数", justify="right", style="red")

    active_users = store.get_active_users(days=7)
    circle_reach = {}
    for cid in target_circles:
        circle_posts = store.get_posts_by_circle(cid)
        circle_authors = set(p.author_id for p in circle_posts)
        circle_active = sum(1 for u in active_users if u.id in circle_authors)
        reach = max(circle_active, len(circle_authors))
        circle_reach[cid] = reach
        table.add_row(cid, store.circles[cid], str(len(circle_authors)), str(circle_active), str(reach))

    console.print(table)

    total_reach = sum(circle_reach.values())
    rprint(f"\n[bold]总覆盖人数: [cyan]{total_reach}[/cyan][/bold]")

    if send:
        confirm = True
    else:
        confirm = click.confirm(f"是否向 {len(target_circles)} 个圈子发送此公告?", default=False)

    if confirm:
        now = datetime.now().isoformat()
        send_results = []

        for cid in target_circles:
            if edit_draft and cid in [a.circle_id for a in store.announcements.values() if a.id == edit_draft]:
                announcement = store.announcements[edit_draft]
                announcement.is_published = True
                announcement.created_at = now
                send_results.append({"circle_id": cid, "status": "ok", "reach": circle_reach.get(cid, 0)})
            else:
                aid = f"an{len(store.announcements) + 1:03d}"
                announcement = Announcement(
                    id=aid,
                    title=title,
                    content=content,
                    circle_id=cid,
                    created_by=admin_name,
                    created_at=now,
                    is_published=True
                )
                store.announcements[aid] = announcement
                send_results.append({"circle_id": cid, "status": "ok", "reach": circle_reach.get(cid, 0)})

        store.save()

        console.print()
        result_table = Table(title="发送结果", show_lines=True)
        result_table.add_column("圈子", style="cyan")
        result_table.add_column("圈子名称", style="magenta")
        result_table.add_column("状态", justify="center")
        result_table.add_column("覆盖人数", justify="right", style="green")

        for r in send_results:
            circle_name = store.circles.get(r["circle_id"], r["circle_id"])
            status = "[green]ok[/green]" if r["status"] == "ok" else f"[red]{r['status']}[/red]"
            result_table.add_row(r["circle_id"], circle_name, status, str(r["reach"]))

        console.print(result_table)

        success = Panel.fit(
            f"[bold green]公告已发送[/bold green]\n\n"
            f"标题: [cyan]{title}[/cyan]\n"
            f"目标圈子: [magenta]{len(target_circles)}[/magenta] 个\n"
            f"总覆盖人数: [yellow]{total_reach}[/yellow] 人\n"
            f"发送时间: [blue]{now[:19].replace('T', ' ')}[/blue]",
            border_style="green"
        )
        console.print(success)
    else:
        rprint("[dim]ℹ 已取消发送[/dim]")
