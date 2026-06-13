import click
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich import print as rprint
import re
from ..config import ConfigManager
from ..models import DataStore

console = Console()


DEFAULT_TAG_RULES = {
    "Python": ["python", "python3", "py"],
    "JavaScript": ["javascript", "js", "node"],
    "前端": ["前端", "react", "vue", "angular", "css", "html"],
    "后端": ["后端", "server", "api", "数据库", "mysql", "redis"],
    "运维": ["运维", "docker", "k8s", "kubernetes", "部署", "服务器"],
    "活动": ["活动", "聚会", "分享会", "比赛", "竞赛"],
    "求助": ["求助", "请问", "帮助", "怎么", "如何", "新手"],
    "资源": ["资源", "分享", "下载", "电子书", "资料"],
    "广告": ["广告", "出售", "购买", "低价", "促销", "私聊"],
    "建议": ["建议", "反馈", "希望", "能不能", "应该"],
}


@click.command()
@click.option("--keyword", "-k", multiple=True, help="关键词,可重复指定")
@click.option("--tag", "-t", multiple=True, help="要添加的标签,可重复指定")
@click.option("--auto", "-a", is_flag=True, help="使用内置规则自动打标签")
@click.option("--post-id", "-p", multiple=True, help="指定帖子 ID,不指定则处理所有无标签帖子")
@click.option("--dry-run", "-n", is_flag=True, help="预览模式,不实际修改")
@click.option("--circle", "-c", help="指定社区 ID")
def tag(keyword, tag, auto, post_id, dry_run, circle):
    """按关键词给话题打标签"""
    config_mgr = ConfigManager()
    if not config_mgr.is_logged_in():
        rprint("[red]✗ 请先使用 login 命令登录[/red]")
        return
    
    store = DataStore(config_mgr)
    target_circle = circle or config_mgr.get_current_community()
    
    if not keyword and not auto:
        rprint("[yellow]⚠ 请指定关键词 (--keyword) 或使用自动模式 (--auto)[/yellow]")
        return
    
    target_posts = []
    if post_id:
        for pid in post_id:
            if pid in store.posts:
                post = store.posts[pid]
                if not target_circle or post.circle_id == target_circle:
                    target_posts.append(post)
            else:
                rprint(f"[yellow]⚠ 帖子 {pid} 不存在,已跳过[/yellow]")
    else:
        for post in store.posts.values():
            if not target_circle or post.circle_id == target_circle:
                target_posts.append(post)
    
    if not target_posts:
        rprint("[yellow]⚠ 没有找到符合条件的帖子[/yellow]")
        return
    
    results = []
    
    for post in target_posts:
        content = f"{post.title} {post.content}".lower()
        new_tags = set(post.tags)
        matched_keywords = []
        
        if auto:
            for tag_name, keywords in DEFAULT_TAG_RULES.items():
                for kw in keywords:
                    if kw.lower() in content:
                        new_tags.add(tag_name)
                        matched_keywords.append(kw)
                        break
        
        if keyword and tag:
            for kw in keyword:
                if kw.lower() in content:
                    for t in tag:
                        new_tags.add(t)
                    matched_keywords.append(kw)
        
        if matched_keywords:
            old_tags = set(post.tags)
            added_tags = new_tags - old_tags
            
            if added_tags and not dry_run:
                store.update_post(post.id, tags=list(new_tags))
            
            results.append({
                "post": post,
                "matched": matched_keywords,
                "added": list(added_tags),
                "all_tags": list(new_tags),
            })
    
    if not results:
        rprint("[dim]ℹ 没有匹配到任何关键词[/dim]")
        return
    
    table = Table(title="🏷️ 标签处理结果", show_lines=True)
    table.add_column("帖子 ID", style="cyan")
    table.add_column("标题", style="magenta", overflow="fold")
    table.add_column("匹配关键词", style="yellow", overflow="fold")
    table.add_column("新增标签", style="green")
    table.add_column("所有标签", style="blue")
    
    for r in results:
        table.add_row(
            r["post"].id,
            r["post"].title,
            ", ".join(r["matched"]),
            ", ".join(r["added"]) if r["added"] else "-",
            ", ".join(r["all_tags"])
        )
    
    console.print(table)
    
    mode = "[yellow](预览模式)[/yellow]" if dry_run else ""
    summary = Panel.fit(
        f"[bold]标签处理完成 {mode}[/bold]\n\n"
        f"处理帖子: [cyan]{len(target_posts)}[/cyan] 条\n"
        f"匹配成功: [green]{len(results)}[/green] 条\n"
        f"平均新增标签: [blue]{sum(len(r['added']) for r in results) / max(len(results), 1):.1f}[/blue] 个",
        border_style="yellow"
    )
    console.print(summary)
