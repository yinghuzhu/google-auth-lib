"""
社交登录统一管理模块

支持多个社交登录提供者，可配置启用/禁用

用法示例：
    from google_auth.social_auth import SocialAuthManager, SocialLoginConfig

    # 配置启用的登录方式
    config = SocialLoginConfig(
        google={'enabled': True, 'client_id': '...'},
        facebook={'enabled': False},
        github={'enabled': True, 'client_id': '...'},
    )

    # 获取启用的提供者
    enabled = config.get_enabled_providers()
    # ['google', 'github']

    # 验证 token
    user_info = SocialAuthManager.verify('google', credential_token)
"""
import logging
import os
from abc import ABC, abstractmethod
from base64 import urlsafe_b64decode
from typing import Dict, List, Optional, Any
import json
import time

import requests

logger = logging.getLogger(__name__)


class SocialAuthProvider(ABC):
    """社交登录提供者基类"""

    PROVIDER_NAME: str = ""
    DISPLAY_NAME: str = ""
    ICON_URL: str = ""
    BUTTON_COLOR: str = ""

    @abstractmethod
    def verify_token(self, token: str, client_id: Optional[str] = None) -> Dict[str, Any]:
        """
        验证 token 并返回用户信息

        Args:
            token: OAuth token 或 JWT credential
            client_id: 可选的客户端 ID 用于验证

        Returns:
            包含用户信息的字典:
            {
                'provider_id': 'google|facebook|...',
                'provider_user_id': '唯一ID',
                'email': 'user@example.com',
                'name': 'User Name',
                'picture': 'https://...',
                'raw': {...}  # 原始响应
            }
        """
        pass

    def get_button_config(self) -> Dict[str, str]:
        """返回前端按钮配置"""
        return {
            'provider': self.PROVIDER_NAME,
            'display_name': self.DISPLAY_NAME,
            'icon_url': self.ICON_URL,
            'button_color': self.BUTTON_COLOR,
        }


class GoogleAuthProvider(SocialAuthProvider):
    """Google OAuth 提供者"""

    PROVIDER_NAME = "google"
    DISPLAY_NAME = "Google"
    ICON_URL = "https://www.google.com/favicon.ico"
    BUTTON_COLOR = "#4285f4"

    def verify_token(self, token: str, client_id: Optional[str] = None) -> Dict[str, Any]:
        """验证 Google JWT credential"""
        try:
            # 解码 JWT
            parts = token.split('.')
            if len(parts) != 3:
                raise ValueError("Invalid credential format")

            payload_b64 = parts[1] + '=' * (4 - len(parts[1]) % 4)
            payload = json.loads(urlsafe_b64decode(payload_b64))

            # 验证 issuer
            if payload.get('iss') not in ['https://accounts.google.com', 'accounts.google.com']:
                raise ValueError("Invalid issuer")

            # 验证 client_id（如果提供）
            if client_id and payload.get('aud') != client_id:
                raise ValueError(f"Invalid audience: expected {client_id}, got {payload.get('aud')}")

            # 验证过期时间
            exp = payload.get('exp')
            if exp and time.time() > exp:
                raise ValueError("Credential expired")

            if 'email' not in payload:
                raise ValueError("Missing email in credential")

            return {
                'provider_id': self.PROVIDER_NAME,
                'provider_user_id': payload['sub'],
                'email': payload['email'],
                'name': payload.get('name', ''),
                'given_name': payload.get('given_name', ''),
                'family_name': payload.get('family_name', ''),
                'picture': payload.get('picture', ''),
                'email_verified': payload.get('email_verified', False),
                'raw': payload
            }

        except Exception as e:
            logger.error(f"[GoogleAuthProvider] Verification failed: {e}")
            raise ValueError(f"Google token verification failed: {e}")


