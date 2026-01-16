"""
Flask 社交登录集成模块

支持多个社交登录提供者，可配置启用/禁用

用法示例：
    from flask import Flask
    from google_auth.flask_social import SocialAuthFlask

    app = Flask(__name__)
    app.secret_key = "your-secret-key"

    social_auth = SocialAuthFlask(app)

    # 启用 Google 和 GitHub
    social_auth.enable_provider('google', client_id='...')
    social_auth.enable_provider('github', client_id='...')
"""
import json
import logging
from typing import Optional, List, Dict, Any

from flask import Flask, request, session, jsonify, redirect, url_for, g, render_template_string

from .social_auth import (
    SocialAuthManager,
    SocialLoginConfig,
    verify_social_token,
)

logger = logging.getLogger(__name__)


# 默认的 HTML 模板
DEFAULT_SOCIAL_LOGIN_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>Social Login</title>
    <style>
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            display: flex;
            align-items: center;
            justify-content: center;
            margin: 0;
        }
        .login-container {
            background: white;
            padding: 40px;
            border-radius: 12px;
            box-shadow: 0 10px 40px rgba(0,0,0,0.2);
            width: 100%;
            max-width: 400px;
            text-align: center;
        }
        .login-container h2 {
            margin-top: 0;
            color: #333;
            margin-bottom: 30px;
        }
        .social-buttons {
            display: flex;
            flex-direction: column;
            gap: 12px;
        }
        .social-btn {
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 12px 20px;
            border: none;
            border-radius: 6px;
            font-size: 14px;
            font-weight: 500;
            cursor: pointer;
            transition: all 0.2s;
            color: white;
            text-decoration: none;
        }
        .social-btn:hover {
            transform: translateY(-2px);
            box-shadow: 0 4px 12px rgba(0,0,0,0.15);
        }
        .social-btn:active {
            transform: translateY(0);
        }
        .social-btn img {
            width: 18px;
            height: 18px;
            margin-right: 10px;
        }
        .divider {
            margin: 25px 0;
            color: #666;
            font-size: 14px;
        }
        .user-card {
            background: #f5f5f5;
            padding: 20px;
            border-radius: 8px;
            margin: 20px 0;
        }
        .avatar {
            width: 80px;
            height: 80px;
            border-radius: 50%;
            margin-bottom: 15px;
        }
        .logout-btn {
            display: inline-block;
            padding: 10px 24px;
            background: #6c757d;
            color: white;
            text-decoration: none;
            border-radius: 4px;
        }
        .logout-btn:hover {
            background: #5a6268;
        }
    </style>
</head>
<body>
    <div class="login-container">
        {% if user %}
        <div class="user-card">
            {% if user.picture %}
            <img src="{{ user.picture }}" class="avatar" alt="Avatar">
            {% endif %}
            <h3>{{ user.name }}</h3>
            <p>{{ user.email }}</p>
            <p style="color: #666; font-size: 12px;">
                登录方式: {{ user.provider|title }}
            </p>
        </div>
        <a href="{{ logout_url }}" class="logout-btn">退出登录</a>
        {% else %}
        <h2>登录</h2>
        <div class="social-buttons">
            {% for provider in providers %}
            {% if provider.provider == 'google' %}
            <!-- Google Sign-In -->
            <div id="google-button"></div>
            {% else %}
            <button class="social-btn"
                    style="background: {{ provider.button_color }};"
                    onclick="loginWith('{{ provider.provider }}')">
                <img src="{{ provider.icon_url }}" alt="{{ provider.display_name }}">
                Sign in with {{ provider.display_name }}
            </button>
            {% endif %}
            {% endfor %}
        </div>
        {% endif %}

        {% if enabled_providers %}
        <script>
            const enabledProviders = {{ enabled_providers|tojson }};
            const loginUrlTemplate = '{{ login_url_template }}';

            // 生成登录 URL
            function getLoginUrl(provider) {
                return loginUrlTemplate.replace('{provider}', provider);
            }

            // 非Google 登录（使用 OAuth 重定向流程）
            function loginWith(provider) {
                const authUrl = getLoginUrl(provider);
                window.location.href = authUrl;
            }

            // Google Sign-In
            {% if 'google' in enabled_providers %}
            (function() {
                const googleClientId = '{{ google_client_id }}';
                const oneTapEnabled = {{ 'true' if google_one_tap_enabled else 'false' }};
                const oneTapAutoSelect = {{ 'true' if google_one_tap_auto_select else 'false' }};
                const oneTapCancelOnTapOutside = {{ 'true' if google_one_tap_cancel_on_tap_outside else 'false' }};

                function handleCredentialResponse(response) {
                    fetch('{{ verify_url }}', {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify({
                            provider: 'google',
                            token: response.credential
                        })
                    })
                    .then(res => res.json())
                    .then(data => {
                        if (data.success) {
                            window.location.reload();
                        } else {
                            alert('登录失败: ' + (data.error || '未知错误'));
                        }
                    })
                    .catch(e => {
                        console.error('Login error:', e);
                        alert('登录失败，请重试');
                    });
                }

                // One Tap 状态通知回调
                function handleOneTapNotification(notification) {
                    console.log('One Tap notification:', notification);
                    if (notification.isNotDisplayed()) {
                        console.log('One Tap not displayed');
                    } else if (notification.isSkippedMoment()) {
                        console.log('One Tap skipped');
                    } else if (notification.isDismissedMoment()) {
                        console.log('One Tap dismissed');
                    }
                }

                // 加载 Google GIS SDK
                const script = document.createElement('script');
                script.src = 'https://accounts.google.com/gsi/client';
                script.async = true;
                script.defer = true;
                script.onload = function() {
                    // 初始化 Google Identity Services
                    google.accounts.id.initialize({
                        client_id: googleClientId,
                        callback: handleCredentialResponse,
                        auto_select: oneTapAutoSelect,
                        cancel_on_tap_outside: oneTapCancelOnTapOutside
                    });

                    // 渲染 Google 登录按钮
                    google.accounts.id.renderButton(
                        document.getElementById('google-button'),
                        { theme: 'outline', size: 'large', width: 300 }
                    );

                    // 显示 Google One Tap 提示（如果启用）
                    if (oneTapEnabled) {
                        google.accounts.id.prompt(handleOneTapNotification);
                        console.log('[Google One Tap] Prompt initialized');
                    }
                };
                document.head.appendChild(script);
            })();
            {% endif %}
        </script>
        {% endif %}
    </div>
