# Вход, роли и доступ

Кто может войти, кем он становится и что ему видно. Как настроить вход —
в [«Вход и аккаунты»](../login.md), как закрыть раздел — в
[«Настройке»](../configuration.md#видимость-разделов).

Роли две: **студент** и **преподаватель**. Режим администратора — не роль,
а то, что преподаватель включает себе сам, чтобы увидеть настройки портала.

---

## Вход

- **ACC-1** Пока человек не вошёл, страницы портала отправляют его на вход.
  Без входа открыты только шаги входа, проверка живости, статика, выбор языка
  и машинные адреса по токену (`/mcp`, `/ingest`).
  Проверка: `tests/test_web.py::test_anonymous_is_sent_to_login`, `tests/test_course.py::test_anonymous_is_not_let_in`, `tests/test_web.py::test_healthz`

- **ACC-2** Где бот Telegram не настроен, портал не упоминает Telegram ни на
  странице входа, ни на странице аккаунтов.
  Проверка: `tests/test_web.py::test_login_page_without_bot_is_silent_about_telegram`, `tests/test_web.py::test_accounts_page_without_bot_hides_telegram`, `tests/test_web.py::test_login_page_wires_telegram_script`

- **ACC-3** Где вход через OpenID Connect не настроен, кнопки входа нет,
  а начало входа по прямому адресу отклоняется.
  Проверка: `tests/test_oidc.py::test_login_button_visible_only_when_configured`, `tests/test_oidc.py::test_start_refused_when_not_configured`

- **ACC-4** Когда провайдер OpenID Connect возвращает человека, портал
  сверяет `state`, `nonce` и PKCE и при расхождении отказывает во входе;
  ошибку провайдера показывает человеку.
  Проверка: `tests/test_oidc.py::test_state_mismatch_is_rejected`, `tests/test_oidc.py::test_nonce_mismatch_is_rejected`, `tests/test_oidc.py::test_pkce_challenge_matches_verifier`, `tests/test_oidc.py::test_provider_error_is_shown`

- **ACC-5** Когда человек входит через OpenID Connect, портал находит его по
  `sub`, а роль преподавателя даёт по группе провайдера; без этой группы
  человек — студент.
  Проверка: `tests/test_oidc.py::test_full_flow_creates_user_and_maps_teacher_group`, `tests/test_oidc.py::test_second_login_reuses_user_by_sub`, `tests/test_oidc.py::test_student_without_group_stays_student`

- **ACC-6** Вход по имени без Telegram и OIDC работает, только где он включён
  явно (`DEV_LOGIN_ENABLED`); по умолчанию его нет.
  Проверка: `tests/test_web.py::test_dev_login_disabled_by_default`, `tests/test_web.py::test_dev_login_creates_user_with_role`

- **ACC-7** Когда в портал входит самый первый человек, он становится
  преподавателем.
  Почему: переключатель ролей лежит за ролью преподавателя — без этого портал
  заперт.
  Проверка: `tests/test_web.py::test_first_user_becomes_teacher`

- **ACC-8** Когда человек выходит, сессия очищается.
  Проверка: `tests/test_web.py::test_logout_clears_session`

## Способы входа одного человека

- **ACC-9** Когда вошедший привязывает Telegram или учётную запись вуза,
  следующий вход этим способом попадает в ту же учётку.
  Проверка: `tests/test_account_linking.py::test_telegram_links_to_existing_account`, `tests/test_account_linking.py::test_telegram_login_after_linking_lands_in_same_account`, `tests/test_account_linking.py::test_oidc_links_to_existing_account`, `tests/test_account_linking.py::test_accounts_page_shows_both_methods`

- **ACC-10** Если Telegram уже привязан к другой учётке или код привязки
  пришёл из другого браузера, то портал привязку не делает.
  Почему: чужой код не должен цеплять Telegram к учётке, которая его не
  запрашивала.
  Проверка: `tests/test_account_linking.py::test_telegram_already_used_by_someone_else`, `tests/test_account_linking.py::test_link_code_useless_in_another_browser`

- **ACC-11** Способ входа отвязывается, только пока остаётся другой; учётная
  запись вуза не отвязывается никогда.
  Почему: она и есть подтверждение студенчества — отвязав её, человек остался
  бы в группах неподтверждённым.
  Проверка: `tests/test_account_linking.py::test_unlink_works_when_another_method_remains`, `tests/test_account_linking.py::test_telegram_stays_until_the_university_account_is_linked`, `tests/test_account_linking.py::test_university_account_cannot_be_unlinked`

- **ACC-12** Где настроен вход через учётную запись вуза, студент без неё не
  вступает в группу, не считается участником заданий «всем» (матрица, табло)
  и не попадает на табло. Видеть такое задание ему это не мешает.
  Почему: Telegram подтверждает только Telegram, а не студенчество.
  Проверка: `tests/test_account_linking.py::test_unconfirmed_user_cannot_join_a_group`, `tests/test_account_linking.py::test_unconfirmed_user_is_not_a_club_member`

## Имя и аватарка

- **ACC-13** Человек меняет своё имя; пустое и чужое занятое имя
  отклоняются. Преподаватель меняет имя студента, студент чужое — нет.
  Проверка: `tests/test_web.py::test_user_renames_self`, `tests/test_web.py::test_empty_name_rejected`, `tests/test_web.py::test_duplicate_name_rejected`, `tests/test_web.py::test_student_cannot_rename_someone_else`, `tests/test_web.py::test_teacher_renames_student`, `tests/test_web.py::test_rename_form_hidden_from_outsiders`

- **ACC-14** Имя из учётной записи вуза хранится отдельно от ника и
  переживает переименование. Преподаватель видит оба имени, одногруппники —
  только ник; выгрузка задания идёт по имени из вуза.
  Проверка: `tests/test_official_name.py::test_the_university_name_survives_a_rename_and_follows_the_account`, `tests/test_official_name.py::test_a_login_without_a_real_name_leaves_the_official_name_empty`, `tests/test_official_name.py::test_teacher_sees_both_names_and_classmates_only_the_nick`, `tests/test_official_name.py::test_the_assignment_export_goes_by_the_university_name`

- **ACC-15** Аватарка — Gravatar по sha256 от почты без пробелов в нижнем
  регистре; почту меняет только её владелец, мусор отклоняется.
  Проверка: `tests/test_web.py::test_gravatar_url_is_sha256_of_trimmed_lowercased_email`, `tests/test_web.py::test_student_sets_and_clears_own_gravatar`, `tests/test_web.py::test_gravatar_rejects_junk_and_other_people`

## Роли и режим администратора

- **ACC-16** Студент не открывает страниц преподавателя.
  Проверка: `tests/test_web.py::test_student_cannot_open_teacher_pages`

- **ACC-17** Настройки портала — судья, модель, видимость разделов, роли,
  обслуживание каталога — открываются и меняются только в режиме
  администратора; без режима их нет ни в рейке, ни по адресу.
  Проверка: `tests/test_admin_mode.py::test_teacher_without_admin_mode_is_refused_a_settings_page`, `tests/test_admin_mode.py::test_teacher_without_admin_mode_cannot_change_settings`, `tests/test_admin_mode.py::test_closing_a_section_without_admin_mode_changes_nothing`, `tests/test_admin_mode.py::test_role_is_not_granted_without_admin_mode`, `tests/test_admin_mode.py::test_admin_mode_opens_every_settings_page`, `tests/test_admin_mode.py::test_admin_mode_grants_the_role`, `tests/test_pages_smoke.py::test_admin_page_opens_in_admin_mode`

- **ACC-18** Режим администратора включает себе любой преподаватель и никто
  другой; по умолчанию он выключен, и выключение снова прячет настройки.
  Почему: это порядок на экране, а не права — каждодневной работе настройки
  только мешают.
  Проверка: `tests/test_admin_mode.py::test_settings_are_out_of_sight_by_default`, `tests/test_admin_mode.py::test_admin_mode_shows_the_settings`, `tests/test_admin_mode.py::test_switching_admin_mode_off_closes_the_settings_again`, `tests/test_admin_mode.py::test_student_cannot_switch_admin_mode_on`, `tests/test_admin_mode.py::test_role_button_appears_only_in_admin_mode`, `tests/test_admin_mode.py::test_admin_mode_leaves_the_student_view`, `tests/test_web.py::test_admin_mode_adds_settings_to_the_rail`

- **ACC-19** Преподаватель может смотреть на портал глазами студента: пропадают
  кнопки жюри, лента и табло показывают то же, что студенту. Права при этом
  не меняются. Любой переключатель взгляда возвращает только на адреса
  портала.
  Проверка: `tests/test_web.py::test_teacher_can_look_through_student_eyes`, `tests/test_web.py::test_student_view_hides_teacher_buttons`, `tests/test_web.py::test_switch_returns_only_to_own_paths`, `tests/test_mcp.py::test_teacher_looking_as_a_student_sees_the_student_page`, `tests/test_web.py::test_student_eyes_show_the_student_feed_and_board_but_keep_teacher_rights`

- **ACC-20** В рейке у преподавателя его работа — группы, задания, проверка
  решений со счётчиком непроверенного; у студента — его страницы и ничего
  скрытого.
  Проверка: `tests/test_web.py::test_rail_differs_for_teacher_and_student`, `tests/test_web.py::test_teacher_rail_shows_daily_work_and_hides_the_showcase`, `tests/test_web.py::test_student_rail_has_nothing_hidden`, `tests/test_web.py::test_pending_reviews_show_up_in_the_rail`

## Группы

- **ACC-21** Студент вступает в группу по коду от преподавателя; неверный код
  отклоняется. Групп у студента может быть несколько.
  Проверка: `tests/test_web.py::test_teacher_creates_group_and_student_joins`, `tests/test_web.py::test_join_with_wrong_code_is_rejected`, `tests/test_web.py::test_student_can_be_in_several_groups`

- **ACC-22** Студент выходит из своей группы после страницы-предупреждения и
  возвращается по тому же коду. Посылки и присланный код остаются; задания
  группы и место в её табло пропадают и возвращаются при повторном
  вступлении — прогресс считается заново. Выход из чужой группы ничего не
  меняет.
  Проверка: `tests/test_web.py::test_student_leaves_a_group_and_can_come_back`, `tests/test_web.py::test_leaving_a_foreign_group_changes_nothing`

- **ACC-23** Преподаватель добавляет студента в группу и убирает из одной
  группы, не трогая другие; повторное добавление безвредно. Студент чужой
  состав не меняет.
  Проверка: `tests/test_web.py::test_teacher_adds_a_student_to_a_group`, `tests/test_web.py::test_adding_the_same_student_twice_is_harmless`, `tests/test_web.py::test_teacher_removes_student_from_one_group_only`, `tests/test_web.py::test_student_cannot_remove_anyone`, `tests/test_web.py::test_student_cannot_add_anyone_to_a_group`

- **ACC-24** Закреплённая преподавателем группа открывается по умолчанию на
  панели, в табло и в ленте.
  Проверка: `tests/test_web.py::test_teacher_pins_a_group_to_the_panel`, `tests/test_leaderboard.py::test_pinned_group_opens_by_default`, `tests/test_feed.py::test_feed_opens_on_the_pinned_group`

## Кому видно задание

- **ACC-25** Студент видит задание, выданное ему лично, его группе или всем;
  чужое задание не открывается и по ссылке. Преподавателя проверка доступа
  пропускает.
  Проверка: `tests/test_web.py::test_assignment_hidden_from_outsiders`, `tests/test_web.py::test_an_assignment_for_everyone_opens_for_any_student`, `tests/test_mcp.py::test_student_sees_own_assignment_but_not_another_group`, `tests/test_web.py::test_group_assignment_opens_for_the_group_and_the_teacher_only`

- **ACC-26** Пока задание не началось, студент его не видит нигде: ни в
  списке, ни по ссылке, ни в табло, ни в ленте, ни у нейросети; задачи такого
  задания не открываются, а сообщение в Telegram ждёт начала.
  Почему: начало задания — момент, когда его видят студенты. Контрольную
  выдают заранее, и любое из этих мест выдало бы её раньше времени.
  Проверка: `tests/test_assignment_window.py::test_a_future_exam_is_invisible_to_students_until_it_starts`, `tests/test_assignment_window.py::test_a_task_of_a_future_exam_does_not_open_by_link`, `tests/test_assignment_window.py::test_a_future_exam_is_not_counted_as_assigned_on_the_leaderboard`, `tests/test_assignment_window.py::test_telegram_waits_for_the_start`

- **ACC-27** Своя задача портала, не входящая ни в одно задание, открыта
  студентам для тренировки.
  Проверка: `tests/test_assignment_window.py::test_a_task_in_no_assignment_stays_open_for_practice`

## Видимость разделов

- **ACC-28** Пока раздел никто не закрыл, он открыт; неизвестный разделу
  флаг тоже считается открытым.
  Проверка: `tests/test_features.py::test_sections_are_open_until_someone_closes_them`, `tests/test_features.py::test_flag_defaults_to_open_for_unknown_section`

- **ACC-29** В режиме администратора раздел закрывается отдельно для
  студентов и для преподавателей. Закрытый для
  студентов раздел остаётся у преподавателя, отмеченный пунктиром и
  пояснением; закрытый для преподавателей — оставляет доступным переключатель,
  чтобы раздел можно было вернуть. Студент переключатели не трогает.
  Проверка: `tests/test_features.py::test_teacher_closes_materials_for_students_only`, `tests/test_features.py::test_teacher_is_told_when_a_page_is_closed_to_students`, `tests/test_features.py::test_closing_for_teachers_leaves_the_switch_reachable`, `tests/test_features.py::test_student_cannot_touch_the_switches`, `tests/test_contests.py::test_teacher_sees_a_section_closed_to_students_dashed`

- **ACC-30** Разделы, которые ещё обкатываются, — ведомость и соревнования —
  закрыты для студентов, пока преподаватель их не откроет.
  Проверка: `tests/test_sheet.py::test_the_section_starts_closed_for_students`, `tests/test_contests.py::test_contest_section_is_closed_to_students_until_teacher_opens_it`

## Ошибки

- **ACC-31** Если в адресе неверный параметр, портал показывает страницу
  с объяснением, а не JSON.
  Проверка: `tests/test_web.py::test_bad_parameter_shows_a_page_not_json`, `tests/test_pages_smoke.py::test_every_filter_option_works`
