"""Языковая модель, подключённая к порталу: провайдер, адрес, ключ, имя модели.

Провайдеров три, и у каждого свой разговор:

- **OpenAI-совместимый** — так отдают модели OpenAI, облачные сервисы
  (DeepSeek, Mistral) и всё, что разворачивают у себя (vLLM, Ollama,
  llama.cpp). Своя библиотека под каждого не нужна.
- **Anthropic** — Messages API, ключ в заголовке `x-api-key`.
- **GigaChat** — ключ авторизации меняется на токен доступа на 30 минут,
  сертификаты выписаны НУЦ Минцифры.

Библиотек провайдеров не ставим: на каждого хватает httpx и сотни строк,
а портал работает и без них (`AGENTS.md`, «Без новых зависимостей»).

Хранится как адрес судьи — в служебной таблице, а не в окружении:
подключить модель или сменить её можно без перезапуска портала.
Окружение (`LLM_URL`, `LLM_TOKEN`, `LLM_MODEL`, `LLM_PROVIDER`) — запасной
вариант для стенда, где модель стоит постоянно.
"""

from __future__ import annotations

import asyncio
import hashlib
import ssl
import time
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import certifi
import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.i18n import mark as N_
from app.models import utcnow
from app.services.catalog import get_state, set_state

URL_KEY = "llm_url"
TOKEN_KEY = "llm_token"
MODEL_KEY = "llm_model"
PROVIDER_KEY = "llm_provider"
SCOPE_KEY = "llm_scope"
STATUS_KEY = "llm_status"
CHECKED_KEY = "llm_checked_at"

OPENAI = "openai"
ANTHROPIC = "anthropic"
GIGACHAT = "gigachat"

ANTHROPIC_VERSION = "2023-06-01"
GIGACHAT_OAUTH_URL = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
CA_FILE = "russian_trusted_ca.pem"
GIGACHAT_SCOPES = ("GIGACHAT_API_PERS", "GIGACHAT_API_B2B", "GIGACHAT_API_CORP")


@dataclass(frozen=True, slots=True)
class Preset:
    key: str
    title: str
    url: str
    # Подсказка в поле «Модель», а не значение по умолчанию: модель
    # преподаватель выбирает сам, от неё зависят цена и лимиты.
    model: str
    hint: str


PRESETS: dict[str, Preset] = {
    GIGACHAT: Preset(
        GIGACHAT, "GigaChat", "https://api.giga.chat/v1", "GigaChat-2",
        N_("Сбер. Физлицам — бесплатные токены на developers.sber.ru; ключ — "
           "«Ключ авторизации» из личного кабинета."),
    ),
    ANTHROPIC: Preset(
        ANTHROPIC, "Anthropic", "https://api.anthropic.com/v1", "claude-opus-5-5",
        N_("Claude. Ключ — на platform.claude.com, оплата по токенам."),
    ),
    OPENAI: Preset(
        OPENAI, "OpenAI", "https://api.openai.com/v1", "gpt-5-mini",
        N_("OpenAI и любой сервер с тем же API: DeepSeek, Qwen и Mistral "
           "через vLLM или Ollama."),
    ),
}


class ModelUnavailable(RuntimeError):
    """Модель не настроена или не отвечает."""


@dataclass(frozen=True, slots=True)
class Config:
    url: str = ""
    token: str = ""
    model: str = ""
    provider: str = OPENAI
    # Только у GigaChat: какой доступ просим при обмене ключа на токен.
    scope: str = ""

    @property
    def ready(self) -> bool:
        return bool(self.url and self.model)

    @property
    def preset(self) -> Preset:
        return PRESETS.get(self.provider, PRESETS[OPENAI])

    @property
    def base(self) -> str:
        return self.url.rstrip("/")


def _provider(raw: str) -> str:
    return raw if raw in PRESETS else OPENAI


