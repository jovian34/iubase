import os
import pathlib
from datetime import date

from dotenv import load_dotenv

load_dotenv()
today = date.today()

BASE_DIR = pathlib.Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY")

DEBUG = bool(int(os.environ.get("DEVELOP")))

ALLOWED_HOSTS = [
    "localhost",
    "iubase.com",
    "apps.iubase.com",
    "159.203.11.18",
]
if bool(int(os.environ.get("DEVELOP"))):
    ALLOWED_HOSTS = [
        "localhost",
        "127.0.0.1",
        "iubase.com",
    ]

INSTALLED_APPS = [
    "django_project",
    "index",
    "live_game_blog",
    "player_tracking",
    "accounts",
    "conference",
    "news",
    "storages",
    "django.contrib.postgres",
    "modelcluster",
    "taggit",
    "wagtail.contrib.forms",
    "wagtail.contrib.redirects",
    "wagtail.embeds",
    "wagtail.sites",
    "wagtail.users",
    "wagtail.snippets",
    "wagtail.documents",
    "wagtail.images",
    "wagtail.search",
    "wagtail.admin",
    "wagtail",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "django.contrib.sites",
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "allauth.socialaccount.providers.google",
]

MIDDLEWARE = [
    "django_project.middleware.RedirectLegacyAppsHostMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "allauth.account.middleware.AccountMiddleware",
    "wagtail.contrib.redirects.middleware.RedirectMiddleware",
]

ROOT_URLCONF = "django_project.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "django_project/templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "django_project.context_processors.site_metadata",
            ],
        },
    },
]

WSGI_APPLICATION = "django_project.wsgi.application"

WAGTAIL_SITE_NAME = "IUBase"
WAGTAILADMIN_BASE_URL = "https://iubase.com"
WAGTAILEMBEDS_FINDERS = [
    {"class": "news.embed_finders.FlickrShortUrlFinder"},
    {"class": "wagtail.embeds.finders.oembed"},
]

SPACES_REGION = os.environ.get("SPACES_REGION", "tor1")
SPACES_BUCKET_NAME = os.environ.get("SPACES_BUCKET_NAME", "adrastea")
SPACES_CDN_DOMAIN = os.environ.get(
    "SPACES_CDN_DOMAIN",
    f"{SPACES_BUCKET_NAME}.{SPACES_REGION}.cdn.digitaloceanspaces.com",
)
MEDIA_URL = f"https://{SPACES_CDN_DOMAIN}/media/"
STORAGES = {
    "default": {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "access_key": os.environ.get("SPACES_ACCESS_KEY_ID"),
            "secret_key": os.environ.get("SPACES_SECRET_ACCESS_KEY"),
            "bucket_name": SPACES_BUCKET_NAME,
            "region_name": SPACES_REGION,
            "endpoint_url": f"https://{SPACES_REGION}.digitaloceanspaces.com",
            "custom_domain": SPACES_CDN_DOMAIN,
            "location": "media",
            "querystring_auth": False,
            "file_overwrite": False,
            "default_acl": "public-read",
        },
    },
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
}

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": "iubase",
        "USER": "iubase",
        "PASSWORD": os.environ.get("DB_PASSWORD"),
        "HOST": "localhost",
        "PORT": "5432",
    }
}

log_level = "WARNING"
if DEBUG:
    log_level = "DEBUG"

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "{levelname} {asctime} {module} {process:d} {thread:d} {message}",
            "style": "{",
        },
        "simple": {
            "format": "{levelname} {message}",
            "style": "{",
        },
    },
    "handlers": {
        "file": {
            "level": log_level,
            "class": "logging.FileHandler",
            "filename": f"{BASE_DIR}/logs/{today.year}_{today.strftime('%m')}_logging.log",
            "formatter": "verbose",
        },
    },
    "loggers": {
        "django": {
            "handlers": ["file"],
            "level": log_level,
            "propagate": True,
        },
    },
}

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]


# django-allauth config
SITE_ID = 1

LOGIN_REDIRECT_URL = "index"

LOGIN_URL = "/accounts/google/login/"
WAGTAILADMIN_LOGIN_URL = LOGIN_URL

ACCOUNT_LOGOUT_REDIRECT = "index"

ACCOUNT_SESSION_REMEMBER = True

ACCOUNT_LOGIN_METHODS = {"email"}
ACCOUNT_SIGNUP_FIELDS = ["email*", "password1*", "password2*"]
ACCOUNT_EMAIL_VERIFICATION = "none"

AUTHENTICATION_BACKENDS = (
    "django.contrib.auth.backends.ModelBackend",
    "allauth.account.auth_backends.AuthenticationBackend",
)

MAILERS = {
    "default": {
        "BACKEND": "django.core.mail.backends.smtp.EmailBackend",
        "OPTIONS": {
            "host": "smtppro.zoho.com",
            "use_tls": True,
            # port is not needed: it defaults to 587 with use_tls True.
            "username": os.environ.get("EMAIL_HOST_USER"),
            "password": os.environ.get("EMAIL_HOST_PASSWORD"),
        },
    },
}

SOCIALACCOUNT_ONLY = True
SOCIALACCOUNT_PROVIDERS = {
    "google": {
        "EMAIL_AUTHENTICATION": True,
        "APPS": [
            {
                "client_id": os.environ.get("GOOGLE_CLIENT_ID"),
                "secret": os.environ.get("GOOGLE_CLIENT_SECRET"),
                "key": "",
                "settings": {
                    # You can fine tune these settings per app:
                    "scope": [
                        "profile",
                        "email",
                    ],
                    "auth_params": {
                        "access_type": "online",
                    },
                },
            },
        ],
    }
}


LANGUAGE_CODE = "en-us"

TIME_ZONE = "America/Indiana/Indianapolis"

USE_I18N = True

USE_TZ = True

STATIC_URL = "static/"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_USER_MODEL = "accounts.CustomUser"

CSRF_COOKIE_SECURE = True

SECURE_HSTS_SECONDS = 9999

SECURE_HSTS_INCLUDE_SUBDOMAINS = True

SECURE_HSTS_PRELOAD = True

SESSION_COOKIE_SECURE = True

STATIC_ROOT = "/var/www/iubase/static/"

SECURE_SSL_REDIRECT = True

if bool(int(os.environ.get("DEVELOP"))):
    SECURE_SSL_REDIRECT = False


def get_version():
    file_path = BASE_DIR / "pyproject.toml"
    try:
        with file_path.open("r", encoding="utf-8") as file:
            for line in file:
                if line.strip().startswith("version ="):
                    return line.split("=")[1].strip().strip('"')
        return "Version not found"
    except FileNotFoundError:
        return "pyproject.toml not found"
    except Exception as e:
        return f"Error reading pyproject.toml: {e}"


project_version = get_version()
os.environ.setdefault("PROJECT_VERSION", project_version)
print(f"Project version: {os.environ.get('PROJECT_VERSION')}")
