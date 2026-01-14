"""
存储抽象层 - 支持多种后端存储
"""
import json
import os
import secrets
import logging
from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from typing import Dict, Optional, Any
from pathlib import Path

logger = logging.getLogger(__name__)


class BaseStorage(ABC):
    """存储抽象基类"""

    @abstractmethod
    def save_state(self, state: str, data: Dict[str, Any], ttl: int = 600) -> bool:
        """
        保存 OAuth state（用于 CSRF 防护）

        Args:
            state: 随机生成的 state 字符串
            data: 关联的数据
            ttl: 过期时间（秒），默认 10 分钟
        """
        pass

    @abstractmethod
    def get_and_delete_state(self, state: str) -> Optional[Dict[str, Any]]:
        """
        获取并删除 state（一次性使用）

        Returns:
            关联的数据，如果不存在或已过期返回 None
        """
        pass

    @abstractmethod
    def save_user(self, user: "GoogleUser") -> bool:
        """保存用户信息"""
        pass

    @abstractmethod
    def get_user_by_google_id(self, google_id: str) -> Optional["GoogleUser"]:
        """通过 Google ID 获取用户"""
        pass

    @abstractmethod
    def get_user_by_local_id(self, local_user_id: str) -> Optional["GoogleUser"]:
        """通过本地用户 ID 获取用户"""
        pass

    @abstractmethod
    def link_google_user(self, google_id: str, local_user_id: str) -> bool:
        """关联 Google 用户和本地用户"""
        pass


class MemoryStorage(BaseStorage):
    """内存存储（适用于开发测试，不适合生产环境）"""

    def __init__(self):
        self._states: Dict[str, tuple[Dict[str, Any], datetime]] = {}
        self._users_by_google_id: Dict[str, "GoogleUser"] = {}
        self._users_by_local_id: Dict[str, "GoogleUser"] = {}
        self._user_links: Dict[str, str] = {}  # google_id -> local_user_id

    def save_state(self, state: str, data: Dict[str, Any], ttl: int = 600) -> bool:
        """保存 state 到内存"""
        expires_at = datetime.utcnow() + timedelta(seconds=ttl)
        self._states[state] = (data, expires_at)
        logger.debug(f"[MemoryStorage] Saved state: {state}")
        return True

    def get_and_delete_state(self, state: str) -> Optional[Dict[str, Any]]:
        """获取并删除 state"""
        if state not in self._states:
            logger.warning(f"[MemoryStorage] State not found: {state}")
            return None

        data, expires_at = self._states[state]

        # 检查是否过期
        if datetime.utcnow() > expires_at:
            del self._states[state]
            logger.warning(f"[MemoryStorage] State expired: {state}")
            return None

        del self._states[state]
        logger.debug(f"[MemoryStorage] Retrieved and deleted state: {state}")
        return data

    def save_user(self, user: "GoogleUser") -> bool:
        """保存用户到内存"""
        self._users_by_google_id[user.google_id] = user
        if user.local_user_id:
            self._users_by_local_id[user.local_user_id] = user
            self._user_links[user.google_id] = user.local_user_id
        logger.debug(f"[MemoryStorage] Saved user: {user.google_id}")
        return True

    def get_user_by_google_id(self, google_id: str) -> Optional["GoogleUser"]:
        """通过 Google ID 获取用户"""
        return self._users_by_google_id.get(google_id)

    def get_user_by_local_id(self, local_user_id: str) -> Optional["GoogleUser"]:
        """通过本地用户 ID 获取用户"""
        return self._users_by_local_id.get(local_user_id)

    def link_google_user(self, google_id: str, local_user_id: str) -> bool:
        """关联 Google 用户和本地用户"""
        self._user_links[google_id] = local_user_id
        user = self._users_by_google_id.get(google_id)
        if user:
            user.local_user_id = local_user_id
            self._users_by_local_id[local_user_id] = user
        logger.info(f"[MemoryStorage] Linked google_id={google_id} to local_user_id={local_user_id}")
        return True

    def clear(self):
        """清空所有数据（主要用于测试）"""
        self._states.clear()
        self._users_by_google_id.clear()
        self._users_by_local_id.clear()
        self._user_links.clear()