async def config(session: AsyncSession) -> Config:
    """Записанное в базе главнее окружения — в том числе пустое: так «Отключить»
    выключает модель и там, где она задана в .env."""

    async def pick(key: str, fallback: str) -> str:
        stored = await get_state(session, key)
        return (fallback if stored is None else stored).strip()

    provider = _provider(await pick(PROVIDER_KEY, settings.llm_provider))
    scope = await pick(SCOPE_KEY, "")
    return Config(
        url=await pick(URL_KEY, settings.llm_url),
        token=await pick(TOKEN_KEY, settings.llm_token),
        model=await pick(MODEL_KEY, settings.llm_model),
        provider=provider,
        scope=(scope or GIGACHAT_SCOPES[0]) if provider == GIGACHAT else "",
    )


async def connect(
    session: AsyncSession,
    url: str,
    model: str,
    token: str = "",
    *,
    provider: str = OPENAI,
    scope: str = "",
) -> Config:
    """Пустой ключ оставляет прежний: поле ключа на странице не показывает
    сохранённое, и смена модели не должна стирать ключ незаметно.

    Кроме смены провайдера: ключ OpenAI, отправленный в Сбер, — это утечка,
    а не удобство. Новый провайдер — новый ключ.
    """
    provider = _provider(provider)
    before = await config(session)
    await set_state(session, PROVIDER_KEY, provider)
    await set_state(session, URL_KEY, (url.strip() or PRESETS[provider].url))
    await set_state(session, MODEL_KEY, model.strip())
    await set_state(session, SCOPE_KEY, scope.strip() if provider == GIGACHAT else "")
    if token.strip():
        await set_state(session, TOKEN_KEY, token.strip())
    elif before.provider != provider:
        await set_state(session, TOKEN_KEY, "")
    await _forget_health(session)
    return await config(session)


async def disconnect(session: AsyncSession) -> None:
    for key in (URL_KEY, TOKEN_KEY, MODEL_KEY, SCOPE_KEY):
        await set_state(session, key, "")
    await _forget_health(session)


@dataclass(frozen=True, slots=True)
class Health:
    checked_at: datetime | None = None
    detail: str = ""

    @property
    def known(self) -> bool:
        return self.checked_at is not None

    @property
    def ok(self) -> bool:
        return self.known and not self.detail


async def _forget_health(session: AsyncSession) -> None:
    for key in (STATUS_KEY, CHECKED_KEY):
        await set_state(session, key, None)


async def health(session: AsyncSession) -> Health:
    raw = await get_state(session, CHECKED_KEY)
    if not raw:
        return Health()
    try:
        checked_at = datetime.fromisoformat(raw)
    except ValueError:
        return Health()
    return Health(checked_at=checked_at, detail=await get_state(session, STATUS_KEY) or "")


# --- соединение ---------------------------------------------------------------


def _ca_bundle() -> Path | None:
    configured = settings.gigachat_ca_bundle.strip()
    path = Path(configured) if configured else settings.data_dir / "certs" / CA_FILE
    return path if path.is_file() else None


def ca_bundle_present() -> bool:
    return _ca_bundle() is not None


def verify(cfg: Config) -> ssl.SSLContext | bool:
    """Проверка сертификата. У GigaChat — с корнем НУЦ Минцифры, если файл
    положен; без него соединение упадёт с понятной ошибкой, а не пройдёт
    без проверки: ключ авторизации — не то, что отдают кому попало."""
    bundle = _ca_bundle() if cfg.provider == GIGACHAT else None
    if bundle is None:
        return True
    # Корень добавляется к обычному набору httpx, а не заменяет его.
    context = ssl.create_default_context(cafile=certifi.where())
    context.load_verify_locations(cafile=str(bundle))
    return context


def client(cfg: Config, timeout: float | None = None) -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=timeout or settings.llm_timeout, verify=verify(cfg))


def _transport_error(exc: httpx.HTTPError) -> ModelUnavailable:
    if isinstance(exc, httpx.TimeoutException):
        return ModelUnavailable("не ответил вовремя")
    text = str(exc) or type(exc).__name__
    if "CERTIFICATE_VERIFY_FAILED" in text:
        return ModelUnavailable(
            "сертификат не проверен — для GigaChat нужен корневой сертификат "
            "НУЦ Минцифры (см. docs/configuration.md)"
        )
    return ModelUnavailable(f"недоступен: {text}")


