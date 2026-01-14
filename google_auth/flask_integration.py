"""
Flask 集成模块 - 快速集成 Google OAuth 到 Flask 应用

用法示例：
    from flask import Flask
    from google_auth.flask_integration import GoogleAuthFlask

    app = Flask(__name__)
    google_auth = GoogleAuthFlask(app)

    @app.route('/login')
    def login():
        return google_auth.redirect_to_auth()

    @app.route('/auth/callback')
    def callback():
        user = google_auth.handle_callback()
        return f'Hello, {user.name}!'
"""
import logging
from typing import Optional, Callable

from flask import Flask, request, session, redirect, url_for, g

from .config import GoogleAuthConfig
from .core import GoogleAuthFlow
from .storage import BaseStorage, JsonFileStorage
from .user import GoogleUser

logger = logging.getLogger(__name__)


class GoogleAuthFlask:
    """
    Flask Google OAuth 集成

    提供开箱即用的路由和辅助方法
    """

    def __init__(
        self,
        app: Optional[Flask] = None,
        config: Optional[GoogleAuthConfig] = None,
        storage: Optional[BaseStorage] = None,
    ):
        """
        初始化 Flask Google Auth

        Args:
            app: Flask 应用实例（可选，可用 init_app 延迟初始化）
            config: OAuth 配置（可选，从环境变量加载）
            storage: 存储后端（可选，默认使用 JsonFileStorage）
        """
        self.config = config
        self.storage = storage
        self.auth_flow: Optional[GoogleAuthFlow] = None

        # 默认配置
        self.session_key = "google_auth_user"
        self.state_session_key = "google_auth_state"

        if app is not None:
            self.init_app(app, config, storage)

    def init_app(
        self,
        app: Flask,
        config: Optional[GoogleAuthConfig] = None,
        storage: Optional[BaseStorage] = None,
    ):
        """
        延迟初始化

        Args:
            app: Flask 应用
            config: OAuth 配置
            storage: 存储后端
        """
        self.app = app

        # 加载配置
        if config is None:
            config = GoogleAuthConfig.from_env(
                redirect_uri=app.config.get("GOOGLE_REDIRECT_URI")
            )
        self.config = config

        # 初始化存储
        if storage is None:
            data_dir = app.config.get("GOOGLE_AUTH_DATA_DIR", "./data")
            storage = JsonFileStorage(data_dir)
        self.storage = storage

        # 初始化 Auth Flow
        self.auth_flow = GoogleAuthFlow(self.config, self.storage)

        # 注册路由
        self._register_routes()

        # 注册 before_request 代理
        app.before_request(self._load_user)

        logger.info("[GoogleAuthFlask] Initialized")

    def _register_routes(self):
        """注册默认路由"""

        @self.app.route("/auth/google")
        def google_login():
            """Google 登录入口"""
            return self.redirect_to_auth()

        @self.app.route("/auth/google/callback", methods=['GET', 'POST'])
        def google_callback():
            """Google OAuth 回调"""
            return self.handle_callback()

        @self.app.route("/auth/google/logout")
        def google_logout():
            """登出"""
            return self.logout()

    def _load_user(self):
        """从 session 加载当前用户到 g"""
        user_data = session.get(self.session_key)
        if user_data:
            g.google_user = GoogleUser.from_dict(user_data)
        else:
            g.google_user = None

    def redirect_to_auth(
        self,
        login_hint: Optional[str] = None,
        prompt: Optional[str] = None,
        access_type: Optional[str] = None,
        next_url: Optional[str] = None,
    ):
        """
        重定向到 Google OAuth 授权页面

        Args:
            login_hint: 提示用户登录的邮箱
            prompt: "none", "consent", "select_account"
            access_type: "online" 或 "offline"
            next_url: 登录成功后的跳转地址
        """
        auth_url, state = self.auth_flow.get_authorization_url(
            login_hint=login_hint,
            prompt=prompt,
            access_type=access_type,
        )

        # 保存 state 和 next_url 到 session
        session[self.state_session_key] = {"state": state, "next_url": next_url}

        logger.info(
            f"[GoogleAuthFlask] Redirecting to Google Auth, state={state[:8]}..."
        )
        return redirect(auth_url)

    def handle_callback(self):
        """
        处理 OAuth 回调

        Returns:
            Flask 响应（重定向或 JSON）
        """
        # 获取参数（支持 GET 和 POST）
        code = request.args.get("code") or request.form.get("code")
        state = request.args.get("state") or request.form.get("state")
        error = request.args.get("error") or request.form.get("error")

        # 调试：打印所有参数
        logger.info(f"[GoogleAuthFlask] Callback request: method={request.method}, args={dict(request.args)}, form={dict(request.form)}")

        if error:
            logger.warning(f"[GoogleAuthFlask] OAuth error: {error}")
            error_messages = {
                "access_denied": "用户拒绝了授权请求",
                "invalid_request": "请求无效",
                "unauthorized_client": "未授权的客户端",
                "invalid_scope": "作用域无效",
            }
            message = error_messages.get(error, f"认证失败: {error}")
            return self._error_response(message), 400

        if not code or not state:
            logger.warning("[GoogleAuthFlask] Missing code or state in callback")
            return self._error_response("授权回调参数不完整"), 400

        # 验证 state
        session_data = session.pop(self.state_session_key, {})
        session_state = session_data.get("state")
        next_url = session_data.get("next_url") or "/"

        if session_state != state:
            logger.warning(
                f"[GoogleAuthFlask] State mismatch: expected={session_state}, got={state}"
            )
            return self._error_response("State 验证失败"), 400

        # 获取用户信息
        try:
            user = self.auth_flow.get_user_from_code(code, state)
        except ValueError as e:
            logger.error(f"[GoogleAuthFlask] Failed to get user: {e}")
            return self._error_response(f"获取用户信息失败: {e}"), 400

        # 保存到 session
        session[self.session_key] = user.to_dict()
        session.permanent = True

        logger.info(f"[GoogleAuthFlask] User logged in: {user.email}")

        # 检查是否是 AJAX 请求
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return {"success": True, "user": user.to_dict()}

        return redirect(next_url)

    def logout(self, redirect_url: str = "/"):
        """
        登出当前用户

        Args:
            redirect_url: 登出后的跳转地址
        """
        user = getattr(g, "google_user", None)
        if user:
            logger.info(f"[GoogleAuthFlask] User logged out: {user.email}")

        session.pop(self.session_key, None)
        session.pop(self.state_session_key, None)

        return redirect(redirect_url)

    def get_current_user(self) -> Optional[GoogleUser]:
        """
        获取当前登录的用户

        Returns:
            GoogleUser 对象或 None
        """
        return getattr(g, "google_user", None)

    @property
    def is_authenticated(self) -> bool:
        """检查当前是否已登录"""
        return self.get_current_user() is not None

    def login_required(self, f: Callable) -> Callable:
        """
        登录装饰器

        用法：
            @app.route('/protected')
            @google_auth.login_required
            def protected():
                return 'Secret content!'
        """

        def wrapper(*args, **kwargs):
            if not self.is_authenticated:
                # 保存原始 URL 用于登录后跳转
                return self.redirect_to_auth(next_url=request.path)
            return f(*args, **kwargs)

        wrapper.__name__ = f.__name__
        return wrapper

    def _error_response(self, message: str):
        """生成错误响应"""
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return {"success": False, "error": message}
        return f"<h1>认证失败</h1><p>{message}</p><p><a href='/'>返回首页</a></p>"


# 辅助函数
def get_current_user() -> Optional[GoogleUser]:
    """
    获取当前登录的用户（便捷函数）

    需要先初始化 GoogleAuthFlask
    """
    return getattr(g, "google_user", None)


def is_authenticated() -> bool:
    """检查当前是否已登录（便捷函数）"""
    return get_current_user() is not None
