"""
基础使用示例 - 不依赖框架的纯 Python Google OAuth

运行前请设置环境变量：
    export GOOGLE_CLIENT_ID="your-client-id"
    export GOOGLE_CLIENT_SECRET="your-client-secret"
    export GOOGLE_REDIRECT_URI="http://localhost:5000/auth/callback"
"""
import logging
from google_auth import GoogleAuthConfig, GoogleAuthFlow, JsonFileStorage

# 设置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def main():
    # 1. 加载配置
    config = GoogleAuthConfig.from_env()
    logger.info(f"Config loaded for app: {config.app_name}")

    # 2. 初始化存储（可选，默认使用 MemoryStorage）
    storage = JsonFileStorage("./data")

    # 3. 创建 Auth Flow
    auth_flow = GoogleAuthFlow(config, storage)

    # 4. 生成授权 URL
    auth_url, state = auth_flow.get_authorization_url()

    print("\n" + "=" * 60)
    print(f"请访问以下 URL 进行授权：")
    print(f"\n{auth_url}\n")
    print("=" * 60)

    # 5. 用户授权后，Google 会重定向到 redirect_uri 并附带 code 和 state
    # 你需要从回调 URL 中提取这些参数
    code = input("\n请输入回调 URL 中的 code 参数: ")
    returned_state = input("请输入回调 URL 中的 state 参数: ")

    # 6. 用 code 换取用户信息
    try:
        user = auth_flow.get_user_from_code(code, returned_state)

        print("\n" + "=" * 60)
        print("认证成功！用户信息：")
        print(f"  ID: {user.google_id}")
        print(f"  Email: {user.email}")
        print(f"  Name: {user.name}")
        print(f"  Verified: {user.email_verified}")
        print("=" * 60)

        # 7. 下次可以直接用 google_id 查找用户
        saved_user = storage.get_user_by_google_id(user.google_id)
        if saved_user:
            print(f"\n已从存储恢复用户: {saved_user.email}")

    except ValueError as e:
        logger.error(f"认证失败: {e}")


if __name__ == "__main__":
    main()
