# Принципы

То, что проверяют у каждой правки, в какой бы раздел она ни попала. Если
изменение требует нарушить принцип, сначала меняется принцип — отдельным
разговором и отдельным коммитом, а не мимоходом в фиче.

Короткая версия самого хрупкого — в `AGENTS.md`, раздел «Что легко сломать»;
она читается агентом в начале каждой сессии. Меняешь принцип — поправь и её.

---

## Устройство

- **PRI-1** Портал — один процесс FastAPI и база SQLite в томе данных: без
  Postgres, Redis, отдельных воркеров и фронтенд-сборки.
  Почему: портал ставит и обслуживает один преподаватель; каждая лишняя
  служба — ещё одна вещь, которая падает перед контрольной.
  Проверка: вручную — ревью `pyproject.toml`, `Dockerfile` и `docker-compose.yml`

- **PRI-2** Новая зависимость появляется, только когда стандартной библиотеки
  и уже установленного не хватает.
  Проверка: вручную — ревью `pyproject.toml`

- **PRI-3** Интерфейс не ходит ни в один CDN: шрифты, иконки, редактор кода
  и шрифт формул лежат в репозитории вместе с лицензиями.
  Почему: портал работает и в аудитории без интернета.
  Проверка: `tests/test_notebook_view.py::test_formulas_are_drawn_with_a_bundled_math_font`, `tests/test_notebook_view.py::test_the_math_font_is_served_as_a_font`; остальное — вручную, поиском внешних `src`/`href` в шаблонах

- **PRI-4** Скрипты лежат в `app/static`, а строки для них приезжают данными
  через `<script type="application/json">`; инлайнового JavaScript на
  страницах нет.
  Отступления на сегодня: скрипт выбора темы в `base.html` (он обязан
  отработать до первой отрисовки, иначе страница мигает) и обработчики
  `onchange`/`onclick`/`onsubmit` в нескольких шаблонах, в том числе
  `confirm` с переведённой строкой прямо в разметке.
  Проверка: `tests/test_i18n.py::test_scripts_get_translated_strings` — строки доезжают до скриптов; отсутствие инлайнового кода — вручную, теста нет

## Одно правило — одно место

- **PRI-5** Зачёт по задаче задания считается в одном месте — `Cell.counts`
  в `app/services/progress.py`. Табло, матрица преподавателя, профиль,
  выгрузка и MCP спрашивают у него, а не считают сами.
  Почему: иначе на разных страницах разные цифры, и цифрам перестают верить.
  Проверка: `tests/test_mcp.py::test_progress_matrix_counts_like_the_site`, `tests/test_mcp.py::test_solved_problem_counts_for_the_student_as_on_the_site`, `tests/test_mcp.py::test_student_overview_counts_like_the_matrix`, `tests/test_solutions.py::test_rejection_reaches_the_leaderboard`

- **PRI-6** Доступ студента к заданию решается в одном месте —
  `may_see_assignment` (и `assignments_for_user` с тем же правилом для
  списка): у него спрашивают страница задания, присланные решения и MCP.
  Отступления на сегодня: табло и лента сами сверяют начало задания, задачи
  открываются по своему `tasks.may_open` — меняешь правило доступа, проверь
  и их.
  Проверка: `tests/test_web.py::test_an_assignment_for_everyone_opens_for_any_student`, `tests/test_assignment_window.py::test_a_task_of_a_future_exam_does_not_open_by_link`, `tests/test_mcp.py::test_student_sees_own_assignment_but_not_another_group`

- **PRI-7** У страницы и у нейросети одни правила: инструмент MCP — тонкая
  обёртка над тем же сервисом из `app/services`, что зовёт страница.
  Правило, живущее в обработчике формы, сначала выносится в сервис.
  Проверка: `tests/test_mcp.py::test_teacher_creates_a_set_the_same_way_as_the_form`, `tests/test_contests.py::test_teacher_sets_up_a_contest_through_mcp_like_on_the_page`, `tests/test_similarity.py::test_the_ai_gets_the_same_pairs_as_the_page`

## Данные студентов