class FacebookAuthProvider(SocialAuthProvider):
    """Facebook OAuth 提供者"""

    PROVIDER_NAME = "facebook"
    DISPLAY_NAME = "Facebook"
    ICON_URL = "https://static.xx.fbcdn.net/rsrc.php/yD/r/d4ZBER0Lg-o.png"
    BUTTON_COLOR = "#1877f2"

    def verify_token(self, token: str, client_id: Optional[str] = None) -> Dict[str, Any]:
        """验证 Facebook access token"""
        try:
            # 调用 Facebook Graph API 验证 token
            response = requests.get(
                'https://graph.facebook.com/me',
                params={
                    'fields': 'id,email,name,first_name,last_name,picture',
                    'access_token': token
                },
                timeout=10
            )
            response.raise_for_status()
            data = response.json()

            if 'error' in data:
                raise ValueError(data['error'].get('message', 'Facebook API error'))

            # 获取大尺寸头像
            picture_url = data.get('picture', {}).get('data', {}).get('url', '')

            return {
                'provider_id': self.PROVIDER_NAME,
                'provider_user_id': data['id'],
                'email': data.get('email', ''),
                'name': data.get('name', ''),
                'given_name': data.get('first_name', ''),
                'family_name': data.get('last_name', ''),
                'picture': picture_url,
                'email_verified': True,  # Facebook 验证的邮箱
                'raw': data
            }

        except requests.RequestException as e:
            logger.error(f"[FacebookAuthProvider] API request failed: {e}")
            raise ValueError(f"Facebook token verification failed: {e}")


class GitHubAuthProvider(SocialAuthProvider):
    """GitHub OAuth 提供者"""

    PROVIDER_NAME = "github"
    DISPLAY_NAME = "GitHub"
    ICON_URL = "https://github.githubassets.com/favicons/favicon.svg"
    BUTTON_COLOR = "#333333"

    def verify_token(self, token: str, client_id: Optional[str] = None) -> Dict[str, Any]:
        """验证 GitHub access token"""
        try:
            # 调用 GitHub API 获取用户信息
            headers = {'Authorization': f'Bearer {token}'}
            response = requests.get(
                'https://api.github.com/user',
                headers=headers,
                timeout=10
            )
            response.raise_for_status()
            data = response.json()

            # 获取用户邮箱（可能是私密的）
            email = data.get('email')
            if not email:
                # 尝试获取公开邮箱
                email_response = requests.get(
                    'https://api.github.com/user/emails',
                    headers=headers,
                    timeout=10
                )
                if email_response.status_code == 200:
                    emails = email_response.json()
                    primary_email = next((e for e in emails if e.get('primary')), {})
                    email = primary_email.get('email', data.get('login') + '@users.noreply.github.com')

            return {
                'provider_id': self.PROVIDER_NAME,
                'provider_user_id': str(data['id']),
                'email': email or '',
                'name': data.get('name') or data.get('login', ''),
                'given_name': '',
                'family_name': '',
                'picture': data.get('avatar_url', ''),
                'email_verified': True,
                'raw': data
            }

        except requests.RequestException as e:
            logger.error(f"[GitHubAuthProvider] API request failed: {e}")
            raise ValueError(f"GitHub token verification failed: {e}")


