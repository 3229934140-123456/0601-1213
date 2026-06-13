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


def _build_queue(store, target_circle):
    now = datetime.now()
    queue = []
    idx = 0

    for report in store.get_reports_pending():
        if target_circle:
            if report.target_type == "post":
                p = store.posts.get(report.target_id)
                if not p or p.circle_id != target_circle:
                    continue
            elif report.target_type == "comment":
                c = store.comments.get(report.target_id)
                if c:
                    p = store.posts.get(c.post_id)
                    if not p or p.circle_id != target_circle:
                        continue
        target_summary = ""
        if report.target_type == "post":
            target = store.posts.get(report.target_id)
            target_summary = target.title if target else "(已删除)"
        elif report.target_type == "comment":
            target = store.comments.get(report.target_id)
            target_summary = target.content[:40] if target else "(已删除)"
        idx += 1
        queue.append({
            "idx": idx,
            "group": "举报",
            "id": report.id,
            "summary": target_summary,
            "reason": report.reason,
            "detail": report.description,
            "time": report.created_at[:19].replace("T", " ") if report.created_at else "",
            "raw_type": "report",
            "raw": report,
        })

    posts = [p for p in store.posts.values() if p.status == "active" and (not target_circle or p.circle_id == target_circle)]
    seen = set()
    for i, p1 in enumerate(posts):
        for p2 in posts[i+1:]:
            if p1.id in seen or p2.id in seen:
                continue
            text1 = f"{p1.title} {p1.content}"
            text2 = f"{p2.title} {p2.content}"
            sim = SequenceMatcher(None, text1, text2).ratio()
            if sim >= 0.85:
                older, newer = (p1, p2) if p1.created_at < p2.created_at else (p2, p1)
                seen.add(newer.id)
                idx += 1
                queue.append({
                    "idx": idx,
                    "group": "重复帖",
                    "id": f"{older.id}/{newer.id}",
                    "summary": f"[旧]{older.title} / [新]{newer.title}",
                    "reason": f"相似度 {sim:.0%}",
                    "detail": f"较早: {older.id} - {older.title}\n较新: {newer.id} - {newer.title}",
                    "time": newer.created_at[:19].replace("T", " ") if newer.created_at else "",
                    "raw_type": "duplicate",
                    "raw": {"older": older, "newer": newer, "similarity": sim},
                })

    cutoff = (now - timedelta(days=90)).isoformat()
    for activity in store.activities.values():
        if target_circle and activity.circle_id != target_circle:
            continue
        if (activity.end_time < cutoff and activity.status == "active") or \
           (activity.status == "ended" and activity.end_time < (now - timedelta(days=180)).isoformat()):
            idx += 1
            queue.append({
                "idx": idx,
                "group": "过期活动",
                "id": activity.id,
                "summary": activity.title,
                "reason": f"已结束,状态={activity.status}",
                "detail": f"活动: {activity.title}\n结束时间: {activity.end_time[:19].replace('T', ' ')}",
                "time": activity.end_time[:19].replace("T", " ") if activity.end_time else "",
                "raw_type": "expired_activity",
                "raw": activity,
            })

    for inv in store.invitations.values():
        if target_circle and inv.circle_id != target_circle:
            continue
        is_invalid = inv.status in ("expired", "invalid") or \
                     (inv.status == "pending" and not re.match(r"[^@]+@[^@]+\.[^@]+", inv.invitee_email))
        if is_invalid:
            reason = "已过期" if inv.status == "expired" else ("格式无效" if inv.status == "invalid" else "邮箱格式错误")
            idx += 1
            queue.append({
                "idx": idx,
                "group": "无效邀请",
                "id": inv.id,
                "summary": f"{inv.inviter_name} -> {inv.invitee_email}",
                "reason": reason,
                "detail": f"邀请人: {inv.inviter_name}\n被邀请: {inv.invitee_email}\n状态: {inv.status}",
                "time": inv.created_at[:10] if inv.created_at else "",
                "raw_type": "invalid_invite",
                "raw": inv,
            })

    return queue


def _apply_action(store, item, action):
    raw_type = item["raw_type"]
    raw = item["raw"]

    if raw_type == "report":
        if action == "approve":
            raw.status = "resolved"
            if raw.target_type == "post":
                post = store.posts.get(raw.target_id)
                if post:
                    post.status = "deleted"
                    store.update_post(post.id, status="deleted")
            elif raw.target_type == "comment":
                comment = store.comments.get(raw.target_id)
                if comment:
                    comment.status = "deleted"
        elif action == "delete":
            raw.status = "resolved"
            if raw.target_type == "post":
                post = store.posts.get(raw.target_id)
                if post:
                    post.status = "deleted"
                    store.update_post(post.id, status="deleted")
            elif raw.target_type == "comment":
                comment = store.comments.get(raw.target_id)
                if comment:
                    comment.status = "deleted"
        elif action == "archive":
            raw.status = "archived"
        elif action == "dismiss":
            raw.status = "dismissed"

    elif raw_type == "duplicate":
        if action in ("approve", "delete"):
            raw["newer"].status = "deleted"
            store.update_post(raw["newer"].id, status="deleted")
        elif action == "archive":
            raw["newer"].status = "archived"
            store.update_post(raw["newer"].id, status="archived")
        elif action == "dismiss":
            pass

    elif raw_type == "expired_activity":
        if action in ("approve", "archive", "delete"):
            raw.status = "archived"
        elif action == "dismiss":
            pass

    elif raw_type == "invalid_invite":
        if action in ("approve", "delete"):
            raw.status = "cleaned"
        elif action == "archive":
            raw.status = "archived"
        elif action == "dismiss":
            raw.status = "dismissed"


