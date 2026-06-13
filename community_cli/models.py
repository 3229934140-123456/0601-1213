from dataclasses import dataclass, field, asdict
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
import json
import uuid
from pathlib import Path
from .config import ConfigManager


@dataclass
class User:
    id: str
    username: str
    nickname: str
    email: str
    role: str
    join_date: str
    is_muted: bool = False
    mute_until: Optional[str] = None
    mute_reason: Optional[str] = None
    post_count: int = 0
    comment_count: int = 0
    violation_count: int = 0
    last_active: str = ""


@dataclass
class Post:
    id: str
    author_id: str
    author_name: str
    title: str
    content: str
    circle_id: str
    circle_name: str
    tags: List[str] = field(default_factory=list)
    is_pinned: bool = False
    is_featured: bool = False
    view_count: int = 0
    like_count: int = 0
    comment_count: int = 0
    created_at: str = ""
    updated_at: str = ""
    status: str = "active"


@dataclass
class Comment:
    id: str
    post_id: str
    author_id: str
    author_name: str
    content: str
    like_count: int = 0
    created_at: str = ""
    status: str = "active"


@dataclass
class Report:
    id: str
    target_type: str
    target_id: str
    reporter_id: str
    reporter_name: str
    reason: str
    description: str
    created_at: str = ""
    status: str = "pending"


@dataclass
class Activity:
    id: str
    title: str
    description: str
    circle_id: str
    organizer_id: str
    start_time: str
    end_time: str
    max_participants: int
    current_participants: int = 0
    status: str = "active"


@dataclass
class Invitation:
    id: str
    inviter_id: str
    inviter_name: str
    invitee_email: str
    circle_id: str
    created_at: str
    expires_at: str
    status: str = "pending"


@dataclass
class Announcement:
    id: str
    title: str
    content: str
    circle_id: str
    created_by: str
    created_at: str
    is_published: bool = False


