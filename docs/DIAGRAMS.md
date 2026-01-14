# Google OAuth 架构图和流程图

本文档包含使用 Mermaid 渲染的架构图和流程图，可以在支持 Mermaid 的 Markdown 编辑器（如 GitHub、VS Code、Obsidian）中查看。

## 目录

1. [系统架构图](#系统架构图)
2. [前端 + 后端架构](#前端--后端架构)
3. [登录流程图](#登录流程图)
4. [完整时序图](#完整时序图)
5. [错误处理流程](#错误处理流程)
6. [数据模型](#数据模型)

---

## 系统架构图

```mermaid
graph TB
    subgraph "客户端层"
        A[用户浏览器]
    end

    subgraph "前端层"
        B[Web 应用]
        C[GIS JavaScript SDK]
    end

    subgraph "后端层"
        D[Flask 应用]
        E[验证模块]
        F[Session 管理]
    end

    subgraph "Google 服务"
        G[OAuth 2.0]
        H[用户信息 API]
    end

    subgraph "存储层"
        I[(用户数据)]
    end

    A --> B
    B --> C
    C -->|弹出窗口| G
    G -->|JWT Token| C
    C -->|POST /verify| D
    D --> E
    E -->|验证| H
    E --> F
    D --> I

    style A fill:#e1f5fe
    style B fill:#fff3e0
    style D fill:#f3e5f5
    style G fill:#e8f5e9
    style I fill:#fce4ec
```

---

## 前端 + 后端架构

```mermaid
graph LR
    subgraph "前端 (Browser)"
        A[HTML 页面]
        B[GIS 按钮]
        C[回调函数]
    end

    subgraph "后端 (Server)"
        D[/verify 接口]
        E[JWT 验证]
        F[Session 存储]
    end

    subgraph "外部服务"
        G[Google Accounts]
    end

    A --> B
    B -->|点击| G
    G -->|Credential| C
    C -->|AJAX POST| D
    D --> E
    E --> F
    F -->|成功响应| C
    C -->|刷新页面| A

    style A fill:#bbdefb
    style D fill:#c8e6c9
    style G fill:#ffccbc
```

---

## 登录流程图

```mermaid
flowchart TD
    Start([用户访问首页]) --> Check{已登录?}
    Check -->|是| ShowUser[显示用户信息]
    Check -->|否| ShowButton[显示登录按钮]

    ShowButton --> Click[用户点击按钮]
    Click --> Popup[弹出 Google 登录窗]

    Popup --> Auth{用户授权}
    Auth -->|同意| GetToken[获取 JWT Token]
    Auth -->|拒绝| ShowButton

    GetToken --> Callback[GIS 调用回调]
    Callback --> SendVerify[AJAX 发送到后端]

    SendVerify --> Verify{后端验证}
    Verify -->|成功| SaveSession[保存 Session]
    Verify -->|失败| ShowError[显示错误]

    SaveSession --> Refresh[刷新页面]
    Refresh --> ShowUser

    ShowError --> ShowButton

    style Start fill:#c8e6c9
    style ShowUser fill:#bbdefb
    style ShowError fill:#ffcdd2
```

---

## 完整时序图

```mermaid
sequenceDiagram
    participant U as 用户浏览器
    participant F as 前端应用
    participant GIS as GIS SDK
    participant G as Google 服务器
    participant B as 后端 API

    U->>F: 1. 访问首页
    F->>GIS: 2. 加载 SDK
    GIS-->>F: 3. SDK 就绪
    F->>U: 4. 渲染登录按钮

    U->>GIS: 5. 点击登录按钮
    GIS->>G: 6. 打开登录弹窗

    Note over G: 用户确认授权

    G-->>GIS: 7. 返回 JWT Credential
    GIS->>F: 8. 调用 callback(credential)

    F->>B: 9. POST /auth/google/verify
    Note over F,B: Body: {credential: "xxx"}

    B->>G: 10. 验证 JWT 签名
    G-->>B: 11. 验证通过

    B->>B: 12. 保存用户到 Session

    B-->>F: 13. {success: true, user: {...}}
    F->>U: 14. 刷新页面
    B->>U: 15. 显示用户信息
```

---

## 错误处理流程

```mermaid
flowchart TD
    Start([收到登录请求]) --> HasToken{有 Credential?}

    HasToken -->|否| Err1[返回 400: Missing credential]
    HasToken -->|是| Decode[解码 JWT]

    Decode --> ValidFormat{格式正确?}
    ValidFormat -->|否| Err2[返回 400: Invalid format]
    ValidFormat -->|是| CheckIssuer{Issuer 正确?}

    CheckIssuer -->|否| Err3[返回 400: Invalid issuer]
    CheckIssuer -->|是| CheckAud{Audience 匹配?}

    CheckAud -->|否| Err4[返回 400: Invalid audience]
    CheckAud -->|是| CheckExp{Token 过期?}

    CheckExp -->|是| Err5[返回 400: Credential expired]
    CheckExp -->|否| HasEmail{包含 Email?}

    HasEmail -->|否| Err6[返回 400: Missing email]
    HasEmail -->|是| SaveUser[保存用户信息]

    SaveUser --> Success[返回 200: {success: true}]

    style Start fill:#e1f5fe
    style Success fill:#c8e6c9
    style Err1 fill:#ffcdd2
    style Err2 fill:#ffcdd2
    style Err3 fill:#ffcdd2
    style Err4 fill:#ffcdd2
    style Err5 fill:#ffcdd2
    style Err6 fill:#ffcdd2
```

---

## 数据模型

### 用户信息结构

```mermaid
classDiagram
    class GoogleUser {
        +String google_id
        +String email
        +String name
        +String given_name
        +String family_name
        +String picture
        +Boolean email_verified
        +String access_token
        +String refresh_token
        +DateTime token_expires_at
        +DateTime created_at
        +DateTime updated_at
        +DateTime last_login_at
        +String local_user_id
        +to_dict() Dict
        +from_dict(data) GoogleUser
    }
```

### JWT Token 结构

```mermaid
graph TB
    subgraph "JWT 格式"
        A[Header] --> B[Payload]
        B --> C[Signature]
    end

    subgraph "Header 内容"
        A1[alg: RS256]
        A2[kid: 密钥ID]
        A3[typ: JWT]
    end

    subgraph "Payload 内容"
        B1[iss: 发行者]
        B2[aud: 客户端ID]
        B3[sub: 用户Google ID]
        B4[email: 邮箱]
        B5[name: 姓名]
        B6[picture: 头像]
        B7[exp: 过期时间]
        B8[iat: 签发时间]
    end

    A --> A1 & A2 & A3
    B --> B1 & B2 & B3 & B4 & B5 & B6 & B7 & B8

    style A fill:#fff3e0
    style B fill:#e3f2fd
    style C fill:#e8f5e9
```

### 存储结构

```mermaid
erDiagram
    USERS ||--o| SESSIONS : "has"
    USERS ||--o| USER_LINKS : "links to"

    USERS {
        string google_id PK
        string email
        string name
        string picture
        string access_token
        datetime last_login_at
    }

    SESSIONS {
        string session_id PK
        string user_id FK
        json user_data
        datetime expires_at
    }

    USER_LINKS {
        string google_id FK
        string local_user_id
        datetime linked_at
    }
```

---

## 配置检查清单

```mermaid
flowchart TD
    Start([开始部署]) --> GCP[创建 GCP 项目]
    GCP --> OAuth[配置 OAuth 同意屏幕]
    OAuth --> Client[创建 OAuth 客户端]

    Client --> Config1[配置 JS Origins]
    Client --> Config2[配置 Redirect URIs]

    Config1 --> Check1{包含正确域名?}
    Check1 -->|否| Fix1[添加域名]
    Fix1 --> Check1

    Check1 -->|是| Config2
    Config2 --> Check2{包含正确路径?}
    Check2 -->|否| Fix2[添加路径]
    Fix2 --> Check2

    Check2 -->|是| GetID[获取 Client ID & Secret]
    GetID --> Env[设置环境变量]
    Env --> Deploy[部署应用]
    Deploy --> Test[测试登录]
    Test --> Success([部署完成])

    style Start fill:#e1f5fe
    style Success fill:#c8e6c9
    style Check1 fill:#fff9c4
    style Check2 fill:#fff9c4
```

---

## 故障排查决策树

```mermaid
flowchart TD
    Start([登录失败]) --> ErrorType{错误类型?}

    ErrorType -->|Origin not allowed| Step1[检查 Authorized JavaScript Origins]
    ErrorType -->|redirect_uri_mismatch| Step2[检查 Authorized Redirect URIs]
    ErrorType -->|State 验证失败| Step3[检查 Cookie 域名]
    ErrorType -->|网络超时| Step4[检查代理配置]
    ErrorType -->|405 Method| Step5[检查路由方法]
    ErrorType -->|参数不完整| Step6[检查模式配置]

    Step1 --> Fix1[添加当前域名到 Origins]
    Step2 --> Fix2[确保 URI 完全匹配]
    Step3 --> Fix3[使用 localhost 而非 IP]
    Step4 --> Fix4[配置 HTTP_PROXY]
    Step5 --> Fix5[添加 methods=['GET','POST']]
    Step6 --> Fix6[使用 popup 模式]

    Fix1 --> Retest[重新测试]
    Fix2 --> Retest
    Fix3 --> Retest
    Fix4 --> Retest
    Fix5 --> Retest
    Fix6 --> Retest

    Retest --> Success([问题解决])

    style Start fill:#ffcdd2
    style Success fill:#c8e6c9
    style Step1 fill:#fff9c4
    style Step2 fill:#fff9c4
    style Step3 fill:#fff9c4
    style Step4 fill:#fff9c4
    style Step5 fill:#fff9c4
    style Step6 fill:#fff9c4
```

---

*本文档使用 Mermaid 语法，在支持的编辑器中可渲染为可视化图表*
