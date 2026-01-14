"""
Google Auth Lib - 独立可复用的 Google OAuth 认证库

用法示例（后端 OAuth 流程）：
    from google_auth import GoogleAuthConfig, GoogleAuthFlow

    config = GoogleAuthConfig(
        client_id="your-client-id",
        client_secret="your-client-secret",
        redirect_uri="http://localhost:5000/auth/callback"
    )

    auth_flow = GoogleAuthFlow(config)

    # 生成授权 URL
    auth_url, state = auth_flow.get_authorization_url()

    # 用授权码换取用户信息
    user = auth_flow.get_user_from_code(code, state)

用法示例（前端 + 后端，验证 JWT credential）：
    from google_auth import verify_credential, JsonFileStorage

    # 前端使用 Google GIS SDK 获取 credential 后发送到后端
    @app.route('/auth/google/verify', methods=['POST'])
    def verify():
        data = request.get_json()
        storage = JsonFileStorage('./data')
        user = verify_credential(
            credential=data['credential'],
            client_id=os.getenv('GOOGLE_CLIENT_ID'),
            storage=storage
        )
        return jsonify({'success': True, 'user': user.to_dict()})

用法示例（多平台社交登录）：
    from google_auth.social_auth import SocialAuthManager, SocialLoginConfig
    from google_auth.flask_social import SocialAuthFlask

    config = SocialLoginConfig.from_env()
    social_auth = SocialAuthFlask(app, config=config)

    # 验证 token
    user_info = SocialAuthManager.verify('google', token)
    user_info = SocialAuthManager.verify('facebook', token)
    user_info = SocialAuthManager.verify('github', token)
"""

__version__ = "0.2.0"
__author__ = "yhzhu"

from .config import GoogleAuthConfig
from .core import GoogleAuthFlow, verify_credential
from .storage import BaseStorage, JsonFileStorage, MemoryStorage
from .user import GoogleUser

# 社交登录模块
from .social_auth import (
    SocialAuthProvider,
    SocialAuthManager,
    SocialLoginConfig,
    verify_social_token,
)

__all__ = [
    # Google OAuth
    "GoogleAuthFlow",
    "GoogleAuthConfig",
    "GoogleUser",
    "verify_credential",
    "BaseStorage",
    "JsonFileStorage",
    "MemoryStorage",
    # 社交登录
    "SocialAuthProvider",
    "SocialAuthManager",
    "SocialLoginConfig",
    "verify_social_token",
]
