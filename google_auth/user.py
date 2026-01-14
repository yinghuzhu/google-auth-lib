"""
Google 用户信息模型
"""
from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Optional, Dict, Any


@dataclass
class GoogleUser:
    """Google OAuth 用户信息"""

    # Google 提供的唯一标识
    google_id: str

    # 基本信息
    email: str
    name: Optional[str] = None
    given_name: Optional[str] = None
    family_name: Optional[str] = None
    picture: Optional[str] = None
    locale: Optional[str] = None
    email_verified: bool = False

    # 本地用户 ID（由应用程序生成）
    local_user_id: Optional[str] = None

    # 认证信息
    access_token: Optional[str] = None
    refresh_token: Optional[str] = None
    token_expires_at: Optional[datetime] = None

    # 时间戳
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    last_login_at: datetime = field(default_factory=datetime.utcnow)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典（用于序列化）"""
        data = asdict(self)
        # 处理 datetime 对象
        for key, value in data.items():
            if isinstance(value, datetime):
                data[key] = value.isoformat()
        return data

    @classmethod
    def from_google_response(cls, data: Dict[str, Any]) -> "GoogleUser":
        """
        从 Google API 响应创建用户对象

        Args:
            data: Google userinfo API 返回的 JSON 数据

        Google userinfo API 响应示例：
            {
                "id": "123456789",
                "email": "user@example.com",
                "verified_email": true,
                "name": "John Doe",
                "given_name": "John",
                "family_name": "Doe",
                "picture": "https://...",
                "locale": "en"
            }
        """
        return cls(
            google_id=data.get("id", ""),
            email=data.get("email", ""),
            name=data.get("name"),
            given_name=data.get("given_name"),
            family_name=data.get("family_name"),
            picture=data.get("picture"),
            locale=data.get("locale"),
            email_verified=data.get("verified_email", False),
        )

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "GoogleUser":
        """从字典恢复用户对象（用于反序列化）"""
        # 处理 datetime 字符串
        for key in ["created_at", "updated_at", "last_login_at", "token_expires_at"]:
            if key in data and isinstance(data[key], str):
                try:
                    data[key] = datetime.fromisoformat(data[key])
                except (ValueError, TypeError):
                    data[key] = None
        return cls(**data)

    def update_last_login(self):
        """更新最后登录时间"""
        self.last_login_at = datetime.utcnow()
        self.updated_at = datetime.utcnow()

    def set_tokens(
        self, access_token: str, refresh_token: Optional[str], expires_in: int
    ):
        """
        设置 OAuth tokens

        Args:
            access_token: 访问令牌
            refresh_token: 刷新令牌（可选）
            expires_in: 过期时间（秒）
        """
        self.access_token = access_token
        self.refresh_token = refresh_token
        if expires_in:
            self.token_expires_at = datetime.utcnow().replace(
                second=0, microsecond=0
            ) + __import__("datetime").timedelta(seconds=expires_in)

    def is_token_expired(self) -> bool:
        """检查 access token 是否过期"""
        if not self.token_expires_at:
            return False
        return datetime.utcnow() >= self.token_expires_at

    def __repr__(self) -> str:
        return f"<GoogleUser google_id={self.google_id} email={self.email}>"
