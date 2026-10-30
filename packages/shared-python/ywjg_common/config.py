"""共享配置：Settings + 服务参数化工厂。

各服务通过 shim 在 import 期调用 init_settings(app_name="xxx")
注入服务名，业务代码继续使用 get_settings()，无需感知共享包存在。
"""
from __future__ import annotations
import logging
import os
from pathlib import Path
from typing import List, Optional

from pydantic import Field
from pydantic_settings import BaseSettings

logger = logging.getLogger(__name__)

# UACA-015：只有本地开发类环境允许使用兜底 AES 密钥，其余环境（含 staging）缺密钥即拒绝启动
_DEV_ENVS = {"development", "dev", "local", "test"}
# 曾随仓库/模板分发的占位密钥——"众所周知的密钥"等同没有密钥，任何环境都按未配置处理
_PLACEHOLDER_AES_KEYS = {b"your_32_byte_aes_key_here!!!"}
_PLACEHOLDER_KEY_PREFIXES = ("your_", "change_", "changeme", "placeholder", "replace_", "test_", "example_")


def is_placeholder_aes_key(key: str) -> bool:
    """判断密钥是否为仓库/模板里出现过的占位值（UACA-015）。"""
    if not key:
        return False
    lowered = key.lower()
    return key.encode("utf-8") in _PLACEHOLDER_AES_KEYS or any(
        lowered.startswith(p) for p in _PLACEHOLDER_KEY_PREFIXES
    )


def docs_urls(app_env: str) -> dict:
    """CM-026：FastAPI 交互式文档与 OpenAPI 端点的暴露策略（六服务共用）。

    /docs、/redoc、/openapi.json 默认无鉴权，等于向任何能访问端口的人公开
    全部接口、参数与数据结构；本系统为院内业务，非开发类环境（含 staging）
    一律关闭。返回可直接 `**` 展开进 FastAPI(...) 的三个 kwargs。
    """
    enabled = app_env in _DEV_ENVS
    return {
        "docs_url": "/docs" if enabled else None,
        "redoc_url": "/redoc" if enabled else None,
        "openapi_url": "/openapi.json" if enabled else None,
    }


