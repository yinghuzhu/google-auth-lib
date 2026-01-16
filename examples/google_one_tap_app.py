"""
Google One Tap 登录示例

演示 Google One Tap 一键登录功能。

运行前设置环境变量：
    export GOOGLE_CLIENT_ID="your-google-client-id"

运行：
    pip install flask requests python-dotenv
    python examples/google_one_tap_app.py

什么是 Google One Tap？
    Google One Tap 会在页面右上角自动弹出登录提示，
    用户只需点击"继续"即可完成登录，无需手动点击登录按钮。

特点：
    - 自动弹出：用户访问页面时自动显示（如果已登录 Google）
    - 一键登录：只需点击"继续"，无需输入密码
    - 提升转化率：相比传统登录可提升 90% 的登录率
"""
import logging
import os
from flask import Flask, render_template_string, jsonify, request, session, redirect

from dotenv import load_dotenv

# 加载 .env 文件
load_dotenv()

from google_auth.social_auth import SocialLoginConfig
from google_auth.flask_social import SocialAuthFlask

# 设置日志
logging.basicConfig(level=logging.INFO)

# 创建 Flask 应用
app = Flask(__name__)
app.secret_key = "your-secret-key-change-in-production"

# ===== Google One Tap 配置 =====
# 方式一：使用环境变量
social_config = SocialLoginConfig.from_env()
social_config.config['google']['enabled'] = True
social_config.config['google']['client_id'] = os.environ.get('GOOGLE_CLIENT_ID', '')

# 初始化社交登录（One Tap 默认启用）
social_auth = SocialAuthFlask(
    app,
    config=social_config,
    # One Tap 配置
    google_one_tap_enabled=True,        # 启用 One Tap 自动弹出
    google_one_tap_auto_select=False,   # 是否自动选择已登录账号
    google_one_tap_cancel_on_tap_outside=True,  # 点击外部是否关闭
)

# HTML 模板
HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Google One Tap 登录示例</title>
    <style>
        * {
            box-sizing: border-box;
            margin: 0;
            padding: 0;
        }

        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 20px;
        }

        .container {
            background: white;
            padding: 48px;
            border-radius: 16px;
            box-shadow: 0 20px 60px rgba(0, 0, 0, 0.3);
            width: 100%;
            max-width: 480px;
            text-align: center;
        }

        .logo {
            width: 64px;
            height: 64px;
            margin: 0 auto 24px;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            border-radius: 16px;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 32px;
        }

        h1 {
            color: #1a1a1a;
            font-size: 28px;
            font-weight: 600;
            margin-bottom: 8px;
        }

        .subtitle {
            color: #666;
            font-size: 16px;
            margin-bottom: 32px;
        }

        .feature-box {
            background: #f8f9fa;
            border-radius: 12px;
            padding: 20px;
            margin-bottom: 24px;
            text-align: left;
        }

        .feature-box h3 {
            color: #333;
            font-size: 16px;
            margin-bottom: 8px;
            display: flex;
            align-items: center;
            gap: 8px;
        }

        .feature-box p {
            color: #666;
            font-size: 14px;
            line-height: 1.6;
        }

        .feature-icon {
            font-size: 20px;
        }

        /* Google 按钮容器 */
        .google-button-container {
            display: flex;
            justify-content: center;
            margin: 24px 0;
        }

        /* 用户信息卡片 */
        .user-card {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 32px;
            border-radius: 16px;
            margin: 24px 0;
        }

        .avatar {
            width: 96px;
            height: 96px;
            border-radius: 50%;
            border: 4px solid white;
            margin: 0 auto 16px;
            display: block;
        }

        .user-name {
            font-size: 24px;
            font-weight: 600;
            margin-bottom: 8px;
        }

        .user-email {
            opacity: 0.9;
            font-size: 14px;
            margin-bottom: 8px;
        }

        .provider-badge {
            display: inline-block;
            background: rgba(255, 255, 255, 0.2);
            padding: 6px 16px;
            border-radius: 20px;
            font-size: 13px;
            margin-bottom: 20px;
        }

        .logout-btn {
            display: inline-block;
            padding: 12px 32px;
            background: rgba(255, 255, 255, 0.2);
            color: white;
            text-decoration: none;
            border-radius: 8px;
            transition: all 0.2s;
        }

        .logout-btn:hover {
            background: rgba(255, 255, 255, 0.3);
        }

        /* 控制面板 */
        .control-panel {
            border-top: 1px solid #eee;
            padding-top: 24px;
            margin-top: 24px;
        }

        .control-panel h3 {
            color: #333;
            font-size: 16px;
            margin-bottom: 16px;
        }

        .control-group {
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 12px 0;
            border-bottom: 1px solid #f0f0f0;
        }

        .control-group:last-child {
            border-bottom: none;
        }

        .control-label {
            color: #555;
            font-size: 14px;
        }

        .switch {
            position: relative;
            display: inline-block;
            width: 48px;
            height: 24px;
        }

        .switch input {
            opacity: 0;
            width: 0;
            height: 0;
        }

        .slider {
            position: absolute;
            cursor: pointer;
            top: 0;
            left: 0;
            right: 0;
            bottom: 0;
            background-color: #ccc;
            transition: .3s;
            border-radius: 24px;
        }

        .slider:before {
            position: absolute;
            content: "";
            height: 18px;
            width: 18px;
            left: 3px;
            bottom: 3px;
            background-color: white;
            transition: .3s;
            border-radius: 50%;
        }

        input:checked + .slider {
            background-color: #667eea;
        }

        input:checked + .slider:before {
            transform: translateX(24px);
        }

        /* 状态指示器 */
        .status-indicator {
            display: inline-flex;
            align-items: center;
            gap: 6px;
            padding: 6px 12px;
            background: #f0f0f0;
            border-radius: 20px;
            font-size: 12px;
            color: #666;
            margin-bottom: 16px;
        }

        .status-dot {
            width: 8px;
            height: 8px;
            border-radius: 50%;
        }

        .status-dot.active {
            background: #4caf50;
        }

        .status-dot.inactive {
            background: #ccc;
        }

        .info-box {
            background: #e3f2fd;
            border-left: 4px solid #2196f3;
            padding: 16px;
            border-radius: 8px;
            text-align: left;
            margin-bottom: 24px;
        }

        .info-box p {
            color: #1565c0;
            font-size: 14px;
            line-height: 1.6;
        }
    </style>
