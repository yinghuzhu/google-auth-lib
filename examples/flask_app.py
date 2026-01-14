"""
Flask 集成示例 - 快速在 Flask 应用中集成 Google 登录

运行前请设置环境变量：
    export GOOGLE_CLIENT_ID="your-client-id"
    export GOOGLE_CLIENT_SECRET="your-client-secret"
    export GOOGLE_REDIRECT_URI="http://localhost:5000/auth/google/callback"

运行：
    pip install flask
    python examples/flask_app.py
"""
import logging
import os
from flask import Flask, render_template_string, jsonify, g, request, session

from google_auth import GoogleAuthConfig, JsonFileStorage
from google_auth.flask_integration import GoogleAuthFlask, is_authenticated, get_current_user

# 设置日志
logging.basicConfig(level=logging.INFO)

# 创建 Flask 应用
app = Flask(__name__)
app.secret_key = "your-secret-key-here"  # 生产环境请使用强密钥

# 初始化 Google Auth
google_auth = GoogleAuthFlask(app)

# HTML 模板
HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>Google Auth Demo</title>
    <style>
        body { font-family: Arial, sans-serif; max-width: 800px; margin: 50px auto; padding: 20px; }
        .container { text-align: center; }
        .user-card { background: #f5f5f5; padding: 20px; border-radius: 8px; margin: 20px 0; }
        .avatar { width: 80px; height: 80px; border-radius: 50%; }
        .logout-btn { display: inline-block; padding: 10px 24px; background: #6c757d; color: white; text-decoration: none; border-radius: 4px; }
        .logout-btn:hover { background: #5a6268; }
    </style>
</head>
<body>
    <div class="container">
        <h1>Google Auth Demo</h1>
        {% if user %}
        <div class="user-card">
            {% if user.picture %}
            <img src="{{ user.picture }}" class="avatar" alt="Avatar">
            {% endif %}
            <h2>{{ user.name }}</h2>
            <p>{{ user.email }}</p>
            <p>Google ID: {{ user.google_id }}</p>
        </div>
        <a href="/auth/google/logout" class="logout-btn">登出</a>
        {% else %}
        <!-- Google 官方按钮（popup 模式 + 后端验证） -->
        <script src="https://accounts.google.com/gsi/client" async defer></script>
        <script>
            function initGoogleButton() {
                google.accounts.id.initialize({
                    client_id: "{{ google_client_id }}",
                    callback: handleCredentialResponse,
                    auto_prompt: false,
                    cancel_on_tap_outside: false
                });
                google.accounts.id.renderButton(
                    document.getElementById("google_button"),
                    {
                        type: "standard",
                        size: "large",
                        theme: "outline",
                        text: "signin_with",
                        shape: "rectangular",
                        logo_alignment: "left",
                        width: 300
                    }
                );
            }

            // 处理返回的 credential，发送到后端验证
            async function handleCredentialResponse(response) {
                try {
                    const res = await fetch('/auth/google/verify', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ credential: response.credential })
                    });
                    const data = await res.json();
                    if (data.success) {
                        window.location.href = '/';
                    } else {
                        alert('登录失败: ' + (data.error || '未知错误'));
                    }
                } catch (e) {
                    console.error('Login error:', e);
                    alert('登录失败，请重试');
                }
            }

            // 等待库加载完成后初始化
            if (window.google) {
                initGoogleButton();
            } else {
                window.addEventListener('load', initGoogleButton);
            }
        </script>
        <div id="google_button"></div>
        {% endif %}
    </div>
</body>
</html>
"""


@app.route("/")
def index():
    """首页"""
    user = get_current_user()
    google_client_id = os.environ.get('GOOGLE_CLIENT_ID', '')
    return render_template_string(HTML_TEMPLATE, user=user, google_client_id=google_client_id)


@app.route("/auth/google/verify", methods=["POST"])
def verify_google_credential():
    """验证前端 Google GIS 返回的 credential"""
    from google_auth import verify_credential, JsonFileStorage

    try:
        data = request.get_json()
        credential = data.get("credential")

        if not credential:
            return jsonify({"success": False, "error": "Missing credential"}), 400

        # 验证 credential 并获取用户信息
        storage = JsonFileStorage("./data")
        user = verify_credential(
            credential=credential,
            client_id=os.environ.get('GOOGLE_CLIENT_ID'),
            storage=storage
        )

        # 保存用户到 session
        session[google_auth.session_key] = user.to_dict()
        session.permanent = True

        return jsonify({"success": True, "user": user.to_dict()})

    except Exception as e:
        logging.error(f"Verification failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 400


@app.route("/api/me")
def api_me():
    """API: 获取当前用户信息"""
    if not is_authenticated():
        return jsonify({"error": "Not authenticated"}), 401

    user = get_current_user()
    return jsonify({
        "google_id": user.google_id,
        "email": user.email,
        "name": user.name,
        "picture": user.picture,
    })


@app.route("/protected")
@google_auth.login_required
def protected():
    """受保护的页面（需要登录）"""
    user = get_current_user()
    return f"Hello, {user.name}! 这是一个受保护的页面。"


if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("Flask Google Auth Demo")
    print("=" * 60)
    print("访问 http://localhost:5001 开始使用")
    print("=" * 60 + "\n")

    app.run(debug=True, port=5001, host='0.0.0.0')
