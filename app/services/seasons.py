"""Праздничные темы: когда какая включается.

Праздник — это тема плюс украшения смайликами, и живёт он только в свои
даты. Тем, кто тему не выбирал, в праздник праздничная тема ставится сама;
у кого выбрана своя — у аватарки появляется значок праздника, и одно
нажатие включает тему. Праздник прошёл — сохранённый праздничный выбор
больше не действует, и человек возвращается к теме по умолчанию: тыквы
в декабре — уже не праздник, а забытая гирлянда.

Даты — по поясу портала (`DISPLAY_TIMEZONE`), включительно с обоих концов.
Сервер решает, идёт ли праздник, и сообщает это странице атрибутом
`data-season` у <html>; всё остальное делает браузер.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from app.i18n import mark as N_


@dataclass(frozen=True, slots=True)
class Season:
    # Ключ праздника — он же ключ темы в style.css и theme.js.
    key: str
    title: str
    emoji: str
    start: tuple[int, int]   # (месяц, день)
    end: tuple[int, int]
    # Разовый праздник — только в этот год. Без года даты повторялись бы
    # каждый год, а повода через год уже не будет.
    year: int | None = None

    def includes(self, today: date) -> bool:
        if self.year is not None and today.year != self.year:
            return False
        point = (today.month, today.day)
        if self.start <= self.end:
            return self.start <= point <= self.end
        # Праздник через Новый год: декабрь … январь.
        return point >= self.start or point <= self.end


SEASONS: tuple[Season, ...] = (
    Season("halloween", N_("Хэллоуин"), "🎃", (10, 22), (11, 1)),
    Season("newyear", N_("Новый год"), "🎄", (12, 1), (1, 10)),
    # Неделя до праздника и день после: 14-е выпадает и на выходные.
    Season("valentine", N_("День святого Валентина"), "💘", (2, 7), (2, 15)),
    # 12 апреля, неделя до и неделя после.
    Season("cosmos", N_("День космонавтики"), "🚀", (4, 5), (4, 19)),
    # Разовая тема под домашку к выходу GTA VI (19 ноября 2026), до её срока.
    # После 25 ноября 2026 не включится уже никогда; убрать целиком — ключ
    # «vice» в seasons.py, theme.js, base.html, style.css и тестах.
    Season("vice", N_("GTA VI"), "🌴", (11, 19), (11, 25), year=2026),
)

SEASON_KEYS: tuple[str, ...] = tuple(season.key for season in SEASONS)


def current(today: date) -> Season | None:
    for season in SEASONS:
        if season.includes(today):
            return season
    return None


def days_to_new_year(today: date) -> int | None:
    """Сколько полных дней осталось до Нового года — для таблички на гирлянде.

    Сегодняшний день не считается: 2 декабря осталось 29 (с 3-го по 31-е),
    31 декабря — ноль, праздник сегодня ночью. None — Новый год уже
    наступил: в январские дни праздника табличка поздравляет, а не считает.
    Дату передаёт вызывающий — по поясу портала, московскому.
    """
    if today.month != 12:
        return None
    return (date(today.year, 12, 31) - today).days
