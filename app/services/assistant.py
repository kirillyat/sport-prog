"""Ассистент портала: модель отвечает на вопрос и сама смотрит портал.

Инструменты — те же, что отдаются по MCP (`app/mcp/registry.py`), с правами
спрашивающего и только на чтение (AST-2): реестр рассчитан на то, что
встроенная модель зовёт `registry.call` напрямую, без сети и без второй
копии правил доступа.

Ключ к модели — преподавателя, поэтому здесь же всё, что не даёт чату
стать бесплатным прокси к нему (AST-3, AST-4, AST-5):

- системную подсказку и прошлые реплики берёт портал, от страницы приходит
  только текст вопроса;
- модели уходят последние реплики, не больше потолка по числу и символам;
- у каждого человека недельный лимит токенов, у портала — общий;
- один вопрос за раз от человека и немного одновременно на весь портал.

Чат у человека один и живёт неделю (AST-6): реплики лежат в
`assistant_messages`, старше недели удаляются при обращении к чату.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.i18n import translate as _
from app.mcp import registry
from app.models import AssistantMessage, AssistantUsage, Role, User, utcnow
from app.services import llm, llm_chat
from app.services.catalog import get_state, set_state
from app.services.llm_chat import AssistantTurn, ToolResult, ToolSpec, ToolTurn, UserTurn
from app.services.progress import groups_for_user

logger = logging.getLogger(__name__)

PER_USER_KEY = "assistant_week_per_user"
TOTAL_KEY = "assistant_week_total"

# Бесплатный GigaChat физлицу — 250 миллионов токенов Lite (`GigaChat-2`)
# на год. Делим на 52 недели — ~4,8 миллиона на портал в неделю, и на сотню
# человек — ~48 тысяч каждому. Вопрос с парой обращений к инструментам стоит
# 5–15 тысяч: несколько вопросов в неделю на человека. Модели дороже (Pro,
# Max) и платные провайдеры — повод пересчитать лимиты на «Интеграциях».
DEFAULT_TOTAL = 4_800_000
DEFAULT_PER_USER = 48_000

# Потолки разговора (AST-3): сколько последних реплик чата уходит модели.
# Реплик — с запасом на разговор, а не на переписку романа; символов — чтобы
# вопрос со вставленным кодом прошёл. Остальное видно на странице, но модели
# уже не уходит: каждый вопрос иначе стоил бы всё дороже.
MAX_TURNS = 20
MAX_TURN_CHARS = 6000
MAX_TOTAL_CHARS = 20_000
# Сколько раз модель может сходить в инструменты за один вопрос. Последний
# шаг — без инструментов: модель обязана ответить тем, что уже узнала.
MAX_STEPS = 5
# Ответ инструмента обрезаем: список на сотню задач съел бы недельный лимит
# за один вопрос, а модели хватает начала.
TOOL_RESULT_CHARS = 8000
# Одновременно к модели — не больше стольких вопросов на весь портал.
# Бесплатный GigaChat отвечает одному потоку за раз.
CONCURRENCY = {llm.GIGACHAT: 1}
DEFAULT_CONCURRENCY = 3
# Сколько живёт чат (AST-6).
KEEP = timedelta(days=7)


class Refusal(Exception):
    """Отказ, который увидит человек: лимит, длина, модель не подключена."""

    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.status = status


# --- лимиты -------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Limits:
    per_user: int
    total: int


async def limits(session: AsyncSession) -> Limits:
    async def number(key: str, fallback: int) -> int:
        raw = await get_state(session, key)
        try:
            return max(0, int(raw)) if raw not in (None, "") else fallback
        except ValueError:
            return fallback

    return Limits(
        per_user=await number(PER_USER_KEY, DEFAULT_PER_USER),
        total=await number(TOTAL_KEY, DEFAULT_TOTAL),
    )


async def set_limits(session: AsyncSession, *, per_user: int, total: int) -> Limits:
    await set_state(session, PER_USER_KEY, str(max(0, per_user)))
    await set_state(session, TOTAL_KEY, str(max(0, total)))
    return await limits(session)


def week_of(moment: datetime) -> date:
    """Понедельник недели в поясе портала: «неделя» — та, что у людей."""
    from app.templating import LOCAL_TZ

    local = moment.astimezone(LOCAL_TZ).date()
    return local - timedelta(days=local.weekday())


async def spent(session: AsyncSession, user: User, week: date | None = None) -> int:
    week = week or week_of(utcnow())
    row = await session.get(AssistantUsage, (user.id, week))
    return row.tokens if row else 0


async def spent_total(session: AsyncSession, week: date | None = None) -> int:
    """Сколько потратили студенты: общий запас — их. Расход преподавателя
    записан рядом, для статистики, но в запас не входит (AST-4)."""
    week = week or week_of(utcnow())
    total = await session.scalar(
        select(func.coalesce(func.sum(AssistantUsage.tokens), 0))
        .join(User, User.id == AssistantUsage.user_id)
        .where(AssistantUsage.week == week, User.role != Role.teacher)
    )
    return int(total or 0)


async def _count(session: AsyncSession, user: User, tokens: int, *, question: bool) -> None:
    week = week_of(utcnow())
    stmt = sqlite_insert(AssistantUsage).values(
        user_id=user.id, week=week, tokens=tokens, questions=int(question), updated_at=utcnow()
    )
    stmt = stmt.on_conflict_do_update(
        index_elements=[AssistantUsage.user_id, AssistantUsage.week],
        set_={
            "tokens": AssistantUsage.tokens + stmt.excluded.tokens,
            "questions": AssistantUsage.questions + stmt.excluded.questions,
            "updated_at": stmt.excluded.updated_at,
        },
    )
    await session.execute(stmt)
    await session.commit()


@dataclass(frozen=True, slots=True)
class Budget:
    spent: int
    limit: int
    portal_spent: int
    portal_limit: int
    # Преподаватель спрашивает без лимита (AST-4): готовит курс и проверяет
    # ассистента перед парой, упереться в лимит посреди этого он не должен.
    unlimited: bool = False

    def runs_out(self, tokens: int) -> bool:
        """Кончится ли лимит, если потратить ещё столько."""
        return not self.unlimited and self.left - tokens <= 0

    @property
    def left(self) -> int:
        return max(0, min(self.limit - self.spent, self.portal_limit - self.portal_spent))

    @property
    def percent(self) -> int:
        if self.limit <= 0:
            return 100
        return min(100, round(100 * self.spent / self.limit))


async def budget(session: AsyncSession, user: User) -> Budget:
    caps = await limits(session)
    return Budget(
        spent=await spent(session, user),
        limit=caps.per_user,
        portal_spent=await spent_total(session),
        portal_limit=caps.total,
        unlimited=user.is_teacher,
    )


# --- чат ---------------------------------------------------------------------


def parse_question(raw: object) -> str:
    """Текст вопроса — единственное, что принимается от страницы.

    Ни подсказки, ни прошлых реплик страница не присылает: прошлое берётся
    из чата на сервере, иначе поддельный «ответ ассистента» или «результат
    инструмента» стал бы способом подсунуть модели что угодно.
    """
    if not isinstance(raw, str) or not raw.strip():
        raise Refusal(_("Пустой вопрос"))
    text = raw.strip()
    if len(text) > MAX_TURN_CHARS:
        raise Refusal(_("Сообщение длиннее %(count)s символов") % {"count": MAX_TURN_CHARS})
    return text


async def purge(session: AsyncSession) -> None:
    """Реплики старше недели удаляются у всех сразу: дёшево по индексу,
    и чат того, кто больше не заходит, не лежит вечно."""
    await session.execute(
        delete(AssistantMessage).where(AssistantMessage.created_at < utcnow() - KEEP)
    )
    await session.commit()


async def history(session: AsyncSession, user: User) -> list[AssistantMessage]:
    await purge(session)
    rows = await session.execute(
        select(AssistantMessage)
        .where(AssistantMessage.user_id == user.id)
        .order_by(AssistantMessage.id)
    )
    return list(rows.scalars())


async def clear(session: AsyncSession, user: User) -> None:
    await session.execute(delete(AssistantMessage).where(AssistantMessage.user_id == user.id))
    await session.commit()


def window(messages: list[AssistantMessage], question: str) -> list[UserTurn | AssistantTurn]:
    """Последние реплики чата и новый вопрос — в пределах потолков.

    Начинается всегда с реплики человека: модели не нужен ответ без вопроса.
    """
    turns: list[UserTurn | AssistantTurn] = [UserTurn(question)]
    total = len(question)
    for message in reversed(messages):
        if len(turns) >= MAX_TURNS or total + len(message.text) > MAX_TOTAL_CHARS:
            break
        total += len(message.text)
        turns.append(
            UserTurn(message.text) if message.role == "user" else AssistantTurn(message.text)
        )
    turns.reverse()
    while len(turns) > 1 and not isinstance(turns[0], UserTurn):
        turns.pop(0)
    return turns


def steps_of(message: AssistantMessage) -> list[dict]:
    try:
        steps = json.loads(message.steps or "[]")
    except ValueError:
        return []
    return steps if isinstance(steps, list) else []


def system_prompt(user: User, now: datetime, groups: list[str]) -> str:
    from app.templating import LOCAL_TZ

    local = now.astimezone(LOCAL_TZ)
    role = "преподаватель" if user.is_teacher else "студент"
    lines = [
        f"Ты — ассистент портала «{settings.app_name}», где студенты решают задачи "
        "по алгоритмам и программированию: задания с LeetCode, Codeforces и свои "
        "задачи портала с автоматической проверкой.",
        f"С тобой говорит {user.display_name}, роль на портале: {role}.",
    ]
    # Кто спрашивает и в каких он группах, модель знает сразу (AST-9): иначе
    # первым ходом она переспрашивает группу, которую портал и так знает.
    if user.is_teacher:
        lines.append("Группы портала — инструментом list_groups.")
    elif groups:
        lines.append("Его группы: " + ", ".join(f"«{title}»" for title in groups) + ".")
    else:
        lines.append("Он пока не состоит ни в одной группе.")
    lines += [
        f"Сейчас {local:%Y-%m-%d %H:%M} ({settings.display_timezone}).",
        "",
        "Как работать:",
        "- Не спрашивай у человека, кто он и в какой он группе, — это уже известно. "
        "Инструменты работают от его имени и видят ровно то, что видит он.",
        "- Факты о портале (задания, сроки, задачи, результаты) не выдумывай — "
        "смотри инструментами. Не нашёл — так и скажи.",
        "- Ты только смотришь портал и ничего на нём не меняешь. Если просят выдать "
        "задание, отклонить решение или написать группе — подскажи, где это сделать "
        "на портале, или подготовь текст.",
        "- Закрытые тесты задач тебе недоступны и не обсуждаются.",
        "- Отвечай на языке вопроса, коротко и по делу. Можно markdown и блоки кода.",
    ]
    if user.is_teacher:
        lines.append(
            "- Преподавателю помогай подбирать задачи, разбирать результаты группы "
            "и готовить тексты для студентов."
        )
    else:
        lines += [
            "- Его задания, сроки и что засчитано — list_assignments, подробности "
            "задания — get_assignment, условие задачи — get_problem.",
            "- Студенту помогай учиться: объясняй идеи, давай подсказки и разбирай "
            "ошибки, но не пиши готовое решение задачи из текущего задания.",
        ]
    return "\n".join(lines)


# --- инструменты --------------------------------------------------------------

# Описание инструмента для MCP длинное, написано для клиентов вроде Claude
# Code. Встроенной модели хватает начала: инструментов два десятка, и
# полные описания съедали бы недельный лимит за пару вопросов.
DESCRIPTION_CHARS = 600


def _short(description: str) -> str:
    first = description.split("\n\n", 1)[0].strip()
    return first if len(first) <= DESCRIPTION_CHARS else first[: DESCRIPTION_CHARS - 1] + "…"


def tool_specs(tools: list[registry.Tool]) -> list[ToolSpec]:
    return [
        ToolSpec(
            name=item.name,
            description=_short(item.description),
            parameters=llm_chat.compact_schema(item.params.model_json_schema()),
        )
        for item in tools
    ]


async def _run_tool(ctx: registry.Context, allowed: dict[str, registry.Tool], call) -> ToolResult:
    # Модель может назвать любой инструмент — зовём только из выданного ей
    # списка (AST-2), остальные для неё не существуют.
    if call.name not in allowed:
        return ToolResult(call, f"Инструмента {call.name!r} нет", is_error=True)
    try:
        data = await registry.call(ctx, call.name, call.arguments)
    except registry.ToolError as exc:
        return ToolResult(call, str(exc), is_error=True)
    except Exception:
        logger.exception("ассистент: инструмент %s упал", call.name)
        await ctx.session.rollback()
        return ToolResult(call, "Инструмент сломался, попробуй иначе", is_error=True)
    text = json.dumps(data, ensure_ascii=False, default=str)
    if len(text) > TOOL_RESULT_CHARS:
        text = text[:TOOL_RESULT_CHARS] + " …[обрезано: уточни запрос]"
    return ToolResult(call, text)


# --- очередь ------------------------------------------------------------------

_busy: set[int] = set()
_slots: dict[str, asyncio.Semaphore] = {}


def _slot(provider: str) -> asyncio.Semaphore:
    if provider not in _slots:
        _slots[provider] = asyncio.Semaphore(CONCURRENCY.get(provider, DEFAULT_CONCURRENCY))
    return _slots[provider]


@asynccontextmanager
async def one_at_a_time(user: User):
    """Второй вопрос, пока не пришёл ответ на первый, не принимаем (AST-5):
    иначе десять вкладок обходят лимит, проверенный до ответа."""
    if user.id in _busy:
        raise Refusal(_("Дождись ответа на предыдущий вопрос"), status=429)
    _busy.add(user.id)
    try:
        yield
    finally:
        _busy.discard(user.id)


# --- ответ --------------------------------------------------------------------


@dataclass(slots=True)
class Step:
    tool: str
    title: str
    ok: bool


@dataclass(slots=True)
class Answer:
    text: str
    steps: list[Step] = field(default_factory=list)
    tokens: int = 0
    stopped: str = ""


async def answer(session: AsyncSession, user: User, question: object) -> Answer:
    text = parse_question(question)
    cfg = await llm.config(session)
    if not cfg.ready:
        raise Refusal(_("Модель не подключена — это делается на странице «Интеграции»"), 503)

    caps = await budget(session, user)
    if not caps.unlimited and caps.spent >= caps.limit:
        raise Refusal(_("Недельный лимит исчерпан — он обновится в понедельник"), 429)
    if not caps.unlimited and caps.portal_spent >= caps.portal_limit:
        raise Refusal(_("Общий недельный запас портала исчерпан — он обновится в понедельник"), 429)

    ctx = await registry.context_for(session, user, can_write=False)
    tools = registry.available(ctx)
    allowed = {item.name: item for item in tools}
    specs = tool_specs(tools)
    groups = [] if user.is_teacher else [g.title for g in await groups_for_user(session, user)]
    system = system_prompt(user, utcnow(), groups)

    result = Answer(text="")
    turns: list = window(await history(session, user), text)
    deadline = time.monotonic() + settings.assistant_total_timeout
    async with one_at_a_time(user), _slot(cfg.provider):
        for step in range(MAX_STEPS):
            last = step == MAX_STEPS - 1
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                result.stopped = _("Не успели ответить вовремя")
                break
            try:
                reply = await asyncio.wait_for(
                    llm_chat.complete(cfg, system, turns, [] if last else specs), remaining
                )
            except TimeoutError:
                result.stopped = _("Не успели ответить вовремя")
                break
            except llm.ModelUnavailable as exc:
                if result.tokens:
                    await _count(session, user, result.tokens, question=True)
                raise Refusal(_("Модель не отвечает: %(why)s") % {"why": exc}, 502) from exc
            result.tokens += reply.tokens
            if reply.refused and not reply.text:
                result.text = _("Модель отказалась отвечать на этот вопрос.")
                break
            if not reply.calls:
                result.text = reply.text
                break
            turns.append(AssistantTurn(reply.text, tuple(reply.calls), reply.raw))
            results = []
            for call in reply.calls:
                outcome = await _run_tool(ctx, allowed, call)
                results.append(outcome)
                item = allowed.get(call.name)
                result.steps.append(Step(
                    tool=call.name,
                    title=_(item.title) if item else call.name,
                    ok=not outcome.is_error,
                ))
            turns.append(ToolTurn(tuple(results)))
            # Лимит проверен до вопроса, но шагов бывает несколько: на
            # исчерпанном лимите дальше не идём, отвечаем тем, что есть.
            if caps.runs_out(result.tokens):
                result.stopped = _("Лимит токенов кончился посреди ответа")
                break
    await _count(session, user, result.tokens, question=True)
    if not result.text and not result.stopped:
        result.stopped = _("Модель не дала ответа")
    if result.text:
        # Вопрос — только вместе с ответом: вопрос без ответа в чате остался
        # бы висеть и уходил бы модели в каждом следующем разговоре.
        now = utcnow()
        session.add_all([
            AssistantMessage(user_id=user.id, role="user", text=text, created_at=now),
            AssistantMessage(
                user_id=user.id, role="assistant", text=result.text, created_at=now,
                steps=json.dumps(
                    [{"tool": s.tool, "title": s.title, "ok": s.ok} for s in result.steps],
                    ensure_ascii=False,
                ),
            ),
        ])
        await session.commit()
    return result