class Settings(BaseSettings):
    # 修复原版 bug：原 app_* 字段无 alias 且 case_sensitive=True，
    # env.conf 的 APP_ENV=production 读不到，生产环境判断永远失效
    app_name: str = Field(default="cooperation-main", alias="APP_NAME")
    app_env: str = Field(default="development", alias="APP_ENV")
    app_debug: bool = Field(default=False, alias="APP_DEBUG")

    db_host: str = Field(default="127.0.0.1", alias="DB_HOST")
    db_port: int = Field(default=3306, alias="DB_PORT")
    # 服务默认库：由各服务 shim 显式指定（create_database("quota")），env 仅作兜底
    db_name: str = Field(default="public", alias="DB_NAME")
    db_user: str = Field(default="med_admin", alias="DB_USER")
    db_password: str = Field(default="", alias="DB_PASSWORD")
    # 本地开发/CI 可指向 mysql 客户端选项文件（[client] user/password），
    # 设置后账号密码从该文件读取，不走环境变量、不进仓库
    db_defaults_file: str = Field(default="", alias="DB_DEFAULTS_FILE")
    # 迁移 Runner 启动前确保存在的域库（MySQL 无 schema，一域一库）
    db_domains: List[str] = Field(
        default=["public", "admin", "quota", "drg", "datafront"], alias="DB_DOMAINS"
    )
    db_pool_recycle: int = Field(default=3600, alias="DB_POOL_RECYCLE")
    # SHR-006：池 acquire 超时（秒）——连接耗尽/泄漏时报错自愈而非请求永久挂起
    db_acquire_timeout: int = Field(default=10, alias="DB_ACQUIRE_TIMEOUT")

    # SHR-005：Redis 未启用时的本地降级存储文件（跨进程/多 worker 共享）
    # 空值兜底为系统临时目录下的 ywjg-local-key-store.json（同机多进程可见；
    # 跨机部署仍必须启用 Redis，否则刷新白名单语义不成立）
    local_key_store: str = Field(default="", alias="LOCAL_KEY_STORE")

    redis_host: str = Field(default="redis", alias="REDIS_HOST")
    redis_port: int = Field(default=6379, alias="REDIS_PORT")
    redis_password: str = Field(default="", alias="REDIS_PASSWORD")
    redis_enabled: bool = Field(default=False, alias="REDIS_ENABLED")

    jwt_algorithm: str = Field(default="RS256", alias="JWT_ALGORITHM")
    jwt_access_expire_minutes: int = Field(default=30, alias="JWT_ACCESS_EXPIRE_MINUTES")
    jwt_refresh_expire_days: int = Field(default=7, alias="JWT_REFRESH_EXPIRE_DAYS")
    jwt_issuer: str = Field(default="medical-supervision", alias="JWT_ISSUER")

    encryption_key: str = Field(default="", alias="ENCRYPTION_KEY")
    # UACA-015：密钥可不落环境变量（易被 ps/CI 日志带出），改指向 gitignore 的文件
    encryption_key_file: str = Field(default="", alias="ENCRYPTION_KEY_FILE")

    # JWT 密钥路径：优先环境变量（start-dev.sh / Docker 均注入），经 pydantic-settings
    # 的 env_file 同样可读（SHR-016：原 default_factory=os.getenv 在 env_file 场景永远
    # 读不到 env.conf 的值，路径被静默忽略回退 cwd/secrets/）；两者都缺失时兜底
    # 工作目录下 secrets/（服务 cwd = backend/，与原 src/../secrets 等价）
    jwt_private_key_path: str = Field(
        default="", alias="JWT_PRIVATE_KEY_PATH"
    )
    jwt_public_key_path: str = Field(
        default="", alias="JWT_PUBLIC_KEY_PATH"
    )

    @property
    def jwt_signing_key(self) -> str:
        # 未配置任何路径时保留原兜底：服务 cwd 下 secrets/
        path = self.jwt_private_key_path or os.path.join(os.getcwd(), "secrets", "jwt-private.pem")
        with open(path, "r") as f:
            return f.read()

    @property
    def jwt_verify_key(self) -> str:
        path = self.jwt_public_key_path or os.path.join(os.getcwd(), "secrets", "jwt-public.pem")
        with open(path, "r") as f:
            return f.read()

    @property
    def effective_encryption_key(self) -> str:
        """ENCRYPTION_KEY 优先，否则读取 ENCRYPTION_KEY_FILE 指向的文件。

        密钥文件走 .gitignore（与 JWT 私钥同目录），避免密钥随 env.conf 入库。
        """
        key = (self.encryption_key or "").strip()
        if key:
            return key
        path = (self.encryption_key_file or "").strip()
        if not path:
            return ""
        try:
            return Path(path).read_text(encoding="utf-8").strip()
        except OSError as exc:
            raise RuntimeError(f"ENCRYPTION_KEY_FILE 不可读: {path}（{exc}）") from exc

    @property
    def aes_key_bytes(self) -> bytes:
        # SHR-014：按 UTF-8 字节计长（原按字符数校验，多字节密钥 32 字符=96 字节
        # 会在首次加密时抛 ValueError）；超长不再静默截断（截断会让密钥轮换后
        # 旧密文全部不可解密且无告警）；过短时仅本地开发兜底补 0（兼容已存的密文）
        key = self.effective_encryption_key
        key_bytes = key.encode("utf-8")
        if is_placeholder_aes_key(key):
            # UACA-015：仓库里的占位值是"众所周知的密钥"，等同没有密钥——
            # 任何环境都不得静默接受，一律按未配置处理
            key_bytes = b""
        if len(key_bytes) < 32:
            if self.app_env not in _DEV_ENVS:
                raise RuntimeError(
                    f"ENCRYPTION_KEY 缺失或不足 32 字节（当前 APP_ENV={self.app_env}）。"
                    "仅 development/local/test 允许使用兜底密钥；请注入随机 32 字节密钥"
                    "（ENCRYPTION_KEY 或指向密钥文件的 ENCRYPTION_KEY_FILE）"
                )
            logger.critical(
                "ENCRYPTION_KEY 缺失/过短/为仓库占位值：本地开发使用不安全的兜底密钥，"
                "手机号/身份证密文可被任何拿到仓库的人解密。请执行 start-dev.sh "
                "生成 .secrets.local/aes-key（或设置 ENCRYPTION_KEY 为随机 32 字节）"
            )
            key_bytes = key_bytes.ljust(32, b"0")
        elif len(key_bytes) > 32:
            raise RuntimeError(
                f"ENCRYPTION_KEY must be exactly 32 bytes, got {len(key_bytes)} "
                "(UTF-8). 多字节字符请注意按字节计；过长密钥请改用恰好 32 字节"
            )
        return key_bytes

    cors_origin_list: List[str] = Field(
        default=[
            "http://localhost:3001",
            "http://localhost:3002",
            "http://localhost:3003",
            "http://localhost:3004",
            "http://localhost:3005",
            "http://localhost:3006",
            # SHR-019：data-front 前端端口，缺失时跨域预检直接被拒
            "http://localhost:3007",
        ],
        alias="CORS_ORIGINS",
    )
    login_max_fail: int = Field(default=5, alias="LOGIN_MAX_FAIL")
    login_lock_minutes: int = Field(default=15, alias="LOGIN_LOCK_MINUTES")
    log_level: str = Field(default="info", alias="LOG_LEVEL")
    # 受信反向代理网段（逗号分隔 CIDR/IP，如 "127.0.0.1/32,10.0.0.0/8"）。
    # 仅当直连对端落在这些网段时才采信 X-Forwarded-For（审计 IP 防伪造，
    # 见 ywjg_common.audit_context）。默认空 = 任何 XFF 都不信，用 socket 对端地址。
    # 用 str 而非 List[str]：pydantic-settings 对复杂类型的环境变量源强制 JSON 解析，
    # 逗号分隔写法会直接报错
    trusted_proxy_cidrs: str = Field(default="", alias="TRUSTED_PROXY_CIDRS")

    # data-front 调度器参数（DF-008/DF-023；同 login_max_fail 的先例：仅一个服务消费的
    # 服务级旋钮也统一放这里，保证配置只有 Settings 一个入口）
    # 同步锁租约时长（秒）：到期由心跳续租。写死 1 小时时进程崩溃后
    # 该任务最长空转 1 小时，故默认压到 15 分钟并配合 ttl/3 续租
    df_sync_lock_ttl: int = Field(default=900, alias="DF_SYNC_LOCK_TTL")
    # 单实例内并发执行上限（超出则排队等信号量）
    df_sync_max_concurrent: int = Field(default=3, alias="DF_SYNC_MAX_CONCURRENT")
    # overlap_policy=queue 时等待上一批放锁的上限（秒）；超时落 skipped 批次
    # 0 = 不等待，等价 skip 策略
    df_sync_queue_wait: int = Field(default=300, alias="DF_SYNC_QUEUE_WAIT")

    model_config = {
        # 依次查找：服务 cwd（backend/）下的 env.conf，向上三级到仓库根 env.conf。
        # pydantic-settings 列表后者覆盖前者；环境变量优先级始终最高（Docker 部署走环境变量）
        "env_file": ("env.conf", "../../../env.conf"),
        "env_file_encoding": "utf-8",
        "case_sensitive": True,
        "extra": "ignore",
        # 允许工厂按字段名传参（init_settings(app_name=...) 显式覆盖优先级最高）
        "populate_by_name": True,
    }


