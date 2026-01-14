"""
社交登录示例 - 支持多个登录平台

运行前设置环境变量：
    export GOOGLE_CLIENT_ID="your-google-client-id"

    # 可选：启用更多登录方式
    export FACEBOOK_APP_ID="your-facebook-app-id"
    export GITHUB_CLIENT_ID="your-github-client-id"
    export MICROSOFT_CLIENT_ID="your-microsoft-client-id"

运行：
    pip install flask requests
    python examples/social_login_app.py
"""
import logging
import os
from flask import Flask, render_template_string, jsonify, request, session, redirect, url_for
from dotenv import load_dotenv

# 加载 .env 文件
load_dotenv()

from google_auth.social_auth import SocialLoginConfig, verify_social_token
from google_auth.flask_social import SocialAuthFlask

# 设置日志
logging.basicConfig(level=logging.INFO)

# 创建 Flask 应用
app = Flask(__name__)
app.secret_key = "your-secret-key-change-in-production"

# ===== 社交登录配置 =====
# 方式一：使用环境变量配置（推荐用于生产）
social_config = SocialLoginConfig.from_env()

# 方式二：手动配置（用于开发测试）
# social_config = SocialLoginConfig({
#     'google': {
#         'enabled': True,
#         'client_id': os.environ.get('GOOGLE_CLIENT_ID', ''),
#         'order': 1
#     },
#     'github': {
#         'enabled': True,
#         'client_id': os.environ.get('GITHUB_CLIENT_ID', ''),
#         'order': 2
#     },
#     'facebook': {
#         'enabled': False,  # 暂时关闭
#         'app_id': os.environ.get('FACEBOOK_APP_ID', ''),
#         'order': 3
#     },
# })

# 初始化社交登录
social_auth = SocialAuthFlask(app, config=social_config)

