"""Configurações da aplicação carregadas de variáveis de ambiente (.env)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]  # pasta backend/


def _load_dotenv(path: Path) -> None:
    """Carrega um arquivo .env simples (CHAVE=valor) sem dependências externas.

    Variáveis já definidas no ambiente têm prioridade sobre o arquivo.
    """
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


_load_dotenv(BASE_DIR / ".env")


def _bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "sim", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    app_name: str = "Fevira"
    app_version: str = "1.0.0"
    environment: str = field(default_factory=lambda: os.getenv("FEVIRA_ENV", "development"))

    database_url: str = field(
        default_factory=lambda: os.getenv(
            "DATABASE_URL", f"sqlite:///{(BASE_DIR / 'data' / 'fevira.db').as_posix()}"
        )
    )

    # Segurança
    secret_key: str = field(
        default_factory=lambda: os.getenv("SECRET_KEY", "dev-only-troque-esta-chave-em-producao")
    )
    data_encryption_key: str = field(default_factory=lambda: os.getenv("DATA_ENCRYPTION_KEY", ""))
    access_token_minutes: int = field(
        default_factory=lambda: int(os.getenv("ACCESS_TOKEN_MINUTES", "480"))
    )
    card_token_minutes: int = field(default_factory=lambda: int(os.getenv("CARD_TOKEN_MINUTES", "10")))
    login_max_attempts: int = field(default_factory=lambda: int(os.getenv("LOGIN_MAX_ATTEMPTS", "5")))
    login_block_minutes: int = field(default_factory=lambda: int(os.getenv("LOGIN_BLOCK_MINUTES", "5")))

    cors_origins: tuple[str, ...] = field(
        default_factory=lambda: tuple(
            o.strip()
            for o in os.getenv(
                # 5173: Vite em desenvolvimento; http(s)://localhost: aplicativo Android (Capacitor)
                "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173,http://localhost,https://localhost"
            ).split(",")
            if o.strip()
        )
    )

    # Pagamentos (gateway sandbox interno)
    payment_webhook_secret: str = field(
        default_factory=lambda: os.getenv("PAYMENT_WEBHOOK_SECRET", "dev-webhook-secret")
    )
    invoice_due_days: int = 3
    suspension_grace_days: int = 5

    # E-mail (opcional). Sem SMTP configurado, os e-mails são registrados no log.
    smtp_host: str = field(default_factory=lambda: os.getenv("SMTP_HOST", ""))
    smtp_port: int = field(default_factory=lambda: int(os.getenv("SMTP_PORT", "587")))
    smtp_user: str = field(default_factory=lambda: os.getenv("SMTP_USER", ""))
    smtp_password: str = field(default_factory=lambda: os.getenv("SMTP_PASSWORD", ""))
    smtp_from: str = field(default_factory=lambda: os.getenv("SMTP_FROM", "nao-responda@fevira.local"))

    # Rotinas automáticas (lembretes, renovações, inadimplência)
    scheduler_enabled: bool = field(default_factory=lambda: _bool("SCHEDULER_ENABLED", True))
    scheduler_interval_minutes: int = field(
        default_factory=lambda: int(os.getenv("SCHEDULER_INTERVAL_MINUTES", "10"))
    )

    # Frontend compilado servido pelo backend (deploy local em uma única porta)
    frontend_dist: Path = field(
        default_factory=lambda: Path(os.getenv("FRONTEND_DIST", str(BASE_DIR.parent / "frontend" / "dist")))
    )

    timezone: str = "America/Sao_Paulo"


settings = Settings()