</head>
<body>
    <div class="container">
        {% if user %}
        <!-- 已登录状态 -->
        <div class="logo">🎉</div>
        <h1>登录成功！</h1>
        <p class="subtitle">你已通过 Google One Tap 成功登录</p>

        <div class="user-card">
            {% if user.picture %}
            <img src="{{ user.picture }}" class="avatar" alt="Avatar">
            {% endif %}
            <div class="user-name">{{ user.name }}</div>
            <div class="user-email">{{ user.email }}</div>
            <div class="provider-badge">
                ✨ 通过 Google One Tap 登录
            </div>
            <div>
                <a href="/logout" class="logout-btn">退出登录</a>
            </div>
        </div>

        {% else %}
        <!-- 未登录状态 -->
        <div class="logo">🔐</div>
        <h1>Google One Tap</h1>
        <p class="subtitle">体验一键登录的便捷</p>

        <div class="status-indicator">
            <span class="status-dot {{ 'active' if one_tap_enabled else 'inactive' }}"></span>
            One Tap 状态: {{ '已启用' if one_tap_enabled else '已禁用' }}
        </div>

        <div class="info-box">
            <p>
                <strong>💡 提示：</strong>如果你已经在浏览器中登录了 Google，
                页面右上角会自动弹出登录提示。点击"继续"即可完成登录。
            </p>
        </div>

        <div class="feature-box">
            <h3><span class="feature-icon">⚡</span> 自动弹出</h3>
            <p>访问页面时自动显示登录提示，无需手动点击登录按钮</p>
        </div>

        <div class="feature-box">
            <h3><span class="feature-icon">👆</span> 一键登录</h3>
            <p>只需点击"继续"，无需输入用户名和密码</p>
        </div>

        <div class="feature-box">
            <h3><span class="feature-icon">🔒</span> 安全可靠</h3>
            <p>由 Google 提供的安全认证，支持 PKCE 和 CSRF 防护</p>
        </div>

        <!-- Google 登录按钮 -->
        <div class="google-button-container">
            <div id="google-button"></div>
        </div>

        <!-- 控制面板 -->
        <div class="control-panel">
            <h3>🎛️ One Tap 控制</h3>

            <div class="control-group">
                <span class="control-label">启用 One Tap 自动弹出</span>
                <label class="switch">
                    <input type="checkbox" id="one-tap-toggle"
                           {{ 'checked' if one_tap_enabled else '' }}
                           onchange="toggleOneTap(this.checked)">
                    <span class="slider"></span>
                </label>
            </div>

            <div class="control-group">
                <span class="control-label">自动选择已登录账号</span>
                <label class="switch">
                    <input type="checkbox" id="auto-select-toggle"
                           {{ 'checked' if auto_select else '' }}
                           onchange="toggleAutoSelect(this.checked)">
                    <span class="slider"></span>
                </label>
            </div>

            <div class="control-group">
                <span class="control-label">点击外部关闭提示</span>
                <label class="switch">
                    <input type="checkbox" id="cancel-outside-toggle"
                           {{ 'checked' if cancel_on_tap_outside else '' }}
                           onchange="toggleCancelOnTapOutside(this.checked)">
                    <span class="slider"></span>
                </label>
            </div>
        </div>

        <script>
            const googleClientId = '{{ google_client_id }}';
            const oneTapEnabled = {{ 'true' if one_tap_enabled else 'false' }};
            const autoSelect = {{ 'true' if auto_select else 'false' }};
            const cancelOnTapOutside = {{ 'true' if cancel_on_tap_outside else 'false' }};

            function handleCredentialResponse(response) {
                console.log('[Google One Tap] 收到凭证');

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
                        console.log('[Google One Tap] 登录成功');
                        window.location.reload();
                    } else {
                        alert('登录失败: ' + (data.error || '未知错误'));
                    }
                })
                .catch(e => {
                    console.error('[Google One Tap] 登录错误:', e);
                    alert('登录失败，请重试');
                });
            }

            // One Tap 状态通知
            function handleOneTapNotification(notification) {
                console.log('[Google One Tap] 状态通知:', notification);

                if (notification.isNotDisplayed()) {
                    console.log('[Google One Tap] 未显示（可能未登录 Google）');
                } else if (notification.isSkippedMoment()) {
                    console.log('[Google One Tap] 用户跳过');
                } else if (notification.isDismissedMoment()) {
                    console.log('[Google One Tap] 已关闭');
                }
            }

            // 初始化 Google Identity Services
            function initGoogleGIS() {
                google.accounts.id.initialize({
                    client_id: googleClientId,
                    callback: handleCredentialResponse,
                    auto_select: autoSelect,
                    cancel_on_tap_outside: cancelOnTapOutside
                });

                // 渲染登录按钮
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

                // 显示 One Tap 提示
                if (oneTapEnabled) {
                    google.accounts.id.prompt(handleOneTapNotification);
                    console.log('[Google One Tap] 已启用');
                }
            }

            // 加载 Google GIS SDK
            const script = document.createElement('script');
            script.src = 'https://accounts.google.com/gsi/client';
            script.async = true;
            script.defer = true;
            script.onload = initGoogleGIS;
            document.head.appendChild(script);

            // 控制函数
            function toggleOneTap(enabled) {
                fetch('/config/one_tap', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({enabled: enabled})
                }).then(() => window.location.reload());
            }

            function toggleAutoSelect(enabled) {
                fetch('/config/auto_select', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({enabled: enabled})
                }).then(() => window.location.reload());
            }

            function toggleCancelOnTapOutside(enabled) {
                fetch('/config/cancel_on_tap_outside', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({enabled: enabled})
                }).then(() => window.location.reload());
            }
        </script>
        {% endif %}
    </div>