@click.command()
@click.option("--circle", "-c", help="指定社区 ID")
@click.option("--group", "-g", "filter_group", type=click.Choice(["举报", "重复帖", "过期活动", "无效邀请"]), help="只查看指定分组")
@click.option("--auto", "-a", is_flag=True, help="自动模式: 所有举报删除,重复帖删除新帖,过期活动归档,无效邀请清理")
@click.option("--yes", "-y", is_flag=True, help="跳过逐条确认,批量应用自动决策")
def review(circle, filter_group, auto, yes):
    """交互式审核队列,汇总待处理项并逐条审核"""
    config_mgr = ConfigManager()
    if not config_mgr.is_logged_in():
        rprint("[red]✗ 请先使用 login 命令登录[/red]")
        return

    store = DataStore(config_mgr)
    target_circle = circle or config_mgr.get_current_community()
    circle_name = store.circles.get(target_circle, target_circle) if target_circle else "所有社区"

    queue = _build_queue(store, target_circle)

    if filter_group:
        queue = [item for item in queue if item["group"] == filter_group]

    if not queue:
        rprint("[green]✓ 审核队列为空,没有待处理事项[/green]")
        return

    group_counts = {}
    for item in queue:
        group_counts[item["group"]] = group_counts.get(item["group"], 0) + 1

    header = Panel.fit(
        f"[bold]审核队列[/bold]\n\n"
        f"社区: [cyan]{circle_name}[/cyan]\n"
        f"待处理: [yellow]{len(queue)}[/yellow] 项\n\n" +
        "  ".join(f"[magenta]{g}[/magenta]: {c}" for g, c in group_counts.items()),
        border_style="yellow"
    )
    console.print(header)

    if auto:
        auto_map = {"举报": "delete", "重复帖": "delete", "过期活动": "archive", "无效邀请": "delete"}
        results = {"approve": 0, "delete": 0, "archive": 0, "dismiss": 0}
        for item in queue:
            action = auto_map.get(item["group"], "dismiss")
            _apply_action(store, item, action)
            results[action] += 1
        store.save()

        rprint()
        summary = Panel.fit(
            f"[bold]自动审核完成[/bold]\n\n"
            f"通过: [green]{results['approve']}[/green]  "
            f"删除: [red]{results['delete']}[/red]  "
            f"归档: [yellow]{results['archive']}[/yellow]  "
            f"忽略: [dim]{results['dismiss']}[/dim]",
            border_style="green"
        )
        console.print(summary)
        return

    results = {"approve": 0, "delete": 0, "archive": 0, "dismiss": 0}
    processed = 0

    for item in queue:
        console.print()
        detail_panel = Panel.fit(
            f"[bold][{item['group']}] #{item['idx']}[/bold]\n\n"
            f"ID: [cyan]{item['id']}[/cyan]\n"
            f"内容: [white]{item['summary']}[/white]\n"
            f"原因: [yellow]{item['reason']}[/yellow]\n"
            f"时间: [blue]{item['time']}[/blue]\n\n"
            f"[dim]{item['detail']}[/dim]",
            border_style="magenta"
        )
        console.print(detail_panel)

        action_labels = {"a": "approve", "d": "delete", "r": "archive", "i": "dismiss"}
        action_names = {"a": "通过", "d": "删除", "r": "归档", "i": "忽略"}

        if yes:
            default_action = "d" if item["group"] in ("举报", "无效邀请") else "r"
            action = action_labels[default_action]
            rprint(f"  -> [yellow]{action_names[default_action]}[/yellow] (批量模式)")
        else:
            choice = click.prompt(
                "  操作: [a]通过 [d]删除 [r]归档 [i]忽略 [s]跳过 [q]退出",
                type=click.Choice(["a", "d", "r", "i", "s", "q"], case_sensitive=False),
                default="s"
            )
            if choice == "q":
                rprint(f"[dim]  已退出审核,已处理 {processed}/{len(queue)} 项[/dim]")
                break
            if choice == "s":
                rprint("  [dim]已跳过[/dim]")
                continue
            action = action_labels[choice]

        _apply_action(store, item, action)
        results[action] += 1
        processed += 1
        action_name = {"approve": "通过", "delete": "删除", "archive": "归档", "dismiss": "忽略"}[action]
        rprint(f"  [green]✓ 已{action_name}[/green]")

    store.save()

    console.print()
    remaining = len(queue) - processed
    summary = Panel.fit(
        f"[bold]审核完成[/bold]\n\n"
        f"已处理: [cyan]{processed}[/cyan] / {len(queue)} 项\n"
        f"  通过: [green]{results['approve']}[/green]  "
        f"删除: [red]{results['delete']}[/red]  "
        f"归档: [yellow]{results['archive']}[/yellow]  "
        f"忽略: [dim]{results['dismiss']}[/dim]\n"
        + (f"剩余: [yellow]{remaining}[/yellow] 项未处理" if remaining > 0 else "[green]全部处理完毕[/green]"),
        border_style="green"
    )
    console.print(summary)
