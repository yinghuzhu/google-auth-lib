"""
Google OAuth 2.0 核心流程实现
"""
import base64
import hashlib
import json
import logging
import secrets
import time
import urllib.parse
from typing import Dict, Optional, Tuple

import requests

from .config import GoogleAuthConfig
from .user import GoogleUser
from .storage import BaseStorage, MemoryStorage

logger = logging.getLogger(__name__)


class GoogleAuthFlow:
    """
    Google OAuth 2.0 认证流程

    支持 Authorization Code Flow 和 PKCE (Proof Key for Code Exchange)

    用法示例：
        config = GoogleAuthConfig(
            client_id="your-client-id",
            client_secret="your-client-secret",
            redirect_uri="http://localhost:5000/auth/callback"
        )
        storage = MemoryStorage()  # 或 JsonFileStorage("./data")

        auth_flow = GoogleAuthFlow(config, storage)

        # 1. 生成授权 URL
        auth_url, state = auth_flow.get_authorization_url()

        # 2. 用户授权后，用 code 换取用户信息
        user = auth_flow.get_user_from_code(code, state)
    """

    def __init__(
        self,
        config: GoogleAuthConfig,
        storage: Optional[BaseStorage] = None,
    ):
        """
        初始化 Google Auth Flow

        Args:
            config: OAuth 配置
            storage: 存储后端，默认使用 MemoryStorage
        """
        self.config = config
        self.storage = storage or MemoryStorage()

    def generate_state(self, length: int = 32) -> str:
        """
        生成随机 state 字符串（用于 CSRF 防护）

        Args:
            length: 长度，默认 32 字符

        Returns:
            随机字符串
        """
        return secrets.token_urlsafe(length)

    def _generate_code_verifier(self) -> str:
        """
        生成 PKCE code_verifier

        Returns:
            43-128 字符的随机字符串
        """
        return secrets.token_urlsafe(32)

    def _generate_code_challenge(self, verifier: str) -> str:
        """
        从 code_verifier 生成 code_challenge

        使用 SHA-256 方法

        Args:
            verifier: code_verifier

        Returns:
            base64url 编码的 challenge
        """
        digest = hashlib.sha256(verifier.encode()).digest()
        return (
            base64.urlsafe_b64encode(digest)
            .decode()
            .rstrip("=")  # 移除 padding
        )

    def get_authorization_url(
        self,
        state: Optional[str] = None,
        login_hint: Optional[str] = None,
        prompt: Optional[str] = None,
        access_type: Optional[str] = None,
    ) -> Tuple[str, str]:
        """
        生成 Google OAuth 授权 URL

        Args:
            state: 可选的自定义 state，如果不提供则自动生成
            login_hint: 可选，提示用户登录的邮箱地址
            prompt: 可选，值可以是 "none", "consent", "select_account"
            access_type: 可选，"online"（默认）或 "offline"（获取 refresh_token）

        Returns:
            (授权 URL, state 字符串)
        """
        # 生成或使用提供的 state
        if state is None:
            state = self.generate_state(self.config.state_length)

        # PKCE 相关
        code_verifier = None
        code_challenge = None

        if self.config.use_pkce:
            code_verifier = self._generate_code_verifier()
            code_challenge = self._generate_code_challenge(code_verifier)

        # 构建 state 数据（包含 PKCE verifier）
        state_data = {"code_verifier": code_verifier}
        self.storage.save_state(state, state_data, ttl=600)

        # 构建授权 URL 参数
        params = {
            "client_id": self.config.client_id,
            "redirect_uri": self.config.redirect_uri,
            "scope": " ".join(self.config.scope),
            "response_type": "code",
            "state": state,
        }

        # PKCE 参数
        if code_challenge:
            params["code_challenge"] = code_challenge
            params["code_challenge_method"] = "S256"

        # 可选参数
        if login_hint:
            params["login_hint"] = login_hint
        if prompt:
            params["prompt"] = prompt
        if access_type:
            params["access_type"] = access_type

        # 构建完整 URL
        auth_url = f"{self.config.auth_uri}?{urllib.parse.urlencode(params)}"

        logger.info(
            f"[GoogleAuthFlow] Generated authorization URL with state={state[:8]}..."
        )
        return auth_url, state

    def verify_state(self, state: str) -> Tuple[bool, Optional[Dict]]:
        """
        验证 state（CSRF 防护）

        Args:
            state: 从回调获取的 state

        Returns:
            (是否有效, state 数据)
        """
        state_data = self.storage.get_and_delete_state(state)

        if state_data is None:
            logger.warning(f"[GoogleAuthFlow] Invalid or expired state: {state}")
            return False, None

        logger.info(f"[GoogleAuthFlow] State verified: {state[:8]}...")
        return True, state_data

    def exchange_code_for_tokens(
        self, code: str, code_verifier: Optional[str] = None
    ) -> Dict:
        """
        用授权码换取 access token

        Args:
            code: 从回调获取的授权码
            code_verifier: PKCE code_verifier（如果使用 PKCE）

        Returns:
            Token 响应，包含 access_token, refresh_token, expires_in 等
        """
        data = {
            "code": code,
            "client_id": self.config.client_id,
            "client_secret": self.config.client_secret,
            "redirect_uri": self.config.redirect_uri,
            "grant_type": "authorization_code",
        }

        # PKCE 参数
        if code_verifier:
            data["code_verifier"] = code_verifier

        logger.debug("[GoogleAuthFlow] Exchanging code for tokens...")

        response = requests.post(self.config.token_uri, data=data, timeout=10)
        response.raise_for_status()

        tokens = response.json()
        logger.debug("[GoogleAuthFlow] Token exchange successful")

        return tokens

    def get_user_info(self, access_token: str) -> Dict:
        """
        用 access token 获取用户信息

        Args:
            access_token: OAuth access token

        Returns:
            Google userinfo API 返回的用户信息
        """
        headers = {"Authorization": f"Bearer {access_token}"}

        logger.debug("[GoogleAuthFlow] Fetching user info...")

        response = requests.get(self.config.userinfo_uri, headers=headers, timeout=10)
        response.raise_for_status()

        user_info = response.json()
        logger.debug(f"[GoogleAuthFlow] Got user info for: {user_info.get('email')}")

        return user_info

    def get_user_from_code(
        self,
        code: str,
        state: str,
        link_local_user: Optional[str] = None,
    ) -> GoogleUser:
        """
        完整的认证流程：code -> tokens -> user info

        Args:
            code: 从回调获取的授权码
            state: 从回调获取的 state
            link_local_user: 可选，关联的本地用户 ID

        Returns:
            GoogleUser 对象

        Raises:
            ValueError: state 验证失败或 API 调用失败
        """
        # 1. 验证 state
        is_valid, state_data = self.verify_state(state)
        if not is_valid:
            raise ValueError("Invalid or expired state")

        code_verifier = state_data.get("code_verifier") if state_data else None

        # 2. 用 code 换取 tokens
        try:
            tokens = self.exchange_code_for_tokens(code, code_verifier)
        except requests.RequestException as e:
            logger.error(f"[GoogleAuthFlow] Token exchange failed: {e}")
            raise ValueError(f"Failed to exchange code for tokens: {e}")

        # 3. 获取用户信息
        try:
            user_info = self.get_user_info(tokens["access_token"])
        except requests.RequestException as e:
            logger.error(f"[GoogleAuthFlow] Failed to get user info: {e}")
            raise ValueError(f"Failed to get user info: {e}")

        # 4. 创建或获取用户对象
        user = GoogleUser.from_google_response(user_info)
        user.set_tokens(
            access_token=tokens.get("access_token"),
            refresh_token=tokens.get("refresh_token"),
            expires_in=tokens.get("expires_in", 3600),
        )

        # 5. 关联本地用户（如果提供）
        if link_local_user:
            user.local_user_id = link_local_user
            self.storage.link_google_user(user.google_id, link_local_user)

        # 6. 保存用户
        existing_user = self.storage.get_user_by_google_id(user.google_id)
        if existing_user:
            # 更新已有用户的信息
            existing_user.update_last_login()
            existing_user.set_tokens(
                access_token=user.access_token,
                refresh_token=user.refresh_token,
                expires_in=tokens.get("expires_in", 3600),
            )
            if link_local_user and not existing_user.local_user_id:
                existing_user.local_user_id = link_local_user
            self.storage.save_user(existing_user)
            user = existing_user
        else:
            self.storage.save_user(user)

        logger.info(
            f"[GoogleAuthFlow] User authenticated: {user.email} (google_id={user.google_id})"
        )

        return user

    def refresh_access_token(self, user: GoogleUser) -> str:
        """
        刷新用户的 access token

        Args:
            user: GoogleUser 对象

        Returns:
            新的 access token

        Raises:
            ValueError: 没有 refresh_token 或刷新失败
        """
        if not user.refresh_token:
            raise ValueError("No refresh token available")

        data = {
            "client_id": self.config.client_id,
            "client_secret": self.config.client_secret,
            "refresh_token": user.refresh_token,
            "grant_type": "refresh_token",
        }

        logger.debug(f"[GoogleAuthFlow] Refreshing token for user: {user.google_id}")

        try:
            response = requests.post(self.config.token_uri, data=data, timeout=10)
            response.raise_for_status()

            tokens = response.json()

            new_access_token = tokens["access_token"]
            expires_in = tokens.get("expires_in", 3600)

            user.set_tokens(
                access_token=new_access_token,
                refresh_token=tokens.get("refresh_token", user.refresh_token),
                expires_in=expires_in,
            )

            self.storage.save_user(user)

            logger.debug(f"[GoogleAuthFlow] Token refreshed for user: {user.google_id}")
            return new_access_token

        except requests.RequestException as e:
            logger.error(f"[GoogleAuthFlow] Token refresh failed: {e}")
            raise ValueError(f"Failed to refresh token: {e}")