class MicrosoftAuthProvider(SocialAuthProvider):
    """Microsoft Azure AD OAuth 提供者"""

    PROVIDER_NAME = "microsoft"
    DISPLAY_NAME = "Microsoft"
    ICON_URL = "https://login.microsoftonline.com/images/logo.svg"
    BUTTON_COLOR = "#00a4ef"

    def verify_token(self, token: str, client_id: Optional[str] = None) -> Dict[str, Any]:
        """验证 Microsoft access token"""
        try:
            # 调用 Microsoft Graph API
            response = requests.get(
                'https://graph.microsoft.com/v1.0/me',
                headers={
                    'Authorization': f'Bearer {token}',
                    'Content-Type': 'application/json'
                },
                timeout=10
            )

            if response.status_code == 401:
                raise ValueError("Invalid Microsoft token")

            response.raise_for_status()
            data = response.json()

            # 获取头像（需要额外请求）
            photo_url = ''
            try:
                photo_response = requests.get(
                    'https://graph.microsoft.com/v1.0/me/photo/$value',
                    headers={'Authorization': f'Bearer {token}'},
                    timeout=5
                )
                if photo_response.status_code == 200:
                    # Microsoft 返回图片二进制，需要处理
                    photo_url = f'data:image/jpeg;base64,{photo_response.content.hex()}'
            except:
                pass

            return {
                'provider_id': self.PROVIDER_NAME,
                'provider_user_id': data.get('id', ''),
                'email': data.get('mail') or data.get('userPrincipalName', ''),
                'name': data.get('displayName', ''),
                'given_name': data.get('givenName', ''),
                'family_name': data.get('surname', ''),
                'picture': photo_url,
                'email_verified': True,
                'raw': data
            }

        except requests.RequestException as e:
            logger.error(f"[MicrosoftAuthProvider] API request failed: {e}")
            raise ValueError(f"Microsoft token verification failed: {e}")


class LinkedInAuthProvider(SocialAuthProvider):
    """LinkedIn OAuth 提供者"""

    PROVIDER_NAME = "linkedin"
    DISPLAY_NAME = "LinkedIn"
    ICON_URL = "https://static.licdn.com/sc/h/8c6o6h3f8e3b8e8b4j8e8b8e"
    BUTTON_COLOR = "#0a66c2"

    def verify_token(self, token: str, client_id: Optional[str] = None) -> Dict[str, Any]:
        """验证 LinkedIn access token"""
        try:
            # 调用 LinkedIn API
            response = requests.get(
                'https://api.linkedin.com/v2/people/~:(id,firstName,lastName,emailAddress,profilePicture(displayImage~:playableStreams))',
                headers={
                    'Authorization': f'Bearer {token}',
                    'X-Restli-Protocol-Version': '2.0.0'
                },
                timeout=10
            )

            if response.status_code == 401:
                raise ValueError("Invalid LinkedIn token")

            response.raise_for_status()
            data = response.json()

            first_name = data.get('firstName', {}).get('localized', {}).get('zh_CN', '')
            last_name = data.get('lastName', {}).get('localized', {}).get('zh_CN', '')

            # 获取头像
            picture_url = ''
            picture_data = data.get('profilePicture', {}).get('displayImage~', {}).get('elements', [])
            if picture_data:
                picture_url = picture_data[0].get('identifiers', [{}])[0].get('identifier', '')

            return {
                'provider_id': self.PROVIDER_NAME,
                'provider_user_id': data.get('id', ''),
                'email': data.get('emailAddress', ''),
                'name': f"{first_name} {last_name}".strip(),
                'given_name': first_name,
                'family_name': last_name,
                'picture': picture_url,
                'email_verified': True,
                'raw': data
            }

        except requests.RequestException as e:
            logger.error(f"[LinkedInAuthProvider] API request failed: {e}")
            raise ValueError(f"LinkedIn token verification failed: {e}")


class TwitterAuthProvider(SocialAuthProvider):
    """Twitter/X OAuth 提供者"""

    PROVIDER_NAME = "twitter"
    DISPLAY_NAME = "Twitter"
    ICON_URL = "https://abs.twimg.com/favicons/twitter.ico"
    BUTTON_COLOR = "#000000"

    def verify_token(self, token: str, client_id: Optional[str] = None) -> Dict[str, Any]:
        """验证 Twitter access token (OAuth 2.0)"""
        try:
            # Twitter API v2 用户信息端点
            response = requests.get(
                'https://api.twitter.com/2/users/me',
                headers={
                    'Authorization': f'Bearer {token}',
                },
                timeout=10
            )

            if response.status_code == 401:
                raise ValueError("Invalid Twitter token")
            if response.status_code == 403:
                raise ValueError("Twitter API access forbidden - check app permissions")

            response.raise_for_status()
            data = response.json()

            user_data = data.get('data', {})
            username = user_data.get('username', '')
            name = user_data.get('name', '')

            # Twitter 不提供邮箱，需要特殊权限
            return {
                'provider_id': self.PROVIDER_NAME,
                'provider_user_id': user_data.get('id', ''),
                'email': f'{username}@twitter.com',  # Twitter 不提供邮箱
                'name': name,
                'given_name': '',
                'family_name': '',
                'picture': f'https://unavatar.io/twitter/{username}',
                'email_verified': False,
                'raw': data
            }

        except requests.RequestException as e:
            logger.error(f"[TwitterAuthProvider] API request failed: {e}")
            raise ValueError(f"Twitter token verification failed: {e}")


