import os
import json
from pathlib import Path
from typing import Optional, Dict, Any
from dataclasses import dataclass, asdict


@dataclass
class UserConfig:
    username: str
    token: str
    current_community: Optional[str] = None
    communities: Dict[str, str] = None


class ConfigManager:
    def __init__(self, config_dir: Optional[str] = None):
        self.config_dir = Path(config_dir) if config_dir else Path.home() / ".community_cli"
        self.config_file = self.config_dir / "config.json"
        self.data_dir = self.config_dir / "data"
        self._ensure_dirs()

    def _ensure_dirs(self) -> None:
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.data_dir.mkdir(parents=True, exist_ok=True)

    def load_config(self) -> Optional[UserConfig]:
        if not self.config_file.exists():
            return None
        try:
            with open(self.config_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            return UserConfig(**data)
        except (json.JSONDecodeError, KeyError, TypeError, UnicodeDecodeError):
            self.config_file.unlink(missing_ok=True)
            return None

    def save_config(self, config: UserConfig) -> None:
        with open(self.config_file, "w", encoding="utf-8") as f:
            json.dump(asdict(config), f, ensure_ascii=False, indent=2)

    def update_community(self, community_id: str, community_name: str) -> None:
        config = self.load_config() or UserConfig(username="", token="")
        if config.communities is None:
            config.communities = {}
        config.communities[community_id] = community_name
        config.current_community = community_id
        self.save_config(config)

    def get_current_community(self) -> Optional[str]:
        config = self.load_config()
        return config.current_community if config else None

    def get_community_name(self, community_id: str) -> str:
        config = self.load_config()
        if config and config.communities and community_id in config.communities:
            return config.communities[community_id]
        return community_id

    def is_logged_in(self) -> bool:
        config = self.load_config()
        return config is not None and bool(config.username and config.token)

    def get_data_path(self, filename: str) -> Path:
        return self.data_dir / filename