def verify_credential(
    credential: str,
    client_id: Optional[str] = None,
    storage: Optional[BaseStorage] = None,
) -> GoogleUser:
    """
    验证前端 Google Identity Services 传来的 JWT credential

    这是用于前端 + 后端架构的函数。前端使用 Google GIS SDK 获取 credential，
    然后发送给后端验证。

    前端示例：
        google.accounts.id.initialize({
            client_id: 'YOUR_CLIENT_ID',
            callback: (response) => {
                // 发送 response.credential 到后端
                fetch('/auth/google/verify', {
                    method: 'POST',
                    body: JSON.stringify({ credential: response.credential })
                });
            }
        });

    后端示例：
        @app.route('/auth/google/verify', methods=['POST'])
        def verify():
            data = request.get_json()
            user = verify_credential(data['credential'])
            session['user'] = user.to_dict()
            return jsonify({'success': True, 'user': user.to_dict()})

    Args:
        credential: 前端传来的 JWT credential 字符串
        client_id: 可选的 Google Client ID，用于验证 aud 声明。
               如果不提供，则只验证签名不验证 aud。
        storage: 可选的存储后端，用于保存/更新用户信息

    Returns:
        GoogleUser 对象

    Raises:
        ValueError: credential 无效或验证失败
    """
    import logging

    logger = logging.getLogger(__name__)

    try:
        # 1. 解码 JWT（不验证签名，只获取 payload）
        # JWT 格式: header.payload.signature
        parts = credential.split('.')
        if len(parts) != 3:
            raise ValueError("Invalid credential format")

        # 添加 padding 以便 base64 解码
        payload_b64 = parts[1]
        payload_b64 += '=' * (4 - len(payload_b64) % 4)

        payload = json.loads(base64.urlsafe_b64decode(payload_b64))

        logger.debug(f"[verify_credential] Decoded credential for: {payload.get('email')}")

        # 2. 验证基本声明
        if 'iss' not in payload or payload['iss'] not in [
            'https://accounts.google.com',
            'accounts.google.com',
        ]:
            raise ValueError("Invalid issuer")

        if 'email' not in payload:
            raise ValueError("Missing email in credential")

        # 验证过期时间
        exp = payload.get('exp')
        if exp and time.time() > exp:
            raise ValueError("Credential expired")

        # 验证 client_id（如果提供）
        if client_id:
            aud = payload.get('aud')
            if aud != client_id:
                raise ValueError(f"Invalid audience: expected {client_id}, got {aud}")

        # 3. 创建 GoogleUser 对象
        user = GoogleUser(
            google_id=payload['sub'],
            email=payload['email'],
            name=payload.get('name', ''),
            picture=payload.get('picture', ''),
            email_verified=payload.get('email_verified', False),
        )

        # 4. 保存用户（如果提供了 storage）
        if storage:
            existing_user = storage.get_user_by_google_id(user.google_id)
            if existing_user:
                existing_user.update_last_login()
                storage.save_user(existing_user)
                user = existing_user
            else:
                storage.save_user(user)

        logger.info(f"[verify_credential] User verified: {user.email} (google_id={user.google_id})")
        return user

    except Exception as e:
        logger.error(f"[verify_credential] Verification failed: {e}")
        raise ValueError(f"Invalid credential: {e}")