</body>
</html>
"""


@app.route("/")
def index():
    """首页"""
    user = social_auth.get_current_user()

    return render_template_string(
        HTML_TEMPLATE,
        user=user,
        google_client_id=social_config.get_provider_config('google').get('client_id', ''),
        one_tap_enabled=social_auth.google_one_tap_enabled,
        auto_select=social_auth.google_one_tap_auto_select,
        cancel_on_tap_outside=social_auth.google_one_tap_cancel_on_tap_outside,
    )


@app.route("/logout")
def logout():
    """登出"""
    session.pop(social_auth.session_key, None)
    return redirect("/")


# ===== 配置控制端点 =====

@app.route("/config/one_tap", methods=["POST"])
def config_one_tap():
    """控制 One Tap 启用状态"""
    data = request.get_json()
    enabled = data.get('enabled', False)

    if enabled:
        social_auth.enable_google_one_tap(
            auto_select=social_auth.google_one_tap_auto_select,
            cancel_on_tap_outside=social_auth.google_one_tap_cancel_on_tap_outside
        )
    else:
        social_auth.disable_google_one_tap()

    return jsonify({"success": True, "enabled": social_auth.google_one_tap_enabled})


@app.route("/config/auto_select", methods=["POST"])
def config_auto_select():
    """控制自动选择"""
    data = request.get_json()
    social_auth.google_one_tap_auto_select = data.get('enabled', False)
    return jsonify({"success": True, "auto_select": social_auth.google_one_tap_auto_select})


@app.route("/config/cancel_on_tap_outside", methods=["POST"])
def config_cancel_on_tap_outside():
    """控制点击外部关闭"""
    data = request.get_json()
    social_auth.google_one_tap_cancel_on_tap_outside = data.get('enabled', True)
    return jsonify({"success": True, "cancel_on_tap_outside": social_auth.google_one_tap_cancel_on_tap_outside})


if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("Google One Tap 登录示例")
    print("=" * 60)
    print("\n✨ Google One Tap 特点:")
    print("   - 自动弹出登录提示")
    print("   - 一键完成登录")
    print("   - 提升用户转化率")
    print("\n📋 配置:")
    print(f"   - One Tap 启用: {social_auth.google_one_tap_enabled}")
    print(f"   - 自动选择: {social_auth.google_one_tap_auto_select}")
    print(f"   - 点击外部关闭: {social_auth.google_one_tap_cancel_on_tap_outside}")
    print(f"\n🌐 访问 http://localhost:5001 开始体验")
    print("=" * 60 + "\n")

    app.run(debug=True, port=5001, host='0.0.0.0')
