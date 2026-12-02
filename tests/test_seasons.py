"""Праздничные темы: когда включаются и как их предлагают."""

from __future__ import annotations

from datetime import date

import pytest

from app.services import seasons


@pytest.mark.parametrize(("day", "key"), [
    (date(2026, 10, 21), None),
    (date(2026, 10, 22), "halloween"),
    (date(2026, 10, 31), "halloween"),
    (date(2026, 11, 1), "halloween"),
    (date(2026, 11, 2), None),
    (date(2026, 11, 18), None),
    (date(2026, 11, 19), "vice"),
    (date(2026, 11, 25), "vice"),
    (date(2026, 11, 26), None),
    (date(2026, 11, 30), None),
    (date(2026, 12, 1), "newyear"),
    (date(2026, 12, 31), "newyear"),
    (date(2027, 1, 10), "newyear"),
    (date(2027, 1, 11), None),
    (date(2027, 2, 6), None),
    (date(2027, 2, 7), "valentine"),
    (date(2027, 2, 14), "valentine"),
    (date(2027, 2, 15), "valentine"),
    (date(2027, 2, 16), None),
    (date(2027, 4, 4), None),
    (date(2027, 4, 5), "cosmos"),
    (date(2027, 4, 12), "cosmos"),
    (date(2027, 4, 19), "cosmos"),
    (date(2027, 4, 20), None),
])
def test_holidays_have_their_dates_inclusive(day, key):
    season = seasons.current(day)
    assert (season.key if season else None) == key


@pytest.mark.parametrize("day", [date(2025, 11, 20), date(2027, 11, 20), date(2030, 11, 19)])
def test_the_one_off_gta_theme_never_comes_back(day):
    """Тема GTA VI — под одну домашку: в другие годы в те же даты её нет."""
    assert seasons.current(day) is None


@pytest.mark.parametrize(("day", "days"), [
    (date(2026, 12, 1), 30),
    (date(2026, 12, 2), 29),
    (date(2026, 12, 30), 1),
    (date(2026, 12, 31), 0),
    (date(2027, 1, 1), None),
    (date(2027, 1, 10), None),
])
def test_the_new_year_sign_counts_full_days_left_not_today(day, days):
    """2 декабря до Нового года 29 полных дней, а не 30: сегодняшний уже идёт."""
    assert seasons.days_to_new_year(day) == days


async def _login(client):
    await client.post("/login/dev", data={"name": "Аня"})


# Подменяем сам календарь, а не глобал шаблонов: Jinja кэширует
# импортированный модуль меню тем вместе с тем, что видела при импорте.
@pytest.fixture
def halloween(monkeypatch):
    real = seasons.current
    monkeypatch.setattr(seasons, "current", lambda today: real(date(2026, 10, 31)))


@pytest.fixture
def no_holiday(monkeypatch):
    real = seasons.current
    monkeypatch.setattr(seasons, "current", lambda today: real(date(2026, 11, 15)))


async def test_in_a_holiday_the_page_offers_its_theme(session, client, halloween):
    await _login(client)
    page = (await client.get("/")).text
    assert '<html lang="ru" data-season="halloween">' in page
    # Значок у аватарки — и в рейке, и на телефоне; виден он только тем,
    # у кого своя тема, — это решает скрипт, поэтому в разметке он скрыт.
    assert page.count('data-season-btn hidden') == 2
    assert page.count('data-theme-set="halloween"') >= 3      # + пункт в меню тем
    assert "Хэллоуин" in page


async def test_outside_a_holiday_there_is_no_trace_of_it(session, client, no_holiday):
    await _login(client)
    page = (await client.get("/")).text
    assert "data-season" not in page.split("<head>")[0]
    assert "data-season-btn" not in page
    assert 'data-theme-set="halloween"' not in page


async def test_new_year_hangs_toys_and_counts_the_days(session, client, monkeypatch):
    """Игрушки на ниточках и табличка с отсчётом — только в Новый год; в
    январе табличка поздравляет. Видны они в своей теме — это решает CSS."""
    real_current, real_days = seasons.current, seasons.days_to_new_year
    monkeypatch.setattr(seasons, "current", lambda today: real_current(date(2026, 12, 2)))
    monkeypatch.setattr(seasons, "days_to_new_year", lambda today: real_days(date(2026, 12, 2)))
    await _login(client)
    page = (await client.get("/")).text
    assert 'class="ny-toys" aria-hidden="true"' in page
    assert "29 дней до Нового года" in page

    monkeypatch.setattr(seasons, "days_to_new_year", lambda today: real_days(date(2026, 12, 31)))
    page = (await client.get("/")).text
    assert "Новый год — сегодня ночью!" in page and "до Нового года" not in page

    monkeypatch.setattr(seasons, "days_to_new_year", lambda today: real_days(date(2027, 1, 2)))
    page = (await client.get("/")).text
    assert "С Новым годом!" in page and "до Нового года" not in page


async def test_other_holidays_hang_no_new_year_toys(session, client, halloween):
    await _login(client)
    assert "ny-toys" not in (await client.get("/")).text


async def test_login_page_gets_the_holiday_too(session, client, halloween):
    """На странице входа рейки нет, но тема и гирлянда — общие для всего сайта."""
    page = (await client.get("/login")).text
    assert 'data-season="halloween"' in page