# Токен доступа GigaChat живёт 30 минут, обмен ключа на него — отдельный
# запрос. Храним в памяти процесса по отпечатку ключа: портал — один
# процесс, а в базу токен класть незачем.
_gigachat_tokens: dict[str, tuple[str, float]] = {}
_gigachat_lock = asyncio.Lock()
# Запас до истечения: токен, который умрёт посреди ответа, бесполезен.
_TOKEN_MARGIN = 60.0


async def _gigachat_access_token(cfg: Config) -> str:
    if not cfg.token:
        raise ModelUnavailable("ключ авторизации не задан")
    fingerprint = hashlib.sha256(f"{cfg.scope}:{cfg.token}".encode()).hexdigest()
    async with _gigachat_lock:
        cached = _gigachat_tokens.get(fingerprint)
        if cached and cached[1] - _TOKEN_MARGIN > time.time():
            return cached[0]
        try:
            async with client(cfg, settings.judge0_ping_timeout * 2) as http:
                response = await http.post(
                    GIGACHAT_OAUTH_URL,
                    headers={
                        "Authorization": f"Basic {cfg.token}",
                        "RqUID": str(uuid.uuid4()),
                        "Accept": "application/json",
                        "Content-Type": "application/x-www-form-urlencoded",
                    },
                    data={"scope": cfg.scope or GIGACHAT_SCOPES[0]},
                )
        except httpx.HTTPError as exc:
            raise _transport_error(exc) from exc
        if response.status_code in (400, 401, 403):
            raise ModelUnavailable("ключ авторизации или scope не подошли")
        if response.status_code >= 400:
            raise ModelUnavailable(f"выдача токена ответила {response.status_code}")
        try:
            body = response.json()
            token = str(body["access_token"])
            # expires_at — миллисекунды эпохи, но в примерах документации
            # встречаются и секунды: короткое число — секунды.
            expires = float(body.get("expires_at") or 0)
            if expires > 10_000_000_000:
                expires /= 1000
            expires = expires or time.time() + 1800
        except (ValueError, KeyError, TypeError) as exc:
            raise ModelUnavailable("выдача токена ответила не по форме") from exc
        _gigachat_tokens.clear()
        _gigachat_tokens[fingerprint] = (token, expires)
        return token


def forget_gigachat_token() -> None:
    """Токен отозвали раньше срока — следующий запрос получит новый."""
    _gigachat_tokens.clear()


async def headers(cfg: Config) -> dict[str, str]:
    if cfg.provider == ANTHROPIC:
        return {"x-api-key": cfg.token, "anthropic-version": ANTHROPIC_VERSION}
    if cfg.provider == GIGACHAT:
        return {"Authorization": f"Bearer {await _gigachat_access_token(cfg)}"}
    return {"Authorization": f"Bearer {cfg.token}"} if cfg.token else {}


async def models(cfg: Config) -> list[str]:
    """Какие модели отдаёт сервер (`GET /models` — он есть у всех трёх)."""
    if not cfg.url:
        raise ModelUnavailable("адрес не задан")
    request_headers = await headers(cfg)
    try:
        async with client(cfg, settings.judge0_ping_timeout) as http:
            response = await http.get(f"{cfg.base}/models", headers=request_headers)
    except httpx.HTTPError as exc:
        raise _transport_error(exc) from exc
    if response.status_code in (401, 403):
        if cfg.provider == GIGACHAT:
            forget_gigachat_token()
        raise ModelUnavailable("ключ не подошёл")
    if response.status_code >= 400:
        raise ModelUnavailable(f"ответил {response.status_code}")
    try:
        return [str(item["id"]) for item in response.json().get("data", [])]
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise ModelUnavailable("ответ не похож на API моделей") from exc


async def check(session: AsyncSession) -> tuple[Config, Health]:
    """Позвонить серверу и записать, что вышло. Модель ищем в его списке:
    опечатка в имени модели — самая частая причина, почему «не работает»."""
    cfg = await config(session)
    if not cfg.url:
        await _forget_health(session)
        return cfg, Health()
    try:
        names = await models(cfg)
    except ModelUnavailable as exc:
        detail = str(exc)
    else:
        detail = "" if not names or cfg.model in names else f"модели «{cfg.model}» у сервера нет"
    await set_state(session, STATUS_KEY, detail)
    await set_state(session, CHECKED_KEY, utcnow().isoformat())
    return cfg, await health(session)