# HTML 模板
HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>Social Login Demo</title>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 20px;
        }
        .container {
            background: white;
            padding: 40px;
            border-radius: 16px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
            width: 100%;
            max-width: 450px;
            text-align: center;
        }
        h1 { color: #333; margin-bottom: 10px; }
        .subtitle { color: #666; margin-bottom: 30px; font-size: 14px; }

        .social-buttons {
            display: flex;
            flex-direction: column;
            gap: 12px;
        }
        .social-btn {
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 14px 20px;
            border: none;
            border-radius: 8px;
            font-size: 15px;
            font-weight: 500;
            cursor: pointer;
            transition: all 0.2s;
            color: white;
            position: relative;
            overflow: hidden;
        }
        .social-btn:hover:not(.disabled) {
            transform: translateY(-2px);
            box-shadow: 0 6px 20px rgba(0,0,0,0.2);
        }
        .social-btn:active:not(.disabled) { transform: translateY(0); }
        .social-btn img {
            width: 20px;
            height: 20px;
            margin-right: 12px;
            background: white;
            border-radius: 4px;
            padding: 2px;
        }
        .social-btn .google-logo {
            background: transparent;
            padding: 0;
        }

        /* 各平台按钮样式 */
        .btn-google {
            background: white;
            color: #333;
            border: 1px solid #ddd;
        }
        .btn-google:hover { background: #f8f8f8; }

        .btn-facebook { background: #1877f2; }
        .btn-facebook:hover { background: #166fe5; }

        .btn-twitter { background: #000000; }
        .btn-twitter:hover { background: #333; }

        .btn-github { background: #333333; }
        .btn-github:hover { background: #555; }

        .btn-linkedin { background: #0a66c2; }
        .btn-linkedin:hover { background: #0855a0; }

        .btn-microsoft { background: #00a4ef; }
        .btn-microsoft:hover { background: #0093d6; }

        .btn-apple { background: #000000; }
        .btn-apple:hover { background: #333; }

        /* 未启用状态 */
        .social-btn.disabled {
            opacity: 0.5;
            cursor: not-allowed;
            background: #999;
        }
        .social-btn.disabled:hover {
            transform: none;
            box-shadow: none;
        }

        /* 用户信息卡片 */
        .user-card {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            border-radius: 12px;
            margin: 20px 0;
        }
        .avatar {
            width: 80px;
            height: 80px;
            border-radius: 50%;
            border: 4px solid white;
            margin-bottom: 15px;
        }
        .user-name { font-size: 24px; font-weight: bold; margin-bottom: 8px; }
        .user-email { opacity: 0.9; margin-bottom: 15px; }
        .provider-badge {
            display: inline-block;
            background: rgba(255,255,255,0.2);
            padding: 4px 12px;
            border-radius: 20px;
            font-size: 12px;
        }
        .logout-btn {
            display: inline-block;
            padding: 12px 30px;
            background: #6c757d;
            color: white;
            text-decoration: none;
            border-radius: 8px;
            margin-top: 10px;
            transition: background 0.2s;
        }
        .logout-btn:hover { background: #5a6268; }

        .divider {
            margin: 25px 0;
            color: #999;
            font-size: 13px;
        }
        .divider::before, .divider::after {
            content: '';
            display: inline-block;
            width: 30%;
            height: 1px;
            background: #ddd;
            vertical-align: middle;
            margin: 0 10px;
        }

        /* 提示信息 */
        .info-text {
            color: #999;
            font-size: 12px;
            margin-top: 15px;
        }
    </style>
</head>
<body>
    <div class="container">
        {% if user %}
        <div class="user-card">
            {% if user.picture %}
            <img src="{{ user.picture }}" class="avatar" alt="Avatar">
            {% endif %}
            <div class="user-name">{{ user.name }}</div>
            <div class="user-email">{{ user.email }}</div>
            <div class="provider-badge">
                📱 通过 {{ user.provider|title }} 登录
            </div>
            <div>
                <a href="/logout" class="logout-btn">退出登录</a>
            </div>
        </div>
        {% else %}
        <h1>欢迎登录</h1>
        <p class="subtitle">选择一个方式继续</p>

        <div class="social-buttons">
            <!-- 所有社交登录按钮 -->
            {% for provider in all_providers %}
            {% if provider.provider_id == 'google' %}
            <!-- Google Sign-In Button -->
            <div id="google-button"></div>

            {% elif provider.provider_id == 'facebook' %}
            <button class="social-btn btn-facebook" onclick="loginWith('facebook')">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="white" style="margin-right:12px">
                    <path d="M24 12.073c0-6.627-5.373-12-12-12s-12 5.373-12 12c0 5.99 4.388 10.954 10.125 11.854v-8.385H7.078v-3.47h3.047V9.43c0-3.007 1.792-4.669 4.533-4.669 1.312 0 2.686.235 2.686.235v2.953H15.83c-1.491 0-1.956.925-1.956 1.874v2.25h3.328l-.532 3.47h-2.796v8.385C19.612 23.027 24 18.062 24 12.073z"/>
                </svg>
                Sign in with Facebook
            </button>

            {% elif provider.provider_id == 'github' %}
            <button class="social-btn btn-github" onclick="loginWith('github')">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="white" style="margin-right:12px">
                    <path d="M12 0c-6.626 0-12 5.373-12 12 0 5.302 3.438 9.8 8.207 11.387.599.111.793-.261.793-.577v-2.234c-3.338.726-4.033-1.416-4.033-1.416-.546-1.387-1.333-1.756-1.333-1.756-1.089-.745.083-.729.083-.729 1.205.084 1.839 1.237 1.839 1.237 1.07 1.834 2.807 1.304 3.492.997.107-.775.418-1.305.762-1.604-2.665-.305-5.467-1.334-5.467-5.931 0-1.311.469-2.381 1.236-3.221-.124-.303-.535-1.524.117-3.176 0 0 1.008-.322 3.301 1.23.957-.266 1.983-.399 3.003-.404 1.02.005 2.047.138 3.006.404 2.291-1.552 3.297-1.23 3.297-1.23.653 1.653.242 2.874.118 3.176.77.84 1.235 1.911 1.235 3.221 0 4.609-2.807 5.624-5.479 5.921.43.372.823 1.102.823 2.222v3.293c0 .319.192.694.801.576 4.765-1.589 8.199-6.086 8.199-11.386 0-6.627-5.373-12-12-12z"/>
                </svg>
                Sign in with GitHub
            </button>

            {% elif provider.provider_id == 'twitter' %}
            <button class="social-btn btn-twitter" onclick="loginWith('twitter')">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="white" style="margin-right:12px">
                    <path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z"/>
                </svg>
                Sign in with Twitter
            </button>

            {% elif provider.provider_id == 'linkedin' %}
            <button class="social-btn btn-linkedin" onclick="loginWith('linkedin')">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="white" style="margin-right:12px">
                    <path d="M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433c-1.144 0-2.063-.926-2.063-2.065 0-1.138.92-2.063 2.063-2.063 1.14 0 2.064.925 2.064 2.063 0 1.139-.925 2.065-2.064 2.065zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003z"/>
                </svg>
                Sign in with LinkedIn
            </button>

            {% elif provider.provider_id == 'microsoft' %}
            <button class="social-btn btn-microsoft" onclick="loginWith('microsoft')">
                <svg width="20" height="20" viewBox="0 0 24 24" style="margin-right:12px">
                    <rect x="1" y="1" width="10" height="10" fill="#f25022"/>
                    <rect x="1" y="13" width="10" height="10" fill="#00a4ef"/>
                    <rect x="13" y="1" width="10" height="10" fill="#7fba00"/>
                    <rect x="13" y="13" width="10" height="10" fill="#ffb900"/>
                </svg>
                Sign in with Microsoft
            </button>

            {% elif provider.provider_id == 'apple' %}
            <button class="social-btn btn-apple" onclick="loginWith('apple')">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="white" style="margin-right:12px">
                    <path d="M17.05 20.28c-.98.95-2.05.8-3.08.35-1.09-.46-2.09-.48-3.24 0-1.44.62-2.2.45-3.06-.35-1.65-.82-3.23-.25-4.65.74-2.02 2.47-1.5 3.25-1.5.78 0 1.58.42 2.5.42.92 0 1.92-.55 2.83-.55.92 0 2.2.72 2.85 1.35-.15.09-.85.5-1.05 1.55-.23 1.17.32 2.85.42 3.15.1.3.35.95.05 1.5-.3.55-1.05.45-1.95.45-1.65 0-2.5-.7-3.05-.7-.55 0-1.45.7-2.5.7-1.05 0-2.15-.7-2.7-.7-.55 0-1.5.7-2.5.7-1.67 0-3-1.85-3-4.5 0-2.6 2.15-3.85 4.25-3.85 1.4 0 2.35.7 3.05.7.7 0 1.8-.7 3.05-.7 2.2 0 4 2.1 4 4.5 0 2.6-1.8 4-3.25 4-.55 0-1.2-.35-1.95-.35-.75 0-1.45.35-2.05.35-.6 0-1.4-.35-1.95-.35-.55 0-1.25.35-1.8.35-.55 0-1.3-.35-1.9-.35-.6 0-1.4.35-1.95.35z"/>
                </svg>
                Sign in with Apple
            </button>

            {% endif %}
            {% endfor %}
        </div>

        <p class="info-text">🔒 你的信息安全受保护，我们不会存储你的密码</p>

        <script>
            const enabledProviders = {{ enabled_providers|tojson }};

            // 社交登录处理
            function loginWith(provider) {
                // 打开新窗口进行 OAuth 授权
                const width = 600;
                const height = 700;
                const left = (screen.width / 2) - (width / 2);
                const top = (screen.height / 2) - (height / 2);
                const authWindow = window.open(
                    `/social/auth/${provider}`,
                    'Social Login',
                    `width=${width},height=${height},left=${left},top=${top}`
                );

                // 监听窗口关闭
                const checkClosed = setInterval(() => {
                    if (authWindow.closed) {
                        clearInterval(checkClosed);
                        window.location.reload();
                    }
                }, 500);
            }

            // Google Sign-In
            {% if 'google' in enabled_providers %}
            (function() {
                const googleClientId = '{{ google_client_id }}';

                function handleCredentialResponse(response) {
                    console.log('Google credential received');
                    fetch('/social/verify', {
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
                            console.log('Login successful');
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

                // 加载 Google GIS SDK
                const script = document.createElement('script');
                script.src = 'https://accounts.google.com/gsi/client';
                script.async = true;
                script.defer = true;
                script.onload = function() {
                    google.accounts.id.initialize({
                        client_id: googleClientId,
                        callback: handleCredentialResponse,
                        auto_prompt: false
                    });
                    google.accounts.id.renderButton(
                        document.getElementById('google-button'),
                        {
                            theme: 'outline',
                            size: 'large',
                            width: 370,
                            text: 'signin_with',
                            shape: 'rectangular'
                        }
                    );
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


@app.route("/")
def index():
    """首页"""
    from flask import url_for
    from google_auth.social_auth import SocialAuthManager

    user = social_auth.get_current_user()
    enabled_providers = social_auth.get_enabled_providers()

    # 获取所有可用的提供者（包括未启用的）
    all_providers = []
    provider_order = ['google', 'facebook', 'github', 'twitter', 'linkedin', 'microsoft', 'apple']

    for provider_id in provider_order:
        provider_class = SocialAuthManager.get_provider(provider_id)
        if provider_class:
            all_providers.append({
                'provider_id': provider_id,
                'display_name': provider_class.DISPLAY_NAME,
                'icon_url': provider_class.ICON_URL,
                'button_color': provider_class.BUTTON_COLOR,
                'enabled': provider_id in enabled_providers
            })

    return render_template_string(
        HTML_TEMPLATE,
        user=user,
        all_providers=all_providers,
        enabled_providers=enabled_providers,
        google_client_id=social_config.get_provider_config('google').get('client_id', ''),
    )


@app.route("/logout")
def logout():
    """登出"""
    social_auth.get_current_user()  # 触发日志
    session.pop(social_auth.session_key, None)
    return redirect("/")


@app.route("/api/me")
def api_me():
    """API: 获取当前用户信息"""
    if not social_auth.is_authenticated:
        return jsonify({"error": "Not authenticated"}), 401

    user = social_auth.get_current_user()
    return jsonify({
        "provider": user.get("provider"),
        "provider_user_id": user.get("provider_user_id"),
        "email": user.get("email"),
        "name": user.get("name"),
        "picture": user.get("picture"),
    })


@app.route("/protected")
@social_auth.login_required
def protected():
    """受保护的页面（需要登录）"""
    user = social_auth.get_current_user()
    return f"Hello, {user.get('name')}! 这是一个受保护的页面。你通过 {user.get('provider')} 登录。"


@app.route("/config")
def show_config():
    """显示当前配置（调试用）"""
    enabled = social_auth.get_enabled_providers()
    configs = {}
    for provider in enabled:
        configs[provider] = social_config.get_provider_config(provider)

    return jsonify({
        "enabled_providers": enabled,
        "configs": configs,
        "all_available": list(social_auth.config.config.keys())
    })


if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("Social Login Demo")
    print("=" * 60)

    enabled = social_auth.get_enabled_providers()
    print(f"\n已启用的登录方式: {', '.join(enabled)}")

    print(f"\n访问 http://localhost:5001 开始使用")
    print("=" * 60 + "\n")

    app.run(debug=True, port=5001, host='0.0.0.0')