class AppleAuthProvider(SocialAuthProvider):
    """Apple Sign In 提供者"""

    PROVIDER_NAME = "apple"
    DISPLAY_NAME = "Apple"
    ICON_URL = "https://appleid.cdn-apple.com/appleauth/static/jsappleid/auth_btn.png"
    BUTTON_COLOR = "#000000"

    def verify_token(self, token: str, client_id: Optional[str] = None) -> Dict[str, Any]:
        """验证 Apple identity token (JWT)"""
        try:
            # Apple 的 token 是 JWT，需要解码验证
            parts = token.split('.')
            if len(parts) != 3:
                raise ValueError("Invalid Apple token format")

            # 解码 payload
            payload_b64 = parts[1] + '=' * (4 - len(parts[1]) % 4)
            payload = json.loads(urlsafe_b64decode(payload_b64))

            # 验证 issuer
            if payload.get('iss') != 'https://appleid.apple.com':
                raise ValueError("Invalid issuer for Apple token")

            # 验证 audience
            if client_id and payload.get('aud') != client_id:
                raise ValueError(f"Invalid audience: expected {client_id}, got {payload.get('aud')}")

            # 验证过期时间
            exp = payload.get('exp')
            if exp and time.time() > exp:
                raise ValueError("Apple token expired")

            # Apple 可能不返回邮箱（用户可选择隐藏）
            email = payload.get('email', '')
            if email and email.endswith('@privaterelay.appleid.com'):
                # 用户使用了隐私邮箱转发
                email_verified = True
            else:
                email_verified = payload.get('email_verified', 'false') == 'true'

            # 获取用户名（只在首次注册时提供）
            name_data = payload.get('name', {})
            first_name = name_data.get('firstName', '')
            last_name = name_data.get('lastName', '')

            return {
                'provider_id': self.PROVIDER_NAME,
                'provider_user_id': payload.get('sub', ''),
                'email': email,
                'name': f"{first_name} {last_name}".strip() or email.split('@')[0] if email else 'Apple User',
                'given_name': first_name,
                'family_name': last_name,
                'picture': '',  # Apple 不提供头像
                'email_verified': email_verified,
                'raw': payload
            }

        except Exception as e:
            logger.error(f"[AppleAuthProvider] Verification failed: {e}")
            raise ValueError(f"Apple token verification failed: {e}")


