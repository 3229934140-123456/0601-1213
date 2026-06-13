import click
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich import print as rprint
from pathlib import Path
import json
import csv
from datetime import datetime
from ..config import ConfigManager
from ..models import DataStore

console = Console()


@click.command()
@click.option("--type", "-t", "export_type", type=click.Choice(["members", "activity", "violations", "all"]), default="all", help="导出类型")
@click.option("--format", "-f", "export_format", type=click.Choice(["csv", "json", "excel"]), default="csv", help="导出格式")
@click.option("--output", "-o", help="输出目录,默认为当前目录")
@click.option("--days", "-d", type=int, default=30, help="统计最近多少天的活跃度")
@click.option("--circle", "-c", help="指定社区 ID")
def export(export_type, export_format, output, days, circle):
    """导出成员、活跃度和违规记录"""
    config_mgr = ConfigManager()
    if not config_mgr.is_logged_in():
        rprint("[red]✗ 请先使用 login 命令登录[/red]")
        return
    
    store = DataStore(config_mgr)
    target_circle = circle or config_mgr.get_current_community()
    
    output_dir = Path(output) if output else Path.cwd()
    output_dir.mkdir(parents=True, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    exported_files = []
    
    def save_data(data, filename_prefix, columns=None):
        filename = f"{filename_prefix}_{timestamp}.{export_format}"
        filepath = output_dir / filename
        
        if export_format == "json":
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2, default=str)
        elif export_format == "csv":
            with open(filepath, "w", encoding="utf-8-sig", newline="") as f:
                if columns:
                    writer = csv.DictWriter(f, fieldnames=columns)
                    writer.writeheader()
                    for row in data:
                        writer.writerow({k: row.get(k, "") for k in columns})
                else:
                    writer = csv.DictWriter(f, fieldnames=data[0].keys() if data else [])
                    writer.writeheader()
                    writer.writerows(data)
        elif export_format == "excel":
            try:
                import pandas as pd
                df = pd.DataFrame(data)
                if columns:
                    df = df[columns]
                df.to_excel(filepath, index=False)
            except ImportError:
                rprint("[yellow]⚠ 未安装 pandas,改用 CSV 格式[/yellow]")
                filepath = filepath.with_suffix(".csv")
                save_data(data, filename_prefix, columns)
                return
        
        exported_files.append(filepath)
        return filepath
    
    if export_type in ["members", "all"]:
        members_data = []
        for user in store.users.values():
            user_posts = [p for p in store.get_posts_by_author(user.id) if not target_circle or p.circle_id == target_circle]
            members_data.append({
                "用户ID": user.id,
                "用户名": user.username,
                "昵称": user.nickname,
                "邮箱": user.email,
                "角色": user.role,
                "加入时间": user.join_date[:10] if user.join_date else "",
                "发帖数": len(user_posts),
                "评论数": user.comment_count,
                "违规次数": user.violation_count,
                "是否禁言": "是" if user.is_muted else "否",
                "最后活跃": user.last_active[:19].replace("T", " ") if user.last_active else "",
            })
        
        filepath = save_data(members_data, "members", [
            "用户ID", "用户名", "昵称", "邮箱", "角色", "加入时间",
            "发帖数", "评论数", "违规次数", "是否禁言", "最后活跃"
        ])
        rprint(f"[green]✓ 已导出 {len(members_data)} 条成员记录 -> {filepath}[/green]")
    
    if export_type in ["activity", "all"]:
        from datetime import datetime, timedelta
        cutoff = (datetime.now() - timedelta(days=days)).isoformat()
        
        activity_data = []
        for post in store.posts.values():
            if post.created_at >= cutoff:
                if not target_circle or post.circle_id == target_circle:
                    activity_data.append({
                        "内容ID": post.id,
                        "类型": "帖子",
                        "标题": post.title,
                        "作者ID": post.author_id,
                        "作者": post.author_name,
                        "社区": post.circle_name,
                        "浏览量": post.view_count,
                        "点赞数": post.like_count,
                        "评论数": post.comment_count,
                        "标签": ",".join(post.tags),
                        "发布时间": post.created_at[:19].replace("T", " "),
                    })
        
        for comment in store.comments.values():
            if comment.created_at >= cutoff:
                post = store.posts.get(comment.post_id)
                if post and (not target_circle or post.circle_id == target_circle):
                    activity_data.append({
                        "内容ID": comment.id,
                        "类型": "评论",
                        "标题": f"评论: {post.title[:30]}...",
                        "作者ID": comment.author_id,
                        "作者": comment.author_name,
                        "社区": post.circle_name,
                        "浏览量": "",
                        "点赞数": comment.like_count,
                        "评论数": "",
                        "标签": "",
                        "发布时间": comment.created_at[:19].replace("T", " "),
                    })
        
        activity_data.sort(key=lambda x: x["发布时间"], reverse=True)
        
        filepath = save_data(activity_data, "activity", [
            "内容ID", "类型", "标题", "作者ID", "作者", "社区",
            "浏览量", "点赞数", "评论数", "标签", "发布时间"
        ])
        rprint(f"[green]✓ 已导出 {len(activity_data)} 条活跃记录 -> {filepath}[/green]")
    
    if export_type in ["violations", "all"]:
        violations_data = []
        
        for report in store.reports.values():
            if report.target_type == "post":
                target = store.posts.get(report.target_id)
                target_title = target.title if target else "(已删除)"
                target_author = target.author_name if target else ""
            elif report.target_type == "comment":
                target = store.comments.get(report.target_id)
                target_title = target.content[:50] if target else "(已删除)"
                target_author = target.author_name if target else ""
            else:
                target_title = ""
                target_author = ""
            
            violations_data.append({
                "举报ID": report.id,
                "目标类型": report.target_type,
                "目标ID": report.target_id,
                "目标内容": target_title,
                "目标作者": target_author,
                "举报人ID": report.reporter_id,
                "举报人": report.reporter_name,
                "举报原因": report.reason,
                "详细描述": report.description,
                "举报时间": report.created_at[:19].replace("T", " "),
                "处理状态": report.status,
            })
        
        muted_users = [u for u in store.users.values() if u.violation_count > 0]
        for user in muted_users:
            violations_data.append({
                "举报ID": "MUTE-" + user.id,
                "目标类型": "用户",
                "目标ID": user.id,
                "目标内容": user.mute_reason or "",
                "目标作者": user.nickname,
                "举报人ID": "system",
                "举报人": "系统",
                "举报原因": "违规禁言",
                "详细描述": user.mute_reason or "",
                "举报时间": "",
                "处理状态": "已处理",
            })
        
        filepath = save_data(violations_data, "violations", [
            "举报ID", "目标类型", "目标ID", "目标内容", "目标作者",
            "举报人ID", "举报人", "举报原因", "详细描述", "举报时间", "处理状态"
        ])
        rprint(f"[green]✓ 已导出 {len(violations_data)} 条违规记录 -> {filepath}[/green]")
    
    console.print()
    summary = Panel.fit(
        f"[bold]数据导出完成[/bold]\n\n"
        f"导出类型: [cyan]{export_type}[/cyan]\n"
        f"导出格式: [magenta]{export_format}[/magenta]\n"
        f"文件数量: [green]{len(exported_files)}[/green] 个\n\n" +
        "\n".join(f"  • {f.name}" for f in exported_files),
        border_style="blue"
    )
    console.print(summary)
