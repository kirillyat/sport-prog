"""Раздел «Ассистент»: чат с моделью, которая сама смотрит портал.

Страница с чатом, адрес для вопроса и адрес, чтобы очистить чат. Оба
принимают только сессию сайта и только со своей страницы: ключей MCP они
не принимают, и скриптом с чужого сайта до них не достать (AST-3). Правила —
в `app/services/assistant.py`.
"""

from __future__ import annotations

import json
from urllib.parse import urlsplit

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.config import settings
from app.deps import CurrentUser, SessionDep
from app.i18n import translate as _
from app.mcp import registry
from app.mcp import server as _server  # noqa: F401 — регистрирует инструменты
from app.models import utcnow
from app.services import assistant, llm
from app.services.notebook import render_markdown
from app.templating import LOCAL_TZ, day_label, templates

router = APIRouter(tags=["assistant"])

# Вопрос со вставленным кодом — несколько килобайт: потолок
# `assistant.MAX_TURN_CHARS` с запасом на кириллицу и кавычки JSON.
MAX_BODY_BYTES = 64 * 1024


def _same_origin(request: Request) -> bool:
    """Вопрос задают только со страницы портала. В отличие от `/mcp`, где
    клиенты Origin не присылают, здесь его присылает любой браузер, — и его
    отсутствие значит, что спрашивает не страница."""
    origin = request.headers.get("origin")
    if not origin:
        return False
    theirs = urlsplit(origin)
    own = urlsplit(settings.base_url)
    host = request.headers.get("host", "")
    return (theirs.scheme, theirs.netloc) == (own.scheme, own.netloc) or theirs.netloc == host


def _examples(teacher: bool) -> list[str]:
    if teacher:
        return [
            _("Что у групп сейчас открыто и до какого срока?"),
            _("Подбери 5 задач на бинпоиск с LeetCode: 2 простые, 3 средние"),
            _("Кто из студентов отстаёт по последнему заданию?"),
        ]
    return [
        _("Что мне осталось сдать на этой неделе?"),
        _("Объясни идею двух указателей на простом примере"),
        _("Почему моё решение может не проходить по времени?"),
    ]


@router.get("/assistant")
async def assistant_page(request: Request, session: SessionDep, user: CurrentUser):
    cfg = await llm.config(session)
    ctx = await registry.context_for(session, user, can_write=False)
    messages = [
        {
            "role": message.role,
            "text": message.text,
            # Разметку рисует сервер тем же безопасным markdown, что и для
            # свежего ответа (AST-7): чат после перезагрузки выглядит так же.
            "html": render_markdown(message.text) if message.role == "assistant" else "",
            "steps": assistant.steps_of(message),
            "day": day_label(message.created_at),
            "time": message.created_at.astimezone(LOCAL_TZ).strftime("%H:%M"),
        }
        for message in await assistant.history(session, user)
    ]
    return templates.TemplateResponse(
        request,
        "assistant.html",
        {
            "user": user,
            "messages": messages,
            "model": cfg if cfg.ready else None,
            "budget": await assistant.budget(session, user),
            "tools": registry.available(ctx),
            "examples": _examples(user.is_teacher),
            "limits": {"chars": assistant.MAX_TURN_CHARS},
        },
    )


@router.post("/assistant/ask")
async def ask(request: Request, session: SessionDep, user: CurrentUser):
    if not _same_origin(request):
        return JSONResponse({"error": _("Запрос не со страницы портала")}, status_code=403)
    body = await request.body()
    if len(body) > MAX_BODY_BYTES:
        return JSONResponse({"error": _("Вопрос слишком длинный")}, status_code=413)
    try:
        payload = json.loads(body or b"{}")
    except ValueError:
        return JSONResponse({"error": _("Неверный формат разговора")}, status_code=400)
    if not isinstance(payload, dict) or set(payload) != {"question"}:
        return JSONResponse({"error": _("Неверный формат разговора")}, status_code=400)

    try:
        result = await assistant.answer(session, user, payload["question"])
    except assistant.Refusal as exc:
        return JSONResponse(
            {"error": str(exc), "budget": _budget(await assistant.budget(session, user))},
            status_code=exc.status,
        )
    return JSONResponse({
        "text": result.text,
        # Разметку рисует сервер тем же безопасным markdown, что и конспекты:
        # HTML из ответа модели экранируется (AST-7).
        "html": render_markdown(result.text) if result.text else "",
        "steps": [{"tool": s.tool, "title": s.title, "ok": s.ok} for s in result.steps],
        "stopped": result.stopped,
        "tokens": result.tokens,
        # Время — в поясе портала, как у реплик из истории: часы браузера
        # могут жить в другом поясе.
        "time": utcnow().astimezone(LOCAL_TZ).strftime("%H:%M"),
        "budget": _budget(await assistant.budget(session, user)),
    })


@router.post("/assistant/clear")
async def clear(request: Request, session: SessionDep, user: CurrentUser):
    """Очистить свой чат — и только свой (AST-6). Счётчик токенов остаётся."""
    if not _same_origin(request):
        return JSONResponse({"error": _("Запрос не со страницы портала")}, status_code=403)
    await assistant.clear(session, user)
    return JSONResponse({"ok": True})


def _budget(value: assistant.Budget) -> dict:
    return {"spent": value.spent, "limit": value.limit, "left": value.left,
            "percent": value.percent, "unlimited": value.unlimited}