class SocialAuthManager:
    """社交登录管理器"""

    # 注册所有提供者
    _providers: Dict[str, SocialAuthProvider] = {
        'google': GoogleAuthProvider(),
        'facebook': FacebookAuthProvider(),
        'github': GitHubAuthProvider(),
        'twitter': TwitterAuthProvider(),
        'linkedin': LinkedInAuthProvider(),
        'microsoft': MicrosoftAuthProvider(),
        'apple': AppleAuthProvider(),
    }

    @classmethod
    def register_provider(cls, name: str, provider: SocialAuthProvider):
        """注册自定义提供者"""
        cls._providers[name] = provider
        logger.info(f"[SocialAuthManager] Registered provider: {name}")

    @classmethod
    def verify(cls, provider: str, token: str, client_id: Optional[str] = None) -> Dict[str, Any]:
        """
        验证社交登录 token

        Args:
            provider: 提供者名称 (google, facebook, github, etc.)
            token: OAuth token 或 JWT credential
            client_id: 可选的客户端 ID 用于验证

        Returns:
            用户信息字典

        Raises:
            ValueError: 提供者不支持或验证失败
        """
        provider_obj = cls._providers.get(provider)
        if not provider_obj:
            raise ValueError(f"Unsupported provider: {provider}")

        logger.info(f"[SocialAuthManager] Verifying {provider} token")
        return provider_obj.verify_token(token, client_id)

    @classmethod
    def get_provider(cls, provider: str) -> Optional[SocialAuthProvider]:
        """获取提供者实例"""
        return cls._providers.get(provider)

    @classmethod
    def get_all_providers(cls) -> Dict[str, SocialAuthProvider]:
        """获取所有已注册的提供者"""
        return cls._providers.copy()

    @classmethod
    def get_provider_config(cls, provider: str) -> Optional[Dict[str, str]]:
        """获取提供者的前端按钮配置"""
        provider_obj = cls._providers.get(provider)
        if provider_obj:
            return provider_obj.get_button_config()
        return None


class SocialLoginConfig:
    """社交登录配置类"""

    # 默认配置
    DEFAULT_CONFIG = {
        'google': {
            'enabled': True,
            'client_id': os.environ.get('GOOGLE_CLIENT_ID', ''),
            'order': 1
        },
        'facebook': {
            'enabled': False,
            'app_id': os.environ.get('FACEBOOK_APP_ID', ''),
            'order': 2
        },
        'github': {
            'enabled': False,
            'client_id': os.environ.get('GITHUB_CLIENT_ID', ''),
            'order': 3
        },
        'twitter': {
            'enabled': False,
            'client_id': os.environ.get('TWITTER_CLIENT_ID', ''),
            'order': 4
        },
        'linkedin': {
            'enabled': False,
            'client_id': os.environ.get('LINKEDIN_CLIENT_ID', ''),
            'order': 5
        },
        'microsoft': {
            'enabled': False,
            'client_id': os.environ.get('MICROSOFT_CLIENT_ID', ''),
            'order': 6
        },
        'apple': {
            'enabled': False,
            'client_id': os.environ.get('APPLE_CLIENT_ID', ''),
            'order': 7
        },
    }

    def __init__(self, config: Optional[Dict] = None):
        """
        初始化配置

        Args:
            config: 自定义配置，如果为 None 则使用默认配置
        """
        self.config = config or self.DEFAULT_CONFIG.copy()

    def is_enabled(self, provider: str) -> bool:
        """检查提供者是否启用"""
        return self.config.get(provider, {}).get('enabled', False)

    def get_enabled_providers(self) -> List[str]:
        """获取所有启用的提供者名称（按 order 排序）"""
        enabled = [
            (p, self.config[p].get('order', 999))
            for p in self.config
            if self.config[p].get('enabled', False)
        ]
        enabled.sort(key=lambda x: x[1])
        return [p[0] for p in enabled]

    def get_provider_config(self, provider: str) -> Dict:
        """获取指定提供者的配置"""
        return self.config.get(provider, {})

    def get_all_button_configs(self) -> List[Dict]:
        """获取所有启用提供者的按钮配置"""
        result = []
        for provider in self.get_enabled_providers():
            config = SocialAuthManager.get_provider_config(provider)
            if config:
                custom_config = self.get_provider_config(provider)
                config['client_id'] = custom_config.get('client_id') or custom_config.get('app_id', '')
                result.append(config)
        return result

    @classmethod
    def from_env(cls) -> 'SocialLoginConfig':
        """从环境变量加载配置"""
        return cls()


# 便捷函数
def verify_social_token(provider: str, token: str, client_id: Optional[str] = None) -> Dict[str, Any]:
    """验证社交登录 token（便捷函数）"""
    return SocialAuthManager.verify(provider, token, client_id)
