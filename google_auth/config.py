"""
Google OAuth 配置模块
"""
import os
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class GoogleAuthConfig:
    """Google OAuth 配置类"""

    # Google OAuth 必需配置
    client_id: str
    client_secret: str
    redirect_uri: str

    # Google OAuth 端点（通常不需要修改）
    auth_uri: str = "https://accounts.google.com/o/oauth2/v2/auth"
    token_uri: str = "https://oauth2.googleapis.com/token"
    userinfo_uri: str = "https://www.googleapis.com/oauth2/v2/userinfo"

    # OAuth 参数
    scope: List[str] = field(default_factory=lambda: [
        "openid",
        "https://www.googleapis.com/auth/userinfo.email",
        "https://www.googleapis.com/auth/userinfo.profile",
    ])

    # PKCE 支持（推荐启用，更安全）
    use_pkce: bool = True

    # 状态验证（防止 CSRF）
    state_length: int = 32

    # Token 有效期相关
    access_token_expire_minutes: int = 60

    # 可选：应用名称
    app_name: str = "Google Auth App"

    @classmethod
    def from_env(cls, redirect_uri: Optional[str] = None) -> "GoogleAuthConfig":
        """
        从环境变量加载配置

        需要设置的环境变量：
            GOOGLE_CLIENT_ID: Google OAuth 客户端 ID
            GOOGLE_CLIENT_SECRET: Google OAuth 客户端密钥
            GOOGLE_REDIRECT_URI: OAuth 回调地址（可选，默认 http://localhost:5000/auth/callback）
        """
        client_id = os.environ.get("GOOGLE_CLIENT_ID")
        client_secret = os.environ.get("GOOGLE_CLIENT_SECRET")

        if not client_id or not client_secret:
            raise ValueError(
                "Missing required environment variables: "
                "GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET must be set"
            )

        if redirect_uri is None:
            redirect_uri = os.environ.get(
                "GOOGLE_REDIRECT_URI", "http://localhost:5000/auth/callback"
            )

        return cls(
            client_id=client_id,
            client_secret=client_secret,
            redirect_uri=redirect_uri,
        )

    def __post_init__(self):
        """配置验证"""
        if not self.client_id:
            raise ValueError("client_id is required")
        if not self.client_secret:
            raise ValueError("client_secret is required")
        if not self.redirect_uri:
            raise ValueError("redirect_uri is required")
