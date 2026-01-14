# Google OAuth 登录开发指南

## 目录

1. [概述](#概述)
2. [架构图](#架构图)
3. [两种实现方式对比](#两种实现方式对比)
4. [推荐方案：前端 GIS + 后端验证](#推荐方案前端-gis--后端验证)
5. [完整配置流程](#完整配置流程)
6. [时序图](#时序图)
7. [代码示例](#代码示例)
8. [常见问题排查](#常见问题排查)
9. [参考资料](#参考资料)

---

## 概述

本文档详细说明如何在 Web 应用中集成 Google OAuth 登录功能。支持 **Flask** 框架，但原理同样适用于其他后端框架。

### 什么是 Google OAuth 2.0？

Google OAuth 2.0 是一个开放标准，允许用户授权第三方应用访问其 Google 账户信息，而无需将用户名和密码提供给第三方应用。

### 核心概念

| 概念 | 说明 |
|------|------|
| **Client ID** | 应用在 Google Cloud Console 注册后获得的唯一标识 |
| **Client Secret** | 用于后端验证的密钥，绝不能暴露在前端代码中 |
| **Redirect URI** | 用户授权后 Google 重定向回应用的地址 |
| **Authorized JavaScript Origins** | 允许使用 GIS SDK 的前端域名 |
| **Scope** | 请求访问的用户信息范围（如 email, profile） |

---

## 架构图

### 整体架构

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              Google OAuth 2.0                               │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌──────────────┐         ┌──────────────┐         ┌──────────────┐        │
│  │    用户      │         │  你的应用    │         │  Google 服务器│       │
│  │  (Browser)   │         │  (Frontend)  │         │  (OAuth/API) │        │
│  └──────┬───────┘         └──────┬───────┘         └──────┬───────┘        │
│         │                        │                        │                 │
│         │  1. 点击登录按钮       │                        │                 │
│         ├───────────────────────>│                        │                 │
│         │                        │                        │                 │
│         │                        │  2. 加载 GIS SDK        │                 │
│         │                        ├───────────────────────>│                 │
│         │                        │  3. 返回 JWT Token     │                 │
│         │                        │<───────────────────────┤                 │
│         │                        │                        │                 │
│         │  4. 弹出 Google 登录窗 │                        │                 │
│         ├───────────────────────────────────────────────>│                 │
│         │                        │                        │                 │
│         │  5. 用户确认授权       │                        │                 │
│         │<───────────────────────────────────────────────┤                 │
│         │                        │                        │                 │
│         │  6. 返回 JWT Credential │                        │                 │
│         │<───────────────────────────────────────────────┤                 │
│         │                        │                        │                 │
│         │  7. 发送 Credential 到后端验证                   │                 │
│         │  ─────────────────────>│                        │                 │
│         │                        │  8. 验证并获取用户信息   │                 │
│         │                        ├───────────────────────>│                 │
│         │                        │<───────────────────────┤                 │
│         │                        │                        │                 │
│         │  9. 登录成功，显示用户信息                        │                 │
│         │<───────────────────────│                        │                 │
│         │                        │                        │                 │
└─────────┴────────────────────────┴────────────────────────┴─────────────────┘
```

---

## 两种实现方式对比

### 方式一：纯后端 OAuth 流程

```
用户 → 点击登录 → 后端生成授权 URL → 重定向到 Google
   ↑                                      ↓
   └──────────────── 授权回调 ───────────────┘
                ↓
         后端用 code 换取 token
                ↓
         获取用户信息并保存 session
                ↓
         重定向回应用首页
```

**优点：**
- 安全性高，所有敏感操作在后端完成
- 可获取 refresh_token 支持离线访问

**缺点：**
- 页面会发生跳转，用户体验较差
- 需要配置多个回调 URL

### 方式二：前端 GIS + 后端验证（推荐）

```
用户 → 点击 Google 按钮 → 弹窗完成登录 → 返回 JWT Token
                                              ↓
                                       前端发送 Token 到后端
                                              ↓
                                       后端验证并保存 session
                                              ↓
                                       页面刷新显示用户信息
```

**优点：**
- 使用 Google 官方按钮，品牌统一
- 弹窗模式，页面不跳转，用户体验好
- 前端获取 Token 快速

**缺点：**
- 无法获取 refresh_token（短期授权场景够用）

---

## 推荐方案：前端 GIS + 后端验证

### 原理说明

**GIS (Google Identity Services)** 是 Google 提供的 JavaScript SDK，用于在前端快速实现登录。

**关键流程：**

1. 前端加载 GIS SDK
2. 初始化配置：`client_id`, `callback` 函数
3. 渲染官方登录按钮
4. 用户点击按钮，弹出 Google 登录窗口
5. 用户完成登录后，Google 调用 `callback` 函数，传入 JWT `credential`
6. 前端将 `credential` 发送到后端 `/auth/google/verify` 验证
7. 后端解析 JWT，验证签名和声明，提取用户信息
8. 保存用户到 session，返回成功

---

## 完整配置流程

### 第一步：创建 Google Cloud 项目

1. 访问 [Google Cloud Console](https://console.cloud.google.com/)
2. 创建新项目或选择现有项目
3. 进入 **APIs & Services** → **Credentials**

### 第二步：配置 OAuth 同意屏幕

1. 点击 **OAuth consent screen**
2. 选择 **External**（外部用户）
3. 填写必需信息：
   - App name: 应用名称
   - User support email: 支持邮箱
   - Developer contact: 开发者联系邮箱
4. 添加 Scopes（权限范围）：
   - `.../auth/userinfo.email`
   - `.../auth/userinfo.profile`
   - `openid`

### 第三步：创建 OAuth 2.0 客户端 ID

1. 点击 **Create Credentials** → **OAuth client ID**
2. Application type 选择 **Web application**
3. 配置以下内容：

| 配置项 | 说明 | 示例 |
|--------|------|------|
| Name | 客户端名称 | My Web App |
| Authorized JavaScript origins | 允许的前端域名 | `http://localhost:5001` |
| Authorized redirect URIs | 后端回调地址 | `http://localhost:5001/auth/google/callback` |

4. 点击 **Create**，获得：
   - **Client ID**（前端使用）
   - **Client Secret**（后端使用，请妥善保管）

⚠️ **重要：生产环境必须使用 HTTPS 域名！**

---

## 时序图

### 前端 GIS + 后端验证 完整流程

```
┌─────────┐     ┌─────────┐     ┌─────────────┐     ┌──────────┐
│ Browser │     │ Frontend│     │   Backend   │     │  Google  │
└────┬────┘     └────┬────┘     └──────┬──────┘     └────┬─────┘
     │               │                  │                  │
     │  1. 访问首页   │                  │                  │
     ├──────────────>│                  │                  │
     │               │                  │                  │
     │  2. 加载 GIS SDK                 │                  │
     │<──────────────┤                  │                  │
     │               │                  │                  │
     │  3. 显示登录按钮                  │                  │
     │<──────────────┤                  │                  │
     │               │                  │                  │
     │  4. 点击登录按钮                  │                  │
     ├──────────────>│                  │                  │
     │               │                  │                  │
     │  5. 弹出 Google 登录窗口                            │
     ├──────────────────────────────────────────────────>│
     │               │                  │                  │
     │  6. 用户确认授权                                    │
     ├──────────────────────────────────────────────────>│
     │               │                  │                  │
     │  7. 返回 JWT Credential                            │
     │<───────────────────────────────────────────────────┤
     │               │                  │                  │
     │  8. GIS 调用 callback(credential)                  │
     │<──────────────┤                  │                  │
     │               │                  │                  │
     │  9. POST /auth/google/verify {credential}         │
     ├──────────────┼─────────────────>│                  │
     │               │                  │                  │
     │               │                  │ 10. 验证 JWT      │
     │               │                  ├─────────────────>│
     │               │                  │<─────────────────┤
     │               │                  │                  │
     │               │                  │ 11. 保存 session  │
     │               │                  │                  │
     │  12. 返回 {success: true}         │                  │
     │<──────────────┼─────────────────┤                  │
     │               │                  │                  │
     │  13. 刷新页面   │                  │                  │
     ├�──────────────>│                  │                  │
     │               │                  │                  │
     │  14. 返回用户信息                  │                  │
     │<──────────────┼─────────────────┤                  │
     │               │                  │                  │
     │  15. 显示用户信息                  │                  │
     │<──────────────┤                  │                  │
```

---

## 代码示例

### Flask 后端实现

#### 1. 安装依赖

```bash
pip install flask requests
```

#### 2. 完整示例代码

```python
"""
Google OAuth 登录示例 - Flask 实现

运行前设置环境变量：
    export GOOGLE_CLIENT_ID="your-client-id"
    export GOOGLE_CLIENT_SECRET="your-client-secret"
"""
import base64
import json
import logging
import os
import time
from flask import Flask, render_template_string, request, jsonify, session

app = Flask(__name__)
app.secret_key = "your-secret-key-change-in-production"

# HTML 模板
HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>Google Login Demo</title>
    <style>
        body { font-family: Arial, sans-serif; max-width: 600px; margin: 50px auto; padding: 20px; text-align: center; }
        .user-card { background: #f5f5f5; padding: 20px; border-radius: 8px; margin: 20px 0; }
        .avatar { width: 80px; height: 80px; border-radius: 50%; }
        .logout-btn { padding: 10px 24px; background: #6c757d; color: white; text-decoration: none; border-radius: 4px; }
    </style>
</head>
<body>
    <h1>Google Login Demo</h1>
    {% if user %}
    <div class="user-card">
        {% if user.picture %}
        <img src="{{ user.picture }}" class="avatar" alt="Avatar">
        {% endif %}
        <h2>{{ user.name }}</h2>
        <p>{{ user.email }}</p>
        <p>Google ID: {{ user.google_id }}</p>
    </div>
    <a href="/logout" class="logout-btn">登出</a>
    {% else %}
    <!-- Google 官方按钮 -->
    <script src="https://accounts.google.com/gsi/client" async defer></script>
    <script>
        function handleCredentialResponse(response) {
            // 发送 credential 到后端验证
            fetch('/auth/google/verify', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ credential: response.credential })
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

        window.onload = function() {
            google.accounts.id.initialize({
                client_id: "{{ google_client_id }}",
                callback: handleCredentialResponse,
                auto_prompt: false
            });
            google.accounts.id.renderButton(
                document.getElementById("google_button"),
                { theme: "outline", size: "large", width: 300 }
            );
        };
    </script>
    <div id="google_button"></div>
    {% endif %}
</body>
</html>
"""


def verify_jwt_credential(credential: str, client_id: str) -> dict:
    """
    验证 Google JWT credential

    Args:
        credential: 前端传来的 JWT 字符串
        client_id: Google Client ID

    Returns:
        用户信息字典
    """
    try:
        # 解码 JWT（格式: header.payload.signature）
        parts = credential.split('.')
        if len(parts) != 3:
            raise ValueError("Invalid credential format")

        # 解码 payload
        payload_b64 = parts[1] + '=' * (4 - len(parts[1]) % 4)
        payload = json.loads(base64.urlsafe_b64decode(payload_b64))

        # 验证基本声明
        if payload.get('iss') not in ['https://accounts.google.com', 'accounts.google.com']:
            raise ValueError("Invalid issuer")

        if payload.get('aud') != client_id:
            raise ValueError(f"Invalid audience: expected {client_id}, got {payload.get('aud')}")

        if 'email' not in payload:
            raise ValueError("Missing email in credential")

        # 验证过期时间
        exp = payload.get('exp')
        if exp and time.time() > exp:
            raise ValueError("Credential expired")

        return {
            'google_id': payload['sub'],
            'email': payload['email'],
            'name': payload.get('name', ''),
            'picture': payload.get('picture', ''),
            'email_verified': payload.get('email_verified', False),
        }

    except Exception as e:
        logging.error(f"Credential verification failed: {e}")
        raise ValueError(f"Invalid credential: {e}")


@app.route("/")
def index():
    """首页"""
    user = session.get('user')
    google_client_id = os.environ.get('GOOGLE_CLIENT_ID', '')
    return render_template_string(HTML_TEMPLATE, user=user, google_client_id=google_client_id)


@app.route("/auth/google/verify", methods=["POST"])
def verify_google_credential():
    """验证前端传来的 credential"""
    try:
        data = request.get_json()
        credential = data.get("credential")

        if not credential:
            return jsonify({"success": False, "error": "Missing credential"}), 400

        # 验证 credential
        user_info = verify_jwt_credential(
            credential=credential,
            client_id=os.environ.get('GOOGLE_CLIENT_ID')
        )

        # 保存到 session
        session['user'] = user_info
        session.permanent = True

        return jsonify({"success": True, "user": user_info})

    except Exception as e:
        logging.error(f"Verification failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 400


@app.route("/logout")
def logout():
    """登出"""
    session.pop('user', None)
    return redirect('/')


if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("Google Login Demo")
    print("=" * 60)
    print("访问 http://localhost:5001 开始使用")
    print("=" * 60 + "\n")

    app.run(debug=True, port=5001, host='0.0.0.0')
```

---

## 常见问题排查

### 问题 1：端口被占用

**错误信息：**
```
Address already in use
```

**原因：** macOS 的 AirPlay Receiver 默认占用端口 5000

**解决方案：**
```bash
# 方案1：关闭 AirPlay Receiver
# 系统设置 → 通用 → 隔空投送 → 取消勾选"隔空播放接收器"

# 方案2：使用其他端口
app.run(port=5001)  # 使用 5001 端口
```

---

### 问题 2：redirect_uri_mismatch

**错误信息：**
```
Error 400: redirect_uri_mismatch
```

**原因：** Google Cloud Console 配置的重定向 URI 与实际请求不匹配

**解决方案：**
1. 确保配置的 Redirect URI 与请求完全一致
2. 检查协议（http vs https）、域名、端口、路径
3. 本地开发使用 `localhost` 而不是 `127.0.0.1`

| 错误 | 正确 |
|------|------|
| `http://127.0.0.1:5001/auth/google/callback` | `http://localhost:5001/auth/google/callback` |
| `http://localhost:5001/callback` | `http://localhost:5001/auth/google/callback` |

---

### 问题 3：The given origin is not allowed

**错误信息：**
```
[GSI_LOGGER]: The given origin is not allowed for the given client ID.
```

**原因：** Google Cloud Console 没有配置当前域名到 "Authorized JavaScript origins"

**解决方案：**
1. 进入 Google Cloud Console → Credentials
2. 编辑 OAuth 2.0 客户端 ID
3. 在 **Authorized JavaScript origins** 中添加：
   - `http://localhost:5001`（开发环境）
   - `https://yourdomain.com`（生产环境）

---

### 问题 4：State 验证失败

**错误信息：**
```
State 验证失败: expected=None, got=xxx
```

**原因：** Cookie 域名不一致导致 session 丢失

**解决方案：**
1. 使用 `localhost` 而不是 `127.0.0.1` 访问应用
2. 确保 Flask 配置 `SERVER_NAME` 或 cookie domain 正确
3. 清除浏览器 cookie 后重试

---

### 问题 5：网络超时（中国大陆）

**错误信息：**
```
Connection to oauth2.googleapis.com timed out
```

**原因：** Google API 在中国大陆被限制访问

**解决方案：**

```bash
# 方案1：设置环境变量使用代理
export HTTP_PROXY=http://127.0.0.1:1087
export HTTPS_PROXY=http://127.0.0.1:1087

# 方案2：在代码中配置代理
import requests
response = requests.post(
    token_uri,
    data=data,
    proxies={'https': 'http://127.0.0.1:1087'}
)
```

---

### 问题 6：405 Method Not Allowed

**错误信息：**
```
405 Method Not Allowed
```

**原因：** 后端路由只支持 GET，但 GIS SDK 发送 POST 请求

**解决方案：**
```python
# 修改路由同时支持 GET 和 POST
@app.route("/auth/google/callback", methods=['GET', 'POST'])
def callback():
    code = request.args.get("code") or request.form.get("code")
    # ...
```

---

### 问题 7：授权回调参数不完整

**错误信息：**
```
授权回调参数不完整（Missing code or state）
```

**原因：** GIS SDK 的 `redirect` 模式与后端 OAuth 流程不兼容

**解决方案：**
- 使用 GIS SDK 的 **popup 模式**，不设置 `login_uri`
- 前端获取 credential 后发送到后端验证

```javascript
// 错误：使用 redirect 模式
google.accounts.id.initialize({
    client_id: "...",
    callback: handleResponse,
    login_uri: "http://localhost:5001/auth/google/callback"  // 会导致不兼容
});

// 正确：使用 popup 模式
google.accounts.id.initialize({
    client_id: "...",
    callback: handleResponse  // 不设置 login_uri
});
```

---

## 参考资料

### 官方文档

| 资源 | 链接 |
|------|------|
| Google Identity Services | https://developers.google.com/identity/gsi/web |
| OAuth 2.0 指南 | https://developers.google.com/identity/protocols/oauth2 |
| Google Sign-In 按钮 | https://developers.google.com/identity/gsi/web/tools/configurator |
| Google Cloud Console | https://console.cloud.google.com/apis/credentials |

### 相关标准

| 标准 | 链接 |
|------|------|
| OAuth 2.0 (RFC 6749) | https://datatracker.ietf.org/html/rfc6749 |
| JWT (RFC 7519) | https://datatracker.ietf.org/html/rfc7519 |
| OpenID Connect | https://openid.net/connect/ |

### 本项目

| 资源 | 路径 |
|------|------|
| Flask 集成模块 | `google_auth/flask_integration.py` |
| 核心实现 | `google_auth/core.py` |
| 完整示例 | `examples/flask_app.py` |

---

## 快速检查清单

在部署前，请确认：

- [ ] Google Cloud Console 项目已创建
- [ ] OAuth 同意屏幕已配置
- [ ] Client ID 和 Client Secret 已获取
- [ ] Authorized JavaScript origins 已配置
- [ ] Authorized redirect URIs 已配置
- [ ] 前端使用正确的 Client ID
- [ ] 后端正确配置 Client Secret
- [ ] 生产环境使用 HTTPS
- [ ] Flask secret_key 已设置为强随机值
- [ ] 用户数据存储已配置

---

*最后更新：2026-01-14*