_settings: Optional[Settings] = None


def init_settings(app_name: Optional[str] = None, **overrides) -> Settings:
    """初始化全局配置单例（幂等：仅首次调用生效）。

    各服务 shim 在模块顶层调用，注入服务专属 app_name 等差异项。
    """
    global _settings
    if _settings is None:
        kwargs: dict = {}
        if app_name:
            kwargs["app_name"] = app_name
        kwargs.update(overrides)
        _settings = Settings(**kwargs)
    return _settings


def get_settings() -> Settings:
    """获取全局配置单例（未初始化时以默认值创建，兼容旧行为）。"""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings


def validate_security_prerequisites(settings: Optional[Settings] = None) -> None:
    """启动期安全前置条件校验（fail-fast，审核 S4；各服务 main.py lifespan 迁移执行前调用）。

    production 环境任一前置不满足即 RuntimeError 拒绝启动（宁可不起，不带病运行）：
    - ENCRYPTION_KEY 非 32 字节（UTF-8）——PII 字段 AES-256-GCM 加密形同虚设或不可解密；
    - REDIS_ENABLED=false——多实例/多 worker 下 refresh 白名单与登出黑名单跨进程不一致，
      令牌吊销语义失效（规范 §0.2 注）；
    - JWT 私钥/公钥不可读——避免首个登录请求才炸。

    development 环境仅 warning 不阻断（本地调试允许降级运行）。

    Args:
        settings: 待校验的配置单例，缺省取 get_settings()。

    Raises:
        RuntimeError: production 环境安全前置条件不满足。
    """
    s = settings or get_settings()
    is_production = s.app_env == "production"

    def _fail_or_warn(message: str) -> None:
        if is_production:
            raise RuntimeError(message)
        logger.warning("[S4 fail-fast 跳过] %s（当前为 development，仅告警不阻断）", message)

    # 1. ENCRYPTION_KEY 必须恰好 32 字节（UTF-8 字节计，与 aes_key_bytes 口径一致）
    key_len = len((s.encryption_key or "").encode("utf-8"))
    if key_len != 32:
        _fail_or_warn(
            f"ENCRYPTION_KEY 必须恰好 32 字节（当前 {key_len} 字节）。"
            "修复方式：openssl rand -base64 32 生成随机密钥填入 env.conf 的 ENCRYPTION_KEY"
            "（生产多实例必须一致，否则相互不可解密）；存量密文需制定 key_version 轮换方案"
        )

    # 2. production 必须启用 Redis（refresh 白名单/登出黑名单的跨进程语义）
    if not s.redis_enabled:
        _fail_or_warn(
            "production 环境必须 REDIS_ENABLED=true：关闭后 refresh token 白名单与登出黑名单"
            "降级为同机文件存储，多实例/多 worker 下令牌吊销语义失效（规范 §0.2 注）。"
            "修复方式：env.conf 置 REDIS_ENABLED=true 并确认 REDIS_HOST/REDIS_PASSWORD"
        )

    # 3. JWT 私钥/公钥可读性预检（避免首个登录请求才报错）
    try:
        _ = s.jwt_signing_key
        _ = s.jwt_verify_key
    except OSError as exc:
        if is_production:
            raise RuntimeError(
                f"JWT 密钥不可读，服务拒绝启动：{exc}。"
                "修复方式：确认 JWT_PRIVATE_KEY_PATH / JWT_PUBLIC_KEY_PATH 指向挂载到"
                " /app/secrets/ 的密钥文件（docker-compose volumes）且文件权限可读"
            ) from exc
        logger.warning(
            "[S4 fail-fast 跳过] JWT 密钥不可读：%s（当前为 development，仅告警不阻断）", exc
        )
    if not is_production:
        return
    logger.info("[S4] 安全前置条件校验通过（production）")