- **PRI-8** Закрытые тесты не покидают портал — ни вводом, ни ответом, ни
  выводом решения, ни потоком ошибок, ни через MCP.
  Почему: `print(input(), file=sys.stderr)` выдал бы тест целиком.
  Проверка: `tests/test_tasks.py::test_task_page_hides_closed_tests`, `tests/test_tasks.py::test_a_failed_closed_test_shows_only_its_verdict`, `tests/test_tasks.py::test_the_judge_never_returns_stderr_of_a_closed_test`, `tests/test_mcp.py::test_student_gets_open_tests_but_never_closed_ones`

- **PRI-9** Код студента не теряется: любой путь отказа (судья молчит,
  попытки кончились, слишком длинный ввод) возвращает страницу с его кодом.
  Проверка: `tests/test_tasks.py::test_code_stays_in_the_editor_when_the_judge_is_down`, `tests/test_tasks.py::test_submit_without_judge_saves_code_and_spends_attempt`

- **PRI-10** Решения преподавателя студентам не видны — ни в ленте, ни в
  табло, ни в профиле.
  Почему: преподаватель прорешивает задачи контрольной заранее.
  Проверка: `tests/test_feed.py::test_teachers_never_appear_in_the_feed`, `tests/test_leaderboard.py::test_teachers_stay_out_of_the_ranking`, `tests/test_web.py::test_a_teacher_profile_does_not_show_students_what_was_solved`

- **PRI-11** Портал не просит у студентов сессионные куки площадок: кука
  даёт полный доступ к аккаунту. Чего без неё не достать — того у портала нет.
  Проверка: `tests/test_feed.py::test_leetcode_item_has_no_submission_link`; в остальном — вручную, ревью `app/platforms`

## Открытая копия

- **PRI-12** Содержимое конкретного вуза не лежит в исходниках: логотип —
  в томе данных, материалы курса — в `course/`, адреса и люди стенда — в
  навыках `msu-*`. Без них портал работает, а разделы просто скрываются.
  Проверка: `tests/test_agent_files.py::test_public_agent_files_do_not_give_away_the_instance`, `tests/test_agent_files.py::test_publishing_drops_only_instance_skills`, `tests/test_pages_smoke.py::test_portal_without_logo_and_course_works_and_hides_the_course`

- **PRI-13** Интерфейс переводится: строка оборачивается в `_("…")`,
  константа модуля — в `N_("…")`; словари всех языков покрывают одни и те же
  строки, подстановки и формы множественного числа не теряются.
  Проверка: `tests/test_i18n.py::test_catalogs_cover_the_same_strings`, `tests/test_i18n.py::test_placeholders_survive_translation`, `tests/test_i18n.py::test_plural_forms_match_the_language`

## Эксплуатация

- **PRI-14** Схема базы, которую создают миграции, совпадает с моделями.
  Миграция на проде необратима: откат кода не откатывает схему.
  Проверка: `tests/test_migrations.py::test_migrations_create_the_same_tables`, `tests/test_migrations.py::test_check_constraints_match_the_models`

- **PRI-15** Портал не стартует с ключом сессий по умолчанию, если это не
  разрешено явно.
  Почему: ключ по умолчанию в проде — подделываемые сессии.
  Проверка: `tests/test_web.py::test_startup_refuses_default_secret`, `tests/test_web.py::test_startup_allows_default_secret_when_explicitly_permitted`

- **PRI-16** Отправка в Telegram не мешает основному действию: если Telegram
  недоступен или отказал, объявление, задание или материал всё равно
  публикуется.
  Сейчас это держится на том, что запись сохраняется до рассылки, а клиент
  Telegram глотает сетевые ошибки и отказы.
  Проверка: `tests/test_notify_buttons.py::test_refused_button_is_retried_without_it`, `tests/test_notify_files.py::test_lost_file_still_sends_a_link`, `tests/test_notify.py::test_publishing_goes_through_when_telegram_fails`

## Как пишется код

- **PRI-17** Русский язык в коде, комментариях, коммитах и спеке.
  Комментарий объясняет причину, а не действие.
  Проверка: вручную — ревью

- **PRI-18** Тест формулирует правило: имя — утверждение, а не «проверка
  функции X». Новый тест сначала падает на старом коде — иначе он ничего не
  ловит.
  Проверка: вручную — ревью