class DataStore:
    def __init__(self, config_manager: ConfigManager):
        self.config = config_manager
        self.users: Dict[str, User] = {}
        self.posts: Dict[str, Post] = {}
        self.comments: Dict[str, Comment] = {}
        self.reports: Dict[str, Report] = {}
        self.activities: Dict[str, Activity] = {}
        self.invitations: Dict[str, Invitation] = {}
        self.announcements: Dict[str, Announcement] = {}
        self.circles: Dict[str, str] = {
            "c001": "技术讨论区",
            "c002": "产品反馈圈",
            "c003": "线下活动群",
            "c004": "新手帮助圈",
            "c005": "资源分享区",
        }
        self._load_or_seed()

    def _seed_data(self) -> None:
        now = datetime.now()
        self.users = {
            "u001": User("u001", "alice", "爱丽丝", "alice@example.com", "admin", (now - timedelta(days=365)).isoformat(), post_count=45, comment_count=128, last_active=(now - timedelta(hours=1)).isoformat()),
            "u002": User("u002", "bob", "鲍勃", "bob@example.com", "member", (now - timedelta(days=200)).isoformat(), post_count=23, comment_count=89, last_active=(now - timedelta(hours=2)).isoformat()),
            "u003": User("u003", "charlie", "查理", "charlie@example.com", "member", (now - timedelta(days=150)).isoformat(), post_count=67, comment_count=234, last_active=(now - timedelta(minutes=30)).isoformat()),
            "u004": User("u004", "diana", "黛安娜", "diana@example.com", "member", (now - timedelta(days=100)).isoformat(), post_count=12, comment_count=45, last_active=(now - timedelta(days=3)).isoformat()),
            "u005": User("u005", "eve", "伊芙", "eve@example.com", "member", (now - timedelta(days=50)).isoformat(), post_count=8, comment_count=23, violation_count=2, last_active=(now - timedelta(hours=5)).isoformat()),
            "u006": User("u006", "frank", "弗兰克", "frank@example.com", "member", (now - timedelta(days=30)).isoformat(), post_count=5, comment_count=12, last_active=(now - timedelta(days=7)).isoformat()),
            "u007": User("u007", "grace", "格蕾丝", "grace@example.com", "member", (now - timedelta(days=180)).isoformat(), post_count=34, comment_count=156, last_active=(now - timedelta(hours=8)).isoformat()),
            "u008": User("u008", "henry", "亨利", "henry@example.com", "member", (now - timedelta(days=90)).isoformat(), post_count=15, comment_count=67, last_active=(now - timedelta(days=1)).isoformat()),
        }

        self.posts = {
            "p001": Post("p001", "u002", "鲍勃", "Python 3.12 新特性详解", "Python 3.12 带来了很多令人兴奋的新特性，包括更好的类型提示、性能优化等...", "c001", "技术讨论区", tags=["Python", "技术"], is_pinned=True, view_count=1520, like_count=89, comment_count=23, created_at=(now - timedelta(days=5)).isoformat(), updated_at=(now - timedelta(days=5)).isoformat()),
            "p002": Post("p002", "u003", "查理", "Python 3.12 版本升级指南", "如何从 Python 3.10 升级到 3.12，需要注意哪些兼容性问题...", "c001", "技术讨论区", tags=["Python", "升级"], view_count=890, like_count=45, comment_count=12, created_at=(now - timedelta(days=3)).isoformat(), updated_at=(now - timedelta(days=3)).isoformat()),
            "p003": Post("p003", "u003", "查理", "产品建议：增加深色模式", "建议在后台管理界面增加深色模式选项，方便夜间使用...", "c002", "产品反馈圈", tags=["建议", "UI"], view_count=456, like_count=34, comment_count=8, created_at=(now - timedelta(days=2)).isoformat(), updated_at=(now - timedelta(days=2)).isoformat()),
            "p004": Post("p004", "u007", "格蕾丝", "本周线下技术分享会", "本周六下午 2 点，我们将举办线下技术分享会，主题是微服务架构...", "c003", "线下活动群", tags=["活动", "分享"], is_featured=True, view_count=789, like_count=67, comment_count=34, created_at=(now - timedelta(days=4)).isoformat(), updated_at=(now - timedelta(days=4)).isoformat()),
            "p005": Post("p005", "u004", "黛安娜", "新手求助：如何快速上手？", "刚加入社区，请问有什么学习资源推荐吗？", "c004", "新手帮助圈", tags=["求助", "新手"], view_count=234, like_count=12, comment_count=15, created_at=(now - timedelta(days=1)).isoformat(), updated_at=(now - timedelta(hours=12)).isoformat()),
            "p006": Post("p006", "u005", "伊芙", "免费电子书分享", "整理了一批优质的技术电子书，需要的朋友可以下载...", "c005", "资源分享区", tags=["资源", "电子书"], view_count=2340, like_count=234, comment_count=56, created_at=(now - timedelta(days=7)).isoformat(), updated_at=(now - timedelta(days=6)).isoformat()),
            "p007": Post("p007", "u002", "鲍勃", "Docker 最佳实践", "分享一下我在生产环境中使用 Docker 的一些经验...", "c001", "技术讨论区", tags=["Docker", "运维"], view_count=1230, like_count=78, comment_count=23, created_at=(now - timedelta(days=10)).isoformat(), updated_at=(now - timedelta(days=8)).isoformat()),
            "p008": Post("p008", "u008", "亨利", "React 性能优化技巧", "分享几个实用的 React 性能优化技巧...", "c001", "技术讨论区", tags=["React", "前端"], view_count=890, like_count=56, comment_count=18, created_at=(now - timedelta(hours=6)).isoformat(), updated_at=(now - timedelta(hours=6)).isoformat()),
            "p009": Post("p009", "u005", "伊芙", "【广告】低价出售二手电脑", "九成新游戏本低价出售，有意者私聊...", "c001", "技术讨论区", tags=[], view_count=120, like_count=2, comment_count=3, status="reported", created_at=(now - timedelta(hours=2)).isoformat(), updated_at=(now - timedelta(hours=2)).isoformat()),
            "p010": Post("p010", "u003", "查理", "免费电子书分享（重复）", "整理了一批优质的技术电子书，需要的朋友可以下载...", "c005", "资源分享区", tags=["资源"], view_count=80, like_count=5, comment_count=2, created_at=(now - timedelta(hours=1)).isoformat(), updated_at=(now - timedelta(hours=1)).isoformat()),
        }

        self.comments = {
            "c001": Comment("c001", "p001", "u003", "查理", "写得很好，期待更多内容！", like_count=12, created_at=(now - timedelta(days=4)).isoformat()),
            "c002": Comment("c002", "p001", "u007", "格蕾丝", "请问性能提升具体有多少？", like_count=5, created_at=(now - timedelta(days=4)).isoformat()),
            "c003": Comment("c003", "p003", "u002", "鲍勃", "强烈支持，深色模式很有必要", like_count=8, created_at=(now - timedelta(days=2)).isoformat()),
            "c004": Comment("c004", "p004", "u008", "亨利", "已报名，期待！", like_count=3, created_at=(now - timedelta(days=3)).isoformat()),
            "c005": Comment("c005", "p005", "u002", "鲍勃", "可以先看精华区的新手教程", like_count=6, created_at=(now - timedelta(days=1)).isoformat()),
            "c006": Comment("c006", "p006", "u004", "黛安娜", "感谢分享！", like_count=15, created_at=(now - timedelta(days=6)).isoformat()),
            "c007": Comment("c007", "p009", "u007", "格蕾丝", "这里不允许发广告", like_count=4, status="reported", created_at=(now - timedelta(hours=1)).isoformat()),
            "c008": Comment("c008", "p008", "u002", "鲍勃", "学到了，谢谢分享", like_count=2, created_at=(now - timedelta(hours=3)).isoformat()),
            "c009": Comment("c009", "p001", "u005", "伊芙", "楼主说得太对了！！！", like_count=1, created_at=(now - timedelta(hours=30)).isoformat()),
            "c010": Comment("c010", "p007", "u003", "查理", "收藏了，很实用", like_count=7, created_at=(now - timedelta(days=8)).isoformat()),
        }

        self.reports = {
            "r001": Report("r001", "post", "p009", "u007", "格蕾丝", "垃圾广告", "这个帖子是广告，违反社区规则", created_at=(now - timedelta(hours=1)).isoformat()),
            "r002": Report("r002", "comment", "c007", "u002", "鲍勃", "不友善言论", "这个评论语气不友好", created_at=(now - timedelta(minutes=30)).isoformat()),
            "r003": Report("r003", "post", "p010", "u004", "黛安娜", "重复内容", "这个帖子和 p006 内容重复", created_at=(now - timedelta(minutes=15)).isoformat()),
        }

        self.activities = {
            "a001": Activity("a001", "线下技术分享会", "本周六技术分享", "c003", "u003", (now + timedelta(days=2)).isoformat(), (now + timedelta(days=2, hours=3)).isoformat(), 50, 34),
            "a002": Activity("a002", "线上编程比赛", "月度编程挑战赛", "c001", "u007", (now + timedelta(days=7)).isoformat(), (now + timedelta(days=7, hours=4)).isoformat(), 100, 78),
            "a003": Activity("a003", "老活动", "已过期的活动", "c003", "u002", (now - timedelta(days=10)).isoformat(), (now - timedelta(days=10, hours=3)).isoformat(), 30, 25, status="ended"),
            "a004": Activity("a004", "元旦联欢会", "新年庆祝活动", "c003", "u003", (now - timedelta(days=180)).isoformat(), (now - timedelta(days=180, hours=5)).isoformat(), 100, 95, status="ended"),
        }

        self.invitations = {
            "i001": Invitation("i001", "u002", "鲍勃", "newuser1@example.com", "c001", (now - timedelta(days=5)).isoformat(), (now - timedelta(days=1)).isoformat(), status="expired"),
            "i002": Invitation("i002", "u003", "查理", "newuser2@example.com", "c002", (now - timedelta(days=2)).isoformat(), (now + timedelta(days=5)).isoformat()),
            "i003": Invitation("i003", "u007", "格蕾丝", "invalid-email", "c003", (now - timedelta(days=1)).isoformat(), (now + timedelta(days=6)).isoformat(), status="invalid"),
            "i004": Invitation("i004", "u008", "亨利", "newuser4@example.com", "c001", (now - timedelta(hours=2)).isoformat(), (now + timedelta(days=7)).isoformat()),
        }

        self.announcements = {
            "an001": Announcement("an001", "系统维护通知", "本周六凌晨 2-4 点进行系统维护", "c001", "u001", (now - timedelta(days=1)).isoformat()),
            "an002": Announcement("an002", "社区规则更新", "新版社区规则已发布，请大家遵守", "c001", "u001", (now - timedelta(hours=3)).isoformat()),
        }

    def _load_or_seed(self) -> None:
        data_file = self.config.get_data_path("datastore.json")
        if data_file.exists():
            try:
                with open(data_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self._load_from_dict(data)
                return
            except (json.JSONDecodeError, KeyError):
                pass
        self._seed_data()
        self._save()

    def _load_from_dict(self, data: Dict[str, Any]) -> None:
        self.users = {k: User(**v) for k, v in data.get("users", {}).items()}
        self.posts = {k: Post(**v) for k, v in data.get("posts", {}).items()}
        self.comments = {k: Comment(**v) for k, v in data.get("comments", {}).items()}
        self.reports = {k: Report(**v) for k, v in data.get("reports", {}).items()}
        self.activities = {k: Activity(**v) for k, v in data.get("activities", {}).items()}
        self.invitations = {k: Invitation(**v) for k, v in data.get("invitations", {}).items()}
        self.announcements = {k: Announcement(**v) for k, v in data.get("announcements", {}).items()}
        self.circles = data.get("circles", self.circles)

    def _save(self) -> None:
        data_file = self.config.get_data_path("datastore.json")
        data = {
            "users": {k: asdict(v) for k, v in self.users.items()},
            "posts": {k: asdict(v) for k, v in self.posts.items()},
            "comments": {k: asdict(v) for k, v in self.comments.items()},
            "reports": {k: asdict(v) for k, v in self.reports.items()},
            "activities": {k: asdict(v) for k, v in self.activities.items()},
            "invitations": {k: asdict(v) for k, v in self.invitations.items()},
            "announcements": {k: asdict(v) for k, v in self.announcements.items()},
            "circles": self.circles,
        }
        with open(data_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def save(self) -> None:
        self._save()

    def add_post(self, post: Post) -> str:
        if not post.id:
            post.id = f"p{uuid.uuid4().hex[:8]}"
        self.posts[post.id] = post
        self._save()
        return post.id

    def add_comment(self, comment: Comment) -> str:
        if not comment.id:
            comment.id = f"c{uuid.uuid4().hex[:8]}"
        self.comments[comment.id] = comment
        self._save()
        return comment.id

    def update_post(self, post_id: str, **kwargs) -> Optional[Post]:
        if post_id in self.posts:
            for k, v in kwargs.items():
                setattr(self.posts[post_id], k, v)
            self.posts[post_id].updated_at = datetime.now().isoformat()
            self._save()
            return self.posts[post_id]
        return None

    def get_posts_by_circle(self, circle_id: str) -> List[Post]:
        return [p for p in self.posts.values() if p.circle_id == circle_id]

    def get_posts_by_author(self, author_id: str) -> List[Post]:
        return [p for p in self.posts.values() if p.author_id == author_id]

    def get_reports_pending(self) -> List[Report]:
        return [r for r in self.reports.values() if r.status == "pending"]

    def get_active_users(self, days: int = 7) -> List[User]:
        cutoff = datetime.now() - timedelta(days=days)
        return [u for u in self.users.values() if u.last_active >= cutoff.isoformat()]