</body>
</html>
"""


class SocialAuthFlask:
    """
    Flask 社交登录集成类

    支持多个社交登录提供者，可配置启用/禁用
    """

    def __init__(
        self,
        app: Optional[Flask] = None,
        config: Optional[SocialLoginConfig] = None,
        session_key: str = "social_auth_user",
        google_one_tap_enabled: bool = True,
        google_one_tap_auto_select: bool = False,
        google_one_tap_cancel_on_tap_outside: bool = True,
    ):
        """
        初始化社交登录

        Args:
            app: Flask 应用实例
            config: 社交登录配置
            session_key: Session 键名
            google_one_tap_enabled: 是否启用 Google One Tap 自动弹出
            google_one_tap_auto_select: 是否自动选择已登录账号
            google_one_tap_cancel_on_tap_outside: 点击外部是否关闭提示
        """
        self.config = config or SocialLoginConfig.from_env()
        self.session_key = session_key
        self.app = None
        self.google_one_tap_enabled = google_one_tap_enabled
        self.google_one_tap_auto_select = google_one_tap_auto_select
        self.google_one_tap_cancel_on_tap_outside = google_one_tap_cancel_on_tap_outside

        if app is not None:
            self.init_app(app)

    def init_app(self, app: Flask, config: Optional[SocialLoginConfig] = None):
        """
        延迟初始化

        Args:
            app: Flask 应用
            config: 社交登录配置
        """
        self.app = app
        if config:
            self.config = config

        # 注册路由
        self._register_routes()

        # 注册 before_request 代理
        app.before_request(self._load_user)

        logger.info(f"[SocialAuthFlask] Initialized with providers: {self.config.get_enabled_providers()}")

    def _register_routes(self):
        """注册默认路由"""

        @self.app.route("/social/login")
        def social_login_page():
            """社交登录页面"""
            from flask import url_for

            providers = self.config.get_all_button_configs()
            enabled_providers = self.config.get_enabled_providers()

            return render_template_string(
                DEFAULT_SOCIAL_LOGIN_TEMPLATE,
                providers=providers,
                enabled_providers=enabled_providers,
                google_client_id=self.config.get_provider_config('google').get('client_id', ''),
                login_url_template=url_for('social_auth_redirect', provider='_{provider}').replace('_.', ''),
                verify_url=url_for('social_auth_verify'),
                logout_url=url_for('social_logout'),
                user=self.get_current_user(),
                # Google One Tap 配置
                google_one_tap_enabled=self.google_one_tap_enabled and 'google' in enabled_providers,
                google_one_tap_auto_select=self.google_one_tap_auto_select,
                google_one_tap_cancel_on_tap_outside=self.google_one_tap_cancel_on_tap_outside,
            )

        @self.app.route("/social/auth/<provider>")
        def social_auth_redirect(provider: str):
            """
            重定向到社交登录页面

            用于使用 OAuth 重定向流程的提供者（如 GitHub, Facebook 等）
            """
            if not self.config.is_enabled(provider):
                return f"Provider {provider} is not enabled", 400

            # 这里应该生成授权 URL 并重定向
            # 由于每个提供者的 OAuth 流程不同，建议使用专门的库
            # 例如: authlib, requests-oauthlib

            return f"OAuth redirect for {provider} - implementation needed", 501

        @self.app.route("/social/verify", methods=["POST"])
        def social_auth_verify():
            """
            统一的验证端点

            接收格式:
            {
                "provider": "google|facebook|github|...",
                "token": "credential_or_access_token"
            }
            """
            try:
                data = request.get_json()
                if not data:
                    return jsonify({"success": False, "error": "Invalid request"}), 400

                provider = data.get("provider")
                token = data.get("token")

                if not provider or not token:
                    return jsonify({"success": False, "error": "Missing provider or token"}), 400

                if not self.config.is_enabled(provider):
                    return jsonify({"success": False, "error": f"Provider {provider} is not enabled"}), 400

                # 获取 client_id（如果需要）
                provider_config = self.config.get_provider_config(provider)
                client_id = provider_config.get('client_id') or provider_config.get('app_id')

                # 验证 token
                user_info = SocialAuthManager.verify(provider, token, client_id)

                # 添加 provider 信息
                user_info['provider'] = provider

                # 保存到 session
                session[self.session_key] = user_info
                session.permanent = True

                logger.info(f"[SocialAuthFlask] User logged in via {provider}: {user_info.get('email')}")

                return jsonify({"success": True, "user": user_info})

            except ValueError as e:
                logger.error(f"[SocialAuthFlask] Verification failed: {e}")
                return jsonify({"success": False, "error": str(e)}), 400
            except Exception as e:
                logger.error(f"[SocialAuthFlask] Unexpected error: {e}")
                return jsonify({"success": False, "error": "Authentication failed"}), 500

        @self.app.route("/social/logout")
        def social_logout():
            """退出登录"""
            user = self.get_current_user()
            if user:
                logger.info(f"[SocialAuthFlask] User logged out: {user.get('email')}")

            session.pop(self.session_key, None)
            return redirect(request.referrer or '/')

    def _load_user(self):
        """从 session 加载当前用户到 g"""
        user_data = session.get(self.session_key)
        if user_data:
            g.social_user = user_data
        else:
            g.social_user = None

    def get_current_user(self) -> Optional[Dict[str, Any]]:
        """
        获取当前登录的用户

        Returns:
            用户信息字典或 None
        """
        return getattr(g, "social_user", None)

    @property
    def is_authenticated(self) -> bool:
        """检查当前是否已登录"""
        return self.get_current_user() is not None

    def login_required(self, f):
        """
        登录装饰器

        用法：
            @app.route('/protected')
            @social_auth.login_required
            def protected():
                return 'Secret content!'
        """
        from functools import wraps

        @wraps(f)
        def wrapper(*args, **kwargs):
            if not self.is_authenticated:
                return redirect(f"/social/login?next={request.path}")
            return f(*args, **kwargs)

        return wrapper

    def enable_provider(self, provider: str, **config):
        """
        启用社交登录提供者

        Args:
            provider: 提供者名称 (google, facebook, github, etc.)
            **config: 提供者配置 (client_id, app_id, etc.)
        """
        if provider not in self.config.config:
            logger.warning(f"[SocialAuthFlask] Unknown provider: {provider}")
            return

        self.config.config[provider]['enabled'] = True
        self.config.config[provider].update(config)
        logger.info(f"[SocialAuthFlask] Enabled provider: {provider}")

    def disable_provider(self, provider: str):
        """禁用社交登录提供者"""
        if provider in self.config.config:
            self.config.config[provider]['enabled'] = False
            logger.info(f"[SocialAuthFlask] Disabled provider: {provider}")

    def get_enabled_providers(self) -> List[str]:
        """获取所有启用的提供者"""
        return self.config.get_enabled_providers()

    def get_button_configs(self) -> List[Dict[str, str]]:
        """获取所有启用提供者的按钮配置（用于前端渲染）"""
        return self.config.get_all_button_configs()

    def enable_google_one_tap(
        self,
        auto_select: bool = False,
        cancel_on_tap_outside: bool = True
    ):
        """
        启用 Google One Tap 自动登录提示

        Args:
            auto_select: 是否自动选择已登录账号（无需用户点击）
            cancel_on_tap_outside: 点击外部是否关闭提示
        """
        self.google_one_tap_enabled = True
        self.google_one_tap_auto_select = auto_select
        self.google_one_tap_cancel_on_tap_outside = cancel_on_tap_outside
        logger.info(f"[SocialAuthFlask] Google One Tap enabled (auto_select={auto_select})")

    def disable_google_one_tap(self):
        """禁用 Google One Tap 自动登录提示"""
        self.google_one_tap_enabled = False
        logger.info("[SocialAuthFlask] Google One Tap disabled")


# 便捷函数
def get_current_social_user() -> Optional[Dict[str, Any]]:
    """获取当前登录的社交用户（便捷函数）"""
    return getattr(g, "social_user", None)


def is_social_authenticated() -> bool:
    """检查当前是否已登录（便捷函数）"""
    return get_current_social_user() is not None
