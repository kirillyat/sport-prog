from __future__ import annotations

import enum
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    TypeDecorator,
    UniqueConstraint,
    true,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from app.i18n import translate as _


def utcnow() -> datetime:
    return datetime.now(UTC)


class UtcDateTime(TypeDecorator):
    """SQLite не хранит таймзону. Пишем всегда UTC и возвращаем tz-aware datetime.

    Без этого сравнения `submitted_at > assigned_at` начинают падать на
    naive/aware и тихо ломать подсчёт «решено в срок».
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("в базу должен уходить только tz-aware datetime")
        return value.astimezone(UTC)

    def process_result_value(self, value: datetime | None, dialect):
        if value is None:
            return None
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


class EnumStr(TypeDecorator):
    """Хранит enum строкой и возвращает именно enum, а не str.

    Без этого объект, только что созданный в Python, держит enum, а тот же
    объект, прочитанный из базы, — строку. Половина кода начинает падать
    на `.value` и `.title` в самых неожиданных местах.
    """

    impl = String
    cache_ok = True

    def __init__(self, enum_cls, length: int = 16) -> None:
        super().__init__(length)
        self._enum = enum_cls

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        return self._enum(value).value

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return self._enum(value)


class Base(DeclarativeBase):
    type_annotation_map = {datetime: UtcDateTime}


class Role(enum.StrEnum):
    student = "student"
    teacher = "teacher"


class Platform(enum.StrEnum):
    leetcode = "leetcode"
    codeforces = "codeforces"
    # Свои задачи: условие и тесты лежат на портале, решение проверяет judge0.
    # Это площадка без аккаунтов и без синхронизации — отсюда `external`.
    local = "local"

    @property
    def title(self) -> str:
        # Названия площадок — имена собственные; «Портал» — слово, его переводим.
        names = {"leetcode": "LeetCode", "codeforces": "Codeforces", "local": _("Портал")}
        return names[self.value]

    @property
    def is_external(self) -> bool:
        """Есть ли у площадки свой сайт, аккаунт и синхронизация посылок."""
        return self is not Platform.local

    @classmethod
    def external(cls) -> list[Platform]:
        """Площадки, к которым студент привязывает аккаунт."""
        return [p for p in cls if p.is_external]


class SolveStatus(enum.StrEnum):
    not_solved = "not_solved"
    solved_in_time = "solved_in_time"
    solved_late = "solved_late"          # после мягкого дедлайна: половина баллов
    solved_before = "solved_before"      # решена до выдачи задания — не засчитываем


class SheetKind(enum.StrEnum):
    """Откуда в колонке ведомости берётся значение."""

    assignment = "assignment"   # считается из задания портала
    attendance = "attendance"   # отметка на занятии
    manual = "manual"           # преподаватель ставит рукой


class SheetScale(enum.StrEnum):
    pass_fail = "pass_fail"
    points = "points"


class Attendance(enum.StrEnum):
    present = "present"
    absent = "absent"
    excused = "excused"     # уважительная причина


class ReviewStatus(enum.StrEnum):
    pending = "pending"     # прислано, ждёт преподавателя
    accepted = "accepted"
    rejected = "rejected"   # зачёт по этой задаче снимается


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Имя на портале — его человек меняет сам, как хочет: табло, лента, профиль.
    display_name: Mapped[str] = mapped_column(String(120))
    # Имя из учётной записи вуза (OIDC, Authentik). Пишет только вход, правки
    # на портале его не трогают — по нему преподаватель ведёт ведомость, даже
    # если студент назвался «Гэндальфом». Пусто — входил не через OIDC.
    official_name: Mapped[str | None] = mapped_column(String(120))
    role: Mapped[Role] = mapped_column(EnumStr(Role), default=Role.student)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    # Telegram-аккаунт ровно один на пользователя, поэтому держим инлайном.
    telegram_id: Mapped[int | None] = mapped_column(Integer, unique=True, index=True)
    telegram_username: Mapped[str | None] = mapped_column(String(64))

    # Идентификатор пользователя у OIDC-провайдера (Authentik). Стабилен, в отличие от email.
    oidc_sub: Mapped[str | None] = mapped_column(String(255), unique=True, index=True)
    email: Mapped[str | None] = mapped_column(String(255))

    # Почта для Gravatar — отдельно от рабочей: аватарка часто заведена на личную.
    # Пусто — аватарки нет, рисуем инициалы и наружу ничего не ходит.
    gravatar_email: Mapped[str | None] = mapped_column(String(255))

    accounts: Mapped[list[PlatformAccount]] = relationship(
        back_populates="user", cascade="all, delete-orphan", lazy="selectin"
    )
    memberships: Mapped[list[GroupMembership]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )

    @property
    def is_teacher(self) -> bool:
        return self.role == Role.teacher

    @property
    def record_name(self) -> str:
        """Имя для ведомости и выгрузок: из учётной записи вуза, если есть."""
        return self.official_name or self.display_name

    @property
    def renamed(self) -> bool:
        """Назвался на портале не так, как в учётной записи вуза."""
        return bool(self.official_name) and self.official_name != self.display_name

    def account_for(self, platform: Platform) -> PlatformAccount | None:
        for acc in self.accounts:
            if acc.platform == platform:
                return acc
        return None


class PlatformAccount(Base):
    __tablename__ = "platform_accounts"
    __table_args__ = (
        UniqueConstraint("user_id", "platform", name="uq_account_user_platform"),
        Index("ix_account_platform_handle", "platform", "handle"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    platform: Mapped[Platform] = mapped_column(EnumStr(Platform))
    handle: Mapped[str] = mapped_column(String(120))

    verification_code: Mapped[str | None] = mapped_column(String(64))
    verified_at: Mapped[datetime | None] = mapped_column()

    last_synced_at: Mapped[datetime | None] = mapped_column()
    last_sync_error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    user: Mapped[User] = relationship(back_populates="accounts")

    @property
    def is_verified(self) -> bool:
        return self.verified_at is not None

    @property
    def profile_url(self) -> str:
        if self.platform == Platform.codeforces:
            return f"https://codeforces.com/profile/{self.handle}"
        return f"https://leetcode.com/u/{self.handle}/"


class Problem(Base):
    __tablename__ = "problems"
    __table_args__ = (
        UniqueConstraint("platform", "external_id", name="uq_problem_platform_external"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    platform: Mapped[Platform] = mapped_column(EnumStr(Platform), index=True)
    external_id: Mapped[str] = mapped_column(String(64))
    slug: Mapped[str] = mapped_column(String(200), index=True)
    title: Mapped[str] = mapped_column(String(300))
    url: Mapped[str] = mapped_column(String(400))
    difficulty: Mapped[str | None] = mapped_column(String(16))  # LeetCode: Easy/Medium/Hard
    rating: Mapped[int | None] = mapped_column(Integer)  # Codeforces
    tags: Mapped[list[str]] = mapped_column(JSON, default=list)
    is_paid_only: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)

    @property
    def label(self) -> str:
        if self.platform == Platform.codeforces:
            return f"CF {self.external_id}"
        return f"LC {self.external_id}"

    @property
    def weight_hint(self) -> str:
        if self.difficulty:
            return self.difficulty
        if self.rating:
            return str(self.rating)
        return "—"


class Group(Base):
    __tablename__ = "groups"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    join_code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False)
    # Telegram-чат группы для уведомлений. Пусто — уходит в общий чат.
    telegram_chat_id: Mapped[str | None] = mapped_column(String(32))

    memberships: Mapped[list[GroupMembership]] = relationship(
        back_populates="group", cascade="all, delete-orphan"
    )


class GroupMembership(Base):
    __tablename__ = "group_memberships"
    __table_args__ = (UniqueConstraint("group_id", "user_id", name="uq_membership"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    joined_at: Mapped[datetime] = mapped_column(default=utcnow)

    group: Mapped[Group] = relationship(back_populates="memberships")
    user: Mapped[User] = relationship(back_populates="memberships")


class FeatureFlag(Base):
    """Видимость раздела портала: отдельно студентам, отдельно преподавателям.

    Строки нет — раздел открыт всем: пустая таблица означает портал в полном
    составе, и это правильное поведение по умолчанию для нового стенда.
    """

    __tablename__ = "feature_flags"

    key: Mapped[str] = mapped_column(String(40), primary_key=True)
    for_students: Mapped[bool] = mapped_column(Boolean, default=True)
    for_teachers: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow)


class GroupFavorite(Base):
    """Группа, закреплённая преподавателем у себя на панели.

    У каждого своё: один ведёт два потока, другой — шесть, и общий список
    быстро перестаёт помогать.
    """

    __tablename__ = "group_favorites"
    __table_args__ = (UniqueConstraint("user_id", "group_id", name="uq_group_favorite"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id", ondelete="CASCADE"))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class ProblemSet(Base):
    __tablename__ = "problem_sets"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    items: Mapped[list[ProblemSetItem]] = relationship(
        back_populates="problem_set",
        cascade="all, delete-orphan",
        order_by="ProblemSetItem.position",
        lazy="selectin",
    )


class ProblemSetItem(Base):
    __tablename__ = "problem_set_items"
    __table_args__ = (UniqueConstraint("problem_set_id", "problem_id", name="uq_set_problem"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    problem_set_id: Mapped[int] = mapped_column(ForeignKey("problem_sets.id", ondelete="CASCADE"))
    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id", ondelete="CASCADE"))
    position: Mapped[int] = mapped_column(Integer, default=0)
    weight: Mapped[float] = mapped_column(Float, default=1.0)

    problem_set: Mapped[ProblemSet] = relationship(back_populates="items")
    problem: Mapped[Problem] = relationship(lazy="selectin")


class Assignment(Base):
    __tablename__ = "assignments"
    __table_args__ = (
        # Либо группа, либо один студент, либо (оба NULL) все сразу.
        CheckConstraint(
            "group_id IS NULL OR user_id IS NULL",
            name="ck_assignment_single_target",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    problem_set_id: Mapped[int] = mapped_column(ForeignKey("problem_sets.id", ondelete="CASCADE"))
    # Обе ссылки пусты — задание для всех.
    group_id: Mapped[int | None] = mapped_column(ForeignKey("groups.id", ondelete="CASCADE"))
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    assigned_at: Mapped[datetime] = mapped_column(default=utcnow)
    deadline: Mapped[datetime | None] = mapped_column()
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    # Требовать вместе с посылкой сам текст решения файлом. Нужно там, где
    # платформа исходник не отдаёт: у LeetCode его видно только автору.
    requires_solution: Mapped[bool] = mapped_column(Boolean, default=False)
    # Засчитывать решения, сделанные ДО выдачи задания. По умолчанию нет.
    count_prior_solves: Mapped[bool] = mapped_column(Boolean, default=False)
    # Когда напомнили о дедлайне. Пусто — ещё не напоминали.
    reminded_at: Mapped[datetime | None] = mapped_column()
    # Ушло ли сообщение о выдаче в Telegram. Задание с началом в будущем
    # объявляется в момент начала (планировщик), а не при выдаче: иначе
    # контрольная стала бы известна заранее.
    announced: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())

    problem_set: Mapped[ProblemSet] = relationship(lazy="selectin")
    group: Mapped[Group | None] = relationship(lazy="selectin")


class HiddenAnnouncement(Base):
    """Объявление, которое человек убрал с главной.

    Своё для каждого: закреплённый анонс висит наверху у всей группы, и тому,
    кто уже зарегистрировался на контест, он только мешает. Снимать закрепление
    ради одного человека нельзя — остальные его тогда не увидят.

    Объявление при этом никуда не девается: на странице анонсов оно на месте,
    и там же его можно вернуть.
    """

    __tablename__ = "hidden_announcements"
    __table_args__ = (
        UniqueConstraint("user_id", "announcement_id", name="uq_hidden_announcement"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    announcement_id: Mapped[int] = mapped_column(
        ForeignKey("announcements.id", ondelete="CASCADE"), index=True
    )
    hidden_at: Mapped[datetime] = mapped_column(default=utcnow)


class AssignmentMessage(Base):
    """Сообщение преподавателя участникам задания — короткое, как в чате:
    ссылка на комнату для совместного решения, «смотрите задачу 3».

    Видят его те же, кто видит задание (`may_see_assignment`), — на странице
    задания и свежим на главной. Мессенджер для этого не нужен: у кого его
    нет на компьютере в аудитории, тот всё равно открывает портал.
    """

    __tablename__ = "assignment_messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    assignment_id: Mapped[int] = mapped_column(
        ForeignKey("assignments.id", ondelete="CASCADE"), index=True
    )
    author_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(default=utcnow, index=True)

    author: Mapped[User | None] = relationship(lazy="selectin")
    assignment: Mapped[Assignment] = relationship(lazy="selectin")


class Announcement(Base):
    """Объявление: анонс контеста, сбор, организационная новость."""

    __tablename__ = "announcements"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str | None] = mapped_column(Text)
    # Ссылка на соревнование или регистрацию.
    url: Mapped[str | None] = mapped_column(String(500))
    url_label: Mapped[str | None] = mapped_column(String(80))
    # NULL — объявление для всех, иначе только для этой группы.
    group_id: Mapped[int | None] = mapped_column(ForeignKey("groups.id", ondelete="CASCADE"))
    # К чему ведём обратный отсчёт и когда всё закончится.
    starts_at: Mapped[datetime | None] = mapped_column()
    ends_at: Mapped[datetime | None] = mapped_column()
    pinned: Mapped[bool] = mapped_column(Boolean, default=False)
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    # Когда ушло напоминание о старте, чтобы не слать дважды.
    reminded_at: Mapped[datetime | None] = mapped_column()

    group: Mapped[Group | None] = relationship(lazy="selectin")

    def state(self, now: datetime) -> str:
        """upcoming — ещё не началось, live — идёт, past — прошло, plain — без времени."""
        if self.starts_at is None:
            return "plain"
        if now < self.starts_at:
            return "upcoming"
        if self.ends_at is not None and now > self.ends_at:
            return "past"
        if self.ends_at is None and (now - self.starts_at).total_seconds() > 86400:
            return "past"
        return "live"


class Task(Base):
    """Своя задача: условие и тесты живут на портале.

    Отдельная таблица, а не поля в `problems`: у задач с площадок ничего
    этого нет, и класть туда пустые колонки ради одной площадки не стоит.
    Сама задача при этом остаётся обычным `Problem` с площадкой `local` —
    поэтому задания, матрица, табло и выгрузка работают без единой правки.
    """

    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(primary_key=True)
    problem_id: Mapped[int] = mapped_column(
        ForeignKey("problems.id", ondelete="CASCADE"), unique=True, index=True
    )
    statement: Mapped[str] = mapped_column(Text, default="")
    # Лимиты передаются в judge0 при запуске.
    time_limit_ms: Mapped[int] = mapped_column(Integer, default=2000)
    memory_limit_mb: Mapped[int] = mapped_column(Integer, default=256)
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)

    problem: Mapped[Problem] = relationship(lazy="selectin")


class TaskTest(Base):
    """Тест к своей задаче.

    Открытые показываются в условии и гоняются по кнопке — по ним студент
    понимает, что вообще требуется. Закрытые не покидают портал: их видит
    только проверка, иначе решение подгоняется под ответы.
    """

    __tablename__ = "task_tests"
    __table_args__ = (UniqueConstraint("task_id", "position", name="uq_task_test_position"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"), index=True)
    position: Mapped[int] = mapped_column(Integer, default=0)
    is_open: Mapped[bool] = mapped_column(Boolean, default=False)
    stdin: Mapped[str] = mapped_column(Text, default="")
    expected: Mapped[str] = mapped_column(Text, default="")


class Submission(Base):
    __tablename__ = "submissions"
    __table_args__ = (
        UniqueConstraint("platform", "external_id", name="uq_submission_platform_external"),
        Index("ix_submission_user_problem", "user_id", "problem_id", "is_accepted"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    # У своей задачи аккаунта площадки нет: решение приходит прямо на портал.
    platform_account_id: Mapped[int | None] = mapped_column(
        ForeignKey("platform_accounts.id", ondelete="CASCADE")
    )
    platform: Mapped[Platform] = mapped_column(EnumStr(Platform))
    external_id: Mapped[str] = mapped_column(String(64))
    # NULL, если задачи нет в нашем каталоге (новый контест, задача из gym).
    problem_id: Mapped[int | None] = mapped_column(ForeignKey("problems.id", ondelete="SET NULL"))
    problem_slug: Mapped[str | None] = mapped_column(String(200))
    problem_title: Mapped[str | None] = mapped_column(String(300))
    verdict: Mapped[str | None] = mapped_column(String(48))
    is_accepted: Mapped[bool] = mapped_column(Boolean, default=False)
    language: Mapped[str | None] = mapped_column(String(80))
    # Текст решения. Портал сам его не добывает: страницы площадок закрыты
    # Cloudflare для любых автоматических клиентов. Код приносит скрипт,
    # который работает в браузере преподавателя, — см. scripts/fetch_sources.py.
    code: Mapped[str | None] = mapped_column(Text)
    code_fetched_at: Mapped[datetime | None] = mapped_column()
    submitted_at: Mapped[datetime] = mapped_column(index=True)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    problem: Mapped[Problem | None] = relationship(lazy="selectin")


class Material(Base):
    """Материал курса: ноутбук с семинара, конспект, презентация.

    Сам файл лежит на диске рядом с базой — в SQLite его класть незачем.
    В таблице только то, по чему ищут и показывают.
    """

    __tablename__ = "materials"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    # Пусто — материал для всех.
    group_id: Mapped[int | None] = mapped_column(ForeignKey("groups.id", ondelete="CASCADE"))
    # Имя на диске — случайное: пользовательское в путь не попадает никогда.
    stored_name: Mapped[str] = mapped_column(String(80), unique=True)
    # Имя, под которым файл скачается.
    filename: Mapped[str] = mapped_column(String(200))
    content_type: Mapped[str] = mapped_column(String(120))
    size: Mapped[int] = mapped_column(Integer)
    published_at: Mapped[datetime] = mapped_column(default=utcnow)
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    group: Mapped[Group | None] = relationship(lazy="selectin")

    @property
    def can_preview(self) -> bool:
        from app.services.notebook import is_previewable

        return is_previewable(self.filename, self.size)

    @property
    def size_label(self) -> str:
        if self.size < 1024:
            return _("%(size)s Б") % {"size": self.size}
        if self.size < 1024 * 1024:
            return _("%(size)s КБ") % {"size": f"{self.size / 1024:.0f}"}
        return _("%(size)s МБ") % {"size": f"{self.size / 1024 / 1024:.1f}"}


class SolutionUpload(Base):
    """Код решения, присланный студентом.

    Одно на пару «задание × задача»: повторная отправка заменяет код и снова
    отправляет его на проверку. Отклонённое решение снимает зачёт по задаче —
    иначе проверка была бы отметкой без последствий.

    Код лежит прямо в базе, а не файлом на диске: решение — это текст на
    полсотни строк, для него не нужны ни загрузка вложений, ни уборка
    осиротевших файлов после удаления задания.
    """

    __tablename__ = "solution_uploads"
    __table_args__ = (
        UniqueConstraint(
            "assignment_id", "problem_id", "user_id", name="uq_solution_per_problem"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    assignment_id: Mapped[int] = mapped_column(
        ForeignKey("assignments.id", ondelete="CASCADE"), index=True
    )
    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)

    code: Mapped[str] = mapped_column(Text, default="")
    submitted_at: Mapped[datetime] = mapped_column(default=utcnow)

    status: Mapped[ReviewStatus] = mapped_column(
        EnumStr(ReviewStatus), default=ReviewStatus.pending
    )
    comment: Mapped[str | None] = mapped_column(String(500))
    reviewed_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    reviewed_at: Mapped[datetime | None] = mapped_column()


class BonusPoint(Base):
    """Ручная корректировка баллов преподавателем."""

    __tablename__ = "bonus_points"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    points: Mapped[float] = mapped_column(Float)
    reason: Mapped[str] = mapped_column(String(300))
    granted_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    granted_at: Mapped[datetime] = mapped_column(default=utcnow)


class LoginToken(Base):
    """Одноразовый код для входа через Telegram-бота."""

    __tablename__ = "login_tokens"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    expires_at: Mapped[datetime] = mapped_column()
    telegram_id: Mapped[int | None] = mapped_column(Integer)
    telegram_username: Mapped[str | None] = mapped_column(String(64))
    display_name: Mapped[str | None] = mapped_column(String(120))
    confirmed_at: Mapped[datetime | None] = mapped_column()
    consumed_at: Mapped[datetime | None] = mapped_column()
    # Если задано — это не вход, а привязка Telegram к уже существующей учётке.
    # SQLite пересоздаёт таблицу при ALTER, поэтому имя ограничения задаём явно.
    link_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE", name="fk_login_token_link_user")
    )


class ApiToken(Base):
    """Ключ, с которым нейросеть ходит в портал по MCP от имени человека.

    Хранится только хэш: сам ключ показывается один раз при выпуске, как
    пароль. Утёкшую базу нельзя превратить в доступ к порталу.

    Роль в ключе не записана — она берётся у владельца при каждом запросе.
    Иначе ключ, выпущенный преподавателем, пережил бы снятие роли.
    """

    __tablename__ = "api_tokens"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    # Начало ключа — чтобы человек узнал свой в списке, не видя целиком.
    hint: Mapped[str] = mapped_column(String(16))
    # Ключ на одно чтение по умолчанию: агент, который сам решил «выдать
    # задание группе», — не то, что ждёшь от помощника по подбору задач.
    can_write: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    last_used_at: Mapped[datetime | None] = mapped_column()


class AssistantUsage(Base):
    """Сколько токенов человек потратил на ассистента за неделю.

    Отдельно от чата: очистка чата счётчик не трогает, иначе ею обходили бы
    лимит. Неделя — дата её понедельника, поэтому старые строки не мешают и
    не обнуляются по расписанию: новая неделя — просто новая строка.
    """

    __tablename__ = "assistant_usage"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    week: Mapped[date] = mapped_column(Date, primary_key=True, index=True)
    tokens: Mapped[int] = mapped_column(Integer, default=0)
    questions: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)


class AssistantMessage(Base):
    """Реплика в чате с ассистентом (AST-6).

    Чат у человека один и живёт неделю: старые реплики удаляет сам сервис
    при обращении к чату, расписание для этого не нужно. Вопрос пишется
    только вместе с ответом — вопрос без ответа в чате не остаётся.
    """

    __tablename__ = "assistant_messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    # "user" или "assistant": роль реплики в разговоре, а не роль человека.
    role: Mapped[str] = mapped_column(String(16))
    text: Mapped[str] = mapped_column(Text)
    # Что ассистент смотрел на портале — для подписи над ответом, JSON.
    steps: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(default=utcnow, index=True)


class SyncState(Base):
    """Служебные отметки: когда в последний раз обновляли каталог задач."""

    __tablename__ = "sync_state"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)


class SheetLesson(Base):
    """Занятие: семинар или лекция, за которые бывает несколько оценок сразу.

    Одно занятие — это посещение, работа на семинаре и домашка, а не одна
    отметка. Поэтому дата живёт здесь: она свойство занятия, а не каждой
    из его оценок.
    """

    __tablename__ = "sheet_lessons"

    id: Mapped[int] = mapped_column(primary_key=True)
    group_id: Mapped[int] = mapped_column(
        ForeignKey("groups.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(120))
    held_on: Mapped[datetime | None] = mapped_column()
    position: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class SheetColumn(Base):
    """Колонка ведомости группы: работа, за которую бывает оценка.

    Колонка либо принадлежит занятию (посещение, работа, домашка), либо стоит
    сама по себе — так живут контрольная и проектная работа, которые к одному
    семинару не привязаны.

    Колонки принадлежат группе, а не курсу: разные группы ведут разные
    преподаватели и разным темпом. Чтобы не заводить одно и то же трижды,
    структуру можно скопировать из другой группы.
    """

    __tablename__ = "sheet_columns"

    id: Mapped[int] = mapped_column(primary_key=True)
    group_id: Mapped[int] = mapped_column(
        ForeignKey("groups.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(120))
    kind: Mapped[SheetKind] = mapped_column(EnumStr(SheetKind), default=SheetKind.manual)
    scale: Mapped[SheetScale] = mapped_column(EnumStr(SheetScale), default=SheetScale.pass_fail)
    max_points: Mapped[float] = mapped_column(Float, default=1)
    position: Mapped[int] = mapped_column(Integer, default=0)
    # Для колонки-задания: откуда считать и сколько задач хватает на зачёт.
    # Порог пуст — нужны все задачи задания.
    assignment_id: Mapped[int | None] = mapped_column(
        ForeignKey("assignments.id", ondelete="CASCADE")
    )
    required_solved: Mapped[int | None] = mapped_column(Integer)
    # Занятие, к которому относится колонка. Пусто — работа сама по себе.
    lesson_id: Mapped[int | None] = mapped_column(
        ForeignKey("sheet_lessons.id", ondelete="CASCADE"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class SheetMark(Base):
    """Оценка студента в колонке. Строки нет — работа ещё не оценена.

    Колонки-задания сюда не пишутся: их значение считается из посылок тем же
    правилом, что табло и матрица. Две правды об одном и том же — верный
    способ перестать верить обеим.
    """

    __tablename__ = "sheet_marks"
    __table_args__ = (UniqueConstraint("column_id", "user_id", name="uq_sheet_mark"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    column_id: Mapped[int] = mapped_column(
        ForeignKey("sheet_columns.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    points: Mapped[float | None] = mapped_column(Float)
    passed: Mapped[bool | None] = mapped_column(Boolean)
    attendance: Mapped[Attendance | None] = mapped_column(EnumStr(Attendance))
    comment: Mapped[str | None] = mapped_column(String(500))
    graded_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    graded_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)


# --------------------------------------------------------------- соревнования
#
# Отдельный мир рядом с учебным: свои посылки, своё табло, свои команды.
# Общее — только задачи портала (`Task`) и судья. Посылки соревнования не
# пишутся в `submissions`: оттуда читают лента, табло курса, профиль и зачёт
# (`Cell.counts`), и решённая на соревновании задача молча закрыла бы домашку.


class ContestRules(enum.StrEnum):
    icpc = "icpc"   # решённые задачи, потом штраф по времени и попыткам
    ioi = "ioi"     # баллы за пройденные тесты, лучшая посылка по задаче


class Contest(Base):
    """Соревнование: личное (команда из одного) или командное.

    Задачи открываются не по времени, а по кнопке «Старт»: начало в
    аудитории всегда немного плывёт. `planned_at` — только подпись для
    регистрации, `started_at` ставит кнопка, а `ends_at` считается от неё
    и двигается кнопками «+время» и «Завершить».
    """

    __tablename__ = "contests"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    rules: Mapped[ContestRules] = mapped_column(EnumStr(ContestRules), default=ContestRules.icpc)
    # 1 — личное соревнование: команда из одного человека заводится сама
    # при регистрации, и табло с посылками не знают разницы.
    team_size: Mapped[int] = mapped_column(Integer, default=3)
    duration_min: Mapped[int] = mapped_column(Integer, default=300)
    # За сколько минут до конца участники перестают видеть чужие результаты.
    # 0 — табло живое до конца.
    freeze_min: Mapped[int] = mapped_column(Integer, default=0)
    # Черновик видит только преподаватель: задачи ещё подбираются.
    published: Mapped[bool] = mapped_column(Boolean, default=False)
    planned_at: Mapped[datetime | None] = mapped_column()
    started_at: Mapped[datetime | None] = mapped_column()
    ends_at: Mapped[datetime | None] = mapped_column()
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    problems: Mapped[list[ContestProblem]] = relationship(
        back_populates="contest",
        cascade="all, delete-orphan",
        order_by="ContestProblem.position",
        lazy="selectin",
    )

    @property
    def is_team(self) -> bool:
        return self.team_size != 1

    def phase(self, now: datetime | None = None) -> str:
        """draft → registration → running → finished."""
        if not self.published:
            return "draft"
        if self.started_at is None:
            return "registration"
        if self.ends_at is not None and (now or utcnow()) >= self.ends_at:
            return "finished"
        return "running"

    def frozen(self, now: datetime | None = None) -> bool:
        """Идёт заморозка: последние минуты, до «Завершить»."""
        if not self.freeze_min or self.ends_at is None or self.phase(now) != "running":
            return False
        return (now or utcnow()) >= self.ends_at - timedelta(minutes=self.freeze_min)


class ContestProblem(Base):
    __tablename__ = "contest_problems"
    __table_args__ = (UniqueConstraint("contest_id", "problem_id", name="uq_contest_problem"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    contest_id: Mapped[int] = mapped_column(
        ForeignKey("contests.id", ondelete="CASCADE"), index=True
    )
    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id", ondelete="CASCADE"))
    position: Mapped[int] = mapped_column(Integer, default=0)

    contest: Mapped[Contest] = relationship(back_populates="problems")
    problem: Mapped[Problem] = relationship(lazy="selectin")

    @property
    def letter(self) -> str:
        return letter(self.position)


def letter(position: int) -> str:
    """A, B, … Z, AA, AB — как на табло ICPC."""
    out = ""
    position += 1
    while position:
        position, rest = divmod(position - 1, 26)
        out = chr(ord("A") + rest) + out
    return out


class ContestTeam(Base):
    """Команда. Капитан её заводит и раздаёт код, остальные входят по коду."""

    __tablename__ = "contest_teams"
    __table_args__ = (UniqueConstraint("contest_id", "name", name="uq_contest_team_name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    contest_id: Mapped[int] = mapped_column(
        ForeignKey("contests.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(80))
    captain_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    join_code: Mapped[str] = mapped_column(String(16), unique=True)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    members: Mapped[list[ContestMember]] = relationship(
        back_populates="team",
        cascade="all, delete-orphan",
        order_by="ContestMember.joined_at",
        lazy="selectin",
    )


class ContestMember(Base):
    """Участник команды. `contest_id` повторён, чтобы база сама не пустила
    одного человека в две команды одного соревнования."""

    __tablename__ = "contest_members"
    __table_args__ = (UniqueConstraint("contest_id", "user_id", name="uq_contest_member"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    contest_id: Mapped[int] = mapped_column(ForeignKey("contests.id", ondelete="CASCADE"))
    team_id: Mapped[int] = mapped_column(
        ForeignKey("contest_teams.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    joined_at: Mapped[datetime] = mapped_column(default=utcnow)

    team: Mapped[ContestTeam] = relationship(back_populates="members")
    user: Mapped[User] = relationship(lazy="selectin")


class ContestRun(Base):
    """Посылка в соревновании.

    `practice` ставится в момент сдачи, а не выводится из времени: конец
    двигают кнопкой «+время», и посылка, сделанная до конца, не должна
    задним числом стать дорешиванием. Посылки преподавателя — тоже
    дорешивание: он прорешивает задачи заранее, в табло ему не место.
    """

    __tablename__ = "contest_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    contest_id: Mapped[int] = mapped_column(
        ForeignKey("contests.id", ondelete="CASCADE"), index=True
    )
    # Пусто — дорешивание без команды: после конца решать может любой.
    team_id: Mapped[int | None] = mapped_column(
        ForeignKey("contest_teams.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id", ondelete="CASCADE"))
    language: Mapped[str | None] = mapped_column(String(80))
    code: Mapped[str] = mapped_column(Text, default="")
    verdict: Mapped[str] = mapped_column(String(80))
    accepted: Mapped[bool] = mapped_column(Boolean, default=False)
    # Ошибка компиляции штрафа не даёт — по правилам ICPC.
    compile_error: Mapped[bool] = mapped_column(Boolean, default=False)
    passed_tests: Mapped[int] = mapped_column(Integer, default=0)
    total_tests: Mapped[int] = mapped_column(Integer, default=0)
    practice: Mapped[bool] = mapped_column(Boolean, default=False)
    submitted_at: Mapped[datetime] = mapped_column(default=utcnow, index=True)

    user: Mapped[User] = relationship(lazy="selectin")
    problem: Mapped[Problem] = relationship(lazy="selectin")

    @property
    def score(self) -> float:
        """Баллы IOI: доля пройденных тестов, сотня за задачу."""
        if not self.total_tests:
            return 0.0
        return round(100 * self.passed_tests / self.total_tests, 2)
