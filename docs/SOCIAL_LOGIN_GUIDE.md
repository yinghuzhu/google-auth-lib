# 多平台社交登录开发指南

## 目录

1. [概述](#概述)
2. [支持的登录平台](#支持的登录平台)
3. [快速开始](#快速开始)
4. [配置说明](#配置说明)
5. [分阶段启用](#分阶段启用)
6. [API 参考](#api-参考)
7. [前端集成](#前端集成)
8. [平台配置指南](#平台配置指南)

---

## 概述

`google-auth-lib` 现已支持多个社交登录平台，可通过配置灵活启用/禁用各个登录方式。

### 特性

- ✅ **统一接口** - 所有平台使用相同的验证接口
- ✅ **配置驱动** - 通过配置文件或环境变量控制启用哪些平台
- ✅ **分阶段启用** - 可按阶段逐步开放登录方式
- ✅ **前端统一** - 一套前端代码支持所有平台
- ✅ **可扩展** - 轻松添加新的登录平台

---

## 支持的登录平台

| 平台 | Provider ID | 支持模式 | 状态 |
|------|-------------|----------|------|
| ![Google](https://www.google.com/favicon.ico) Google | `google` | Popup + JWT | ✅ 完全支持 |
| ![Facebook](https://static.xx.fbcdn.net/rsrc.php/yD/r/d4ZBER0Lg-o.png) Facebook | `facebook` | Token | ✅ 完全支持 |
| ![GitHub](https://github.githubassets.com/favicons/favicon.svg) GitHub | `github` | Token | ✅ 完全支持 |
| ![Microsoft](https://login.microsoftonline.com/images/logo.svg) Microsoft | `microsoft` | Token | ✅ 完全支持 |
| ![LinkedIn](https://static.licdn.com/sc/h/8c6o6h3f8e3b8e8b4j8e8b8e) LinkedIn | `linkedin` | Token | ✅ 完全支持 |

---

## 快速开始

### 第一步：安装依赖

```bash
pip install flask requests
```

### 第二步：设置环境变量

```bash
# 必需：至少启用一个平台
export GOOGLE_CLIENT_ID="your-google-client-id"

# 可选：启用其他平台
export FACEBOOK_APP_ID="your-facebook-app-id"
export GITHUB_CLIENT_ID="your-github-client-id"
export MICROSOFT_CLIENT_ID="your-microsoft-client-id"
export LINKEDIN_CLIENT_ID="your-linkedin-client-id"
```

### 第三步：运行示例

```bash
python examples/social_login_app.py
```

访问 `http://localhost:5002` 查看效果。

---

## 配置说明

### 方式一：环境变量（推荐生产环境）

```bash
# .env 文件
GOOGLE_CLIENT_ID=xxx.googleusercontent.com
GOOGLE_ENABLED=true

FACEBOOK_APP_ID=your-facebook-app-id
FACEBOOK_ENABLED=false  # 暂时关闭

GITHUB_CLIENT_ID=your-github-client-id
GITHUB_ENABLED=true
```

### 方式二：代码配置（推荐开发环境）

```python
from google_auth.social_auth import SocialLoginConfig

config = SocialLoginConfig({
    'google': {
        'enabled': True,
        'client_id': 'your-client-id',
        'order': 1  # 按钮排序
    },
    'facebook': {
        'enabled': False,
        'app_id': 'your-app-id',
        'order': 2
    },
    'github': {
        'enabled': True,
        'client_id': 'your-client-id',
        'order': 3
    },
})
```

---

## 分阶段启用

### 阶段一：只启用 Google

```python
config = SocialLoginConfig({
    'google': {'enabled': True, 'client_id': '...'},
    'facebook': {'enabled': False},
    'github': {'enabled': False},
})
```

### 阶段二：添加 GitHub

```python
config = SocialLoginConfig({
    'google': {'enabled': True, 'client_id': '...'},
    'facebook': {'enabled': False},
    'github': {'enabled': True, 'client_id': '...'},  # 新增
})
```

### 阶段三：全平台开放

```python
config = SocialLoginConfig({
    'google': {'enabled': True, 'client_id': '...'},
    'facebook': {'enabled': True, 'app_id': '...'},
    'github': {'enabled': True, 'client_id': '...'},
    'microsoft': {'enabled': True, 'client_id': '...'},
    'linkedin': {'enabled': True, 'client_id': '...'},
})
```

---

## API 参考

### 验证 Token

```python
from google_auth.social_auth import verify_social_token

# 统一验证接口
user_info = verify_social_token(
    provider='google',      # 平台名称
    token='jwt-credential',  # Token 或 JWT
    client_id='optional'    # 可选，用于验证
)

# 返回格式
{
    'provider_id': 'google',
    'provider_user_id': '123456789',
    'email': 'user@example.com',
    'name': 'User Name',
    'picture': 'https://...',
    'raw': {...}  # 原始响应
}
```

### Flask 集成

```python
from flask import Flask
from google_auth.flask_social import SocialAuthFlask, SocialLoginConfig

app = Flask(__name__)
app.secret_key = "your-secret-key"

# 创建配置
config = SocialLoginConfig()
config.config['google']['enabled'] = True
config.config['google']['client_id'] = '...'

# 初始化
social_auth = SocialAuthFlask(app, config=config)

# 获取当前用户
user = social_auth.get_current_user()

# 登录装饰器
@app.route('/protected')
@social_auth.login_required
def protected():
    return 'Secret content!'
```

---

## 前端集成

### 基础 HTML

```html
<div class="social-buttons">
    <!-- Google 按钮 -->
    <div id="google-button"></div>

    <!-- 其他平台按钮 -->
    <button onclick="loginWith('facebook')">Facebook</button>
    <button onclick="loginWith('github')">GitHub</button>
</div>

<script>
    // Google 登录
    google.accounts.id.initialize({
        client_id: 'YOUR_GOOGLE_CLIENT_ID',
        callback: handleGoogleLogin
    });

    function handleGoogleLogin(response) {
        fetch('/social/verify', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({
                provider: 'google',
                token: response.credential
            })
        }).then(r => r.json()).then(data => {
            if (data.success) window.location.reload();
        });
    }

    // 其他平台登录（OAuth 重定向）
    function loginWith(provider) {
        window.location.href = `/social/auth/${provider}`;
    }
</script>
```

### 从后端获取配置

```javascript
// 从后端获取启用的登录方式
fetch('/config')
    .then(r => r.json())
    .then(data => {
        data.enabled_providers.forEach(provider => {
            // 动态创建按钮
            createButton(provider);
        });
    });
```

---

## 平台配置指南

### Google

1. 访问 [Google Cloud Console](https://console.cloud.google.com/)
2. 创建 OAuth 2.0 客户端 ID
3. 配置 Authorized JavaScript origins
4. 获取 Client ID

**环境变量：**
```bash
export GOOGLE_CLIENT_ID="xxx.apps.googleusercontent.com"
```

### Facebook

1. 访问 [Facebook Developers](https://developers.facebook.com/)
2. 创建应用 → 添加 Facebook 登录产品
3. 配置 Valid OAuth Redirect URIs
4. 获取 App ID

**环境变量：**
```bash
export FACEBOOK_APP_ID="your-app-id"
```

### GitHub

1. 访问 [GitHub Developer Settings](https://github.com/settings/developers)
2. OAuth Apps → New OAuth App
3. 配置 Authorization callback URL
4. 获取 Client ID

**环境变量：**
```bash
export GITHUB_CLIENT_ID="your-client-id"
export GITHUB_CLIENT_SECRET="your-client-secret"  # 后端使用
```

### Microsoft

1. 访问 [Azure Portal](https://portal.azure.com/)
2. App registrations → New registration
3. 添加平台 → Web
4. 获取 Application (client) ID

**环境变量：**
```bash
export MICROSOFT_CLIENT_ID="your-client-id"
```

### LinkedIn

1. 访问 [LinkedIn Developers](https://www.linkedin.com/developers/)
2. Create App → Sign In with LinkedIn
3. 配置 Authorized Redirect URLs
4. 获取 Client ID

**环境变量：**
```bash
export LINKEDIN_CLIENT_ID="your-client-id"
```

---

## 扩展新平台

### 添加自定义提供者

```python
from google_auth.social_auth import SocialAuthProvider, SocialAuthManager

class TwitterAuthProvider(SocialAuthProvider):
    PROVIDER_NAME = "twitter"
    DISPLAY_NAME = "Twitter"
    ICON_URL = "https://abs.twimg.com/favicons/twitter.ico"
    BUTTON_COLOR = "#000000"

    def verify_token(self, token: str, client_id: str = None) -> dict:
        # 实现 token 验证逻辑
        response = requests.get(
            'https://api.twitter.com/2/users/me',
            headers={'Authorization': f'Bearer {token}'}
        )
        data = response.json()
        return {
            'provider_id': self.PROVIDER_NAME,
            'provider_user_id': str(data['data']['id']),
            'email': '',
            'name': data['data']['name'],
            'picture': '',
            'raw': data
        }

# 注册提供者
SocialAuthManager.register_provider('twitter', TwitterAuthProvider())
```

---

## 项目结构

```
google_auth-lib/
├── google_auth/
│   ├── social_auth.py          # 社交登录核心模块
│   ├── flask_social.py         # Flask 集成
│   └── ...
├── examples/
│   └── social_login_app.py     # 社交登录示例
└── docs/
    ├── SOCIAL_LOGIN_GUIDE.md   # 本文档
    └── ...
```

---

## 常见问题

### Q: 如何只启用 Google 登录？

A: 在配置中只设置 `google.enabled = true`，其他平台设为 `false`。

### Q: 可以动态启用登录方式吗？

A: 可以，通过 `social_auth.enable_provider('github', client_id='...')` 动态启用。

### Q: 前端按钮样式可以自定义吗？

A: 可以，参考 `DEFAULT_SOCIAL_LOGIN_TEMPLATE` 中的 CSS 样式进行修改。

---