class JsonFileStorage(BaseStorage):
    """JSON 文件存储（适用于小型应用）"""

    def __init__(self, data_dir: str = "./data"):
        """
        初始化 JSON 文件存储

        Args:
            data_dir: 数据存储目录
        """
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)

        self.states_file = self.data_dir / "oauth_states.json"
        self.users_file = self.data_dir / "google_users.json"
        self.links_file = self.data_dir / "user_links.json"

        # 确保文件存在
        self.states_file.touch()
        self.users_file.touch()
        self.links_file.touch()

    def _load_json(self, filepath: Path, default: Any = None) -> Any:
        """加载 JSON 文件"""
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, FileNotFoundError):
            return default if default is not None else {}

    def _save_json(self, filepath: Path, data: Any):
        """保存 JSON 文件"""
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def save_state(self, state: str, data: Dict[str, Any], ttl: int = 600) -> bool:
        """保存 state"""
        try:
            states = self._load_json(self.states_file, {"states": {}})
            expires_at = (datetime.utcnow() + timedelta(seconds=ttl)).isoformat()

            states["states"][state] = {
                "data": data,
                "expires_at": expires_at,
            }
            self._save_json(self.states_file, states)
            logger.debug(f"[JsonFileStorage] Saved state: {state}")
            return True
        except Exception as e:
            logger.error(f"[JsonFileStorage] Failed to save state: {e}")
            return False

    def get_and_delete_state(self, state: str) -> Optional[Dict[str, Any]]:
        """获取并删除 state"""
        try:
            states = self._load_json(self.states_file, {"states": {}})

            if state not in states["states"]:
                logger.warning(f"[JsonFileStorage] State not found: {state}")
                return None

            state_data = states["states"][state]

            # 检查过期
            expires_at_str = state_data.get("expires_at")
            if expires_at_str:
                try:
                    expires_at = datetime.fromisoformat(expires_at_str)
                    if datetime.utcnow() > expires_at:
                        del states["states"][state]
                        self._save_json(self.states_file, states)
                        logger.warning(f"[JsonFileStorage] State expired: {state}")
                        return None
                except ValueError:
                    pass

            # 获取数据并删除
            data = state_data.get("data")
            del states["states"][state]
            self._save_json(self.states_file, states)

            logger.debug(f"[JsonFileStorage] Retrieved and deleted state: {state}")
            return data
        except Exception as e:
            logger.error(f"[JsonFileStorage] Failed to get state: {e}")
            return None

    def save_user(self, user: "GoogleUser") -> bool:
        """保存用户"""
        try:
            from .user import GoogleUser

            users = self._load_json(self.users_file, {"users": {}})
            users["users"][user.google_id] = user.to_dict()
            self._save_json(self.users_file, users)
            logger.info(f"[JsonFileStorage] Saved user: {user.google_id}")
            return True
        except Exception as e:
            logger.error(f"[JsonFileStorage] Failed to save user: {e}")
            return False

    def get_user_by_google_id(self, google_id: str) -> Optional["GoogleUser"]:
        """通过 Google ID 获取用户"""
        try:
            from .user import GoogleUser

            users = self._load_json(self.users_file, {"users": {}})
            user_data = users["users"].get(google_id)

            if user_data:
                return GoogleUser.from_dict(user_data)
            return None
        except Exception as e:
            logger.error(f"[JsonFileStorage] Failed to get user: {e}")
            return None

    def get_user_by_local_id(self, local_user_id: str) -> Optional["GoogleUser"]:
        """通过本地用户 ID 获取用户"""
        try:
            from .user import GoogleUser

            users = self._load_json(self.users_file, {"users": {}})

            for user_data in users["users"].values():
                if user_data.get("local_user_id") == local_user_id:
                    return GoogleUser.from_dict(user_data)
            return None
        except Exception as e:
            logger.error(f"[JsonFileStorage] Failed to get user by local_id: {e}")
            return None

    def link_google_user(self, google_id: str, local_user_id: str) -> bool:
        """关联 Google 用户和本地用户"""
        try:
            links = self._load_json(self.links_file, {"links": {}})
            links["links"][google_id] = local_user_id
            self._save_json(self.links_file, links)

            # 更新用户的 local_user_id
            user = self.get_user_by_google_id(google_id)
            if user:
                user.local_user_id = local_user_id
                self.save_user(user)

            logger.info(f"[JsonFileStorage] Linked google_id={google_id} to local_user_id={local_user_id}")
            return True
        except Exception as e:
            logger.error(f"[JsonFileStorage] Failed to link user: {e}")
            return False

    def cleanup_expired_states(self):
        """清理过期的 states"""
        try:
            states = self._load_json(self.states_file, {"states": {}})
            now = datetime.utcnow()
            expired_states = []

            for state, state_data in states["states"].items():
                expires_at_str = state_data.get("expires_at")
                if expires_at_str:
                    try:
                        expires_at = datetime.fromisoformat(expires_at_str)
                        if now > expires_at:
                            expired_states.append(state)
                    except ValueError:
                        expired_states.append(state)

            for state in expired_states:
                del states["states"][state]

            if expired_states:
                self._save_json(self.states_file, states)
                logger.info(f"[JsonFileStorage] Cleaned up {len(expired_states)} expired states")

        except Exception as e:
            logger.error(f"[JsonFileStorage] Failed to cleanup states: {e}")
