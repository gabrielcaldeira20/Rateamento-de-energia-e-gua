"""Configurações do Sistema de Gestão Financeira — Associação Alfa Serra Velha.

Tudo que muda entre desenvolvimento e produção vem de variáveis de ambiente.
Sem DATABASE_URL, o projeto usa SQLite (apenas para desenvolvimento local).
"""
import os
from datetime import timedelta
from pathlib import Path

import dj_database_url

BASE_DIR = Path(__file__).resolve().parent.parent


def env_bool(nome, padrao=False):
    valor = os.environ.get(nome)
    if valor is None:
        return padrao
    return valor.strip().lower() in {"1", "true", "yes", "sim", "on"}


def env_list(nome, padrao=""):
    return [item.strip() for item in os.environ.get(nome, padrao).split(",") if item.strip()]


DEBUG = env_bool("DEBUG", False)
SECRET_KEY = os.environ.get("SECRET_KEY", "")
if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = "dev-inseguro-nao-use-em-producao"
    else:
        raise RuntimeError("Defina a variável de ambiente SECRET_KEY (ou DEBUG=True em desenvolvimento).")

ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "axes",
    "core",
    "associados",
    "energia",
    "cobrancas",
    "despesas",
    "relatorios",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    # Páginas de quem está logado não ficam guardadas no navegador (Cache-Control: no-store).
    "core.middleware.SemCacheParaLogadoMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # Fica por último, como pede a documentação do django-axes.
    "axes.middleware.AxesMiddleware",
]

# O AxesStandaloneBackend vem primeiro: ele recusa o login de quem está bloqueado
# antes de a senha ser conferida. Vale para /login/ e para /admin/.
AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesStandaloneBackend",
    "django.contrib.auth.backends.ModelBackend",
]

# Limite de tentativas de login (django-axes).
# 5 senhas erradas para o mesmo usuário vindas do mesmo IP bloqueiam esse par por 15 minutos.
# O bloqueio é pelo par, e não só pelo usuário, para que alguém de fora não consiga
# trancar o tesoureiro errando a senha de propósito.
AXES_FAILURE_LIMIT = 5
AXES_COOLOFF_TIME = timedelta(minutes=15)
AXES_LOCKOUT_PARAMETERS = [["username", "ip_address"]]
AXES_RESET_ON_SUCCESS = True
# Os 15 minutos contam a partir da 5ª falha. Sem isto (padrão do django-axes 9), cada nova
# tentativa durante o bloqueio, mesmo com a senha certa, recomeçaria a contagem.
AXES_RESET_COOL_OFF_ON_FAILURE_DURING_LOCKOUT = False
AXES_LOCKOUT_TEMPLATE = "registration/bloqueado.html"
# Atrás do Caddy, REMOTE_ADDR é sempre o IP do contêiner do Caddy; o IP real vem no X-Forwarded-For.
AXES_CLIENT_IP_CALLABLE = "core.seguranca.ip_do_cliente"

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.menu",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": dj_database_url.config(
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
        conn_max_age=600,
        # SSL só no PostgreSQL de produção; o SQLite local não aceita sslmode.
        # No VPS o banco fica na rede interna do Docker, sem SSL: lá DATABASE_SSL_REQUIRE=False.
        ssl_require=env_bool("DATABASE_SSL_REQUIRE", not DEBUG and bool(os.environ.get("DATABASE_URL"))),
    )
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    # Vale para criação e troca de senha. Não é conferido no login: uma senha antiga mais
    # curta continua entrando até o usuário trocá-la.
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Sao_Paulo"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": (
            "django.contrib.staticfiles.storage.StaticFilesStorage"
            if DEBUG
            else "whitenoise.storage.CompressedManifestStaticFilesStorage"
        )
    },
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "core:painel"
LOGOUT_REDIRECT_URL = "login"

# Quem usa o sistema: contas com is_staff (o tesoureiro é superusuário, então já tem).
# Para dar acesso por grupo no futuro, coloque aqui o nome de um grupo do Django
# (ex.: "Tesouraria") e crie o grupo pelo admin. Vazio = só is_staff. Ver core/permissoes.py.
TESOURARIA_GRUPO = None

SESSION_COOKIE_HTTPONLY = True
# A sessão acaba depois de 8 horas sem uso. Como ela é renovada a cada requisição
# (SESSION_SAVE_EVERY_REQUEST), quem está trabalhando não é deslogado no meio do expediente.
# O cookie também some quando o navegador é fechado.
SESSION_COOKIE_AGE = 8 * 60 * 60
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_SAVE_EVERY_REQUEST = True
if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", True)
    SECURE_HSTS_SECONDS = int(os.environ.get("SECURE_HSTS_SECONDS", "0"))
    SECURE_CONTENT_TYPE_NOSNIFF = True

# Logs sem dados pessoais: só erros do Django no console.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "WARNING"},
}
