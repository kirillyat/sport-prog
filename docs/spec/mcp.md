# Портал для нейросетей (MCP)

Портал отвечает по MCP на `/mcp`; инструменты — в `app/mcp/tools.py`.
Каждый инструмент — обёртка над тем же сервисом, что зовёт страница
([PRI-7](principles.md)), поэтому здесь только то, что относится к самому
каналу: ключи, права и протокол. Как добавить инструмент — навык `mcp`.

---

## Ключи

- **MCP-1** Запрос без ключа отклоняется; кука сессии сайта ключом не
  является; отозванный ключ перестаёт работать сразу.
  Проверка: `tests/test_mcp.py::test_request_without_a_key_is_refused`, `tests/test_mcp.py::test_site_session_cookie_is_not_a_key`, `tests/test_mcp.py::test_revoked_key_stops_working`

- **MCP-2** Ключ показывается один раз, при выпуске; в базе хранится только
  его отпечаток.
  Проверка: `tests/test_mcp.py::test_new_key_is_shown_once`, `tests/test_mcp.py::test_key_is_stored_only_as_a_fingerprint`

- **MCP-3** Студент не выпускает ключ на запись ни кнопкой, ни подделанной
  формой.
  Проверка: `tests/test_mcp.py::test_student_cannot_issue_a_key_that_writes`, `tests/test_mcp.py::test_student_form_cannot_smuggle_in_a_write_key`

## Права

- **MCP-4** Роль берётся у владельца ключа при каждом запросе: студент видит
  только студенческие инструменты, а снятая роль преподавателя снимает и его
  инструменты.
  Проверка: `tests/test_mcp.py::test_student_sees_only_student_tools`, `tests/test_mcp.py::test_demoted_teacher_key_loses_teacher_tools`

- **MCP-5** Студенту по MCP — только своё и только чтение: свои задания,
  свои оценки, открытые тесты, но не закрытые и не чужая группа.
  Проверка: `tests/test_mcp.py::test_student_sees_own_assignment_but_not_another_group`, `tests/test_mcp.py::test_student_sees_own_grades_and_nobody_elses`, `tests/test_mcp.py::test_student_gets_open_tests_but_never_closed_ones`, `tests/test_mcp.py::test_solved_problem_counts_for_the_student_as_on_the_site`

- **MCP-6** Ключ преподавателя только на чтение ничего на портале не меняет:
  ни списки, ни задания, ни сообщения.
  Проверка: `tests/test_mcp.py::test_read_only_teacher_key_cannot_change_the_portal`, `tests/test_assignment_window.py::test_the_ai_removes_problems_only_with_a_writing_key`, `tests/test_messages.py::test_the_ai_posts_only_with_a_writing_key`

- **MCP-7** Когда раздел закрыт для роли, его инструменты пропадают у ключей
  этой роли, а закрытый раздел «MCP» отключает её ключи совсем.
  Почему: удобно на время контрольной.
  Проверка: `tests/test_mcp.py::test_closing_the_section_cuts_off_student_keys`, `tests/test_mcp.py::test_closed_section_hides_its_tools_from_that_role`, `tests/test_mcp.py::test_ai_section_can_be_hidden_from_students`, `tests/test_mcp.py::test_closing_the_section_for_teachers_cuts_off_their_keys_too`

## Действия от имени преподавателя

- **MCP-8** Задание «всем» и объявление «всем» нейросеть делает, только если
  это сказано явно; пустой адресат — ошибка, а не «всем».
  Почему: в форме пустое «Кому» значит «всем», а от модели такого
  молчаливого смысла не принимаем.
  Проверка: `tests/test_mcp.py::test_assignment_is_not_issued_to_everyone_by_accident`, `tests/test_mcp.py::test_announcement_is_not_sent_to_everyone_by_accident`

- **MCP-9** Дедлайн нейросеть отодвигает (только вперёд, как на странице —
  [SCR-9](scoring.md)) или снимает, только когда это сказано явно, и сразу у всех названных заданий или ни у одного; предпросмотр
  показывает прибавку зачётов и ничего не пишет. Правка задания сохраняет
  то, что не передано.
  Проверка: `tests/test_mcp.py::test_deadline_is_moved_or_removed_only_when_said_explicitly`, `tests/test_mcp.py::test_deadline_moves_for_all_assignments_or_for_none`, `tests/test_mcp.py::test_deadline_preview_shows_gained_credits_and_writes_nothing`, `tests/test_mcp.py::test_edit_assignment_keeps_what_was_not_passed`

- **MCP-10** Отклонить код нейросеть может только с причиной, и отклонение
  снимает зачёт, как на странице ([SCR-13](scoring.md)).
  Проверка: `tests/test_mcp.py::test_rejected_code_needs_a_reason_and_removes_the_credit`

- **MCP-11** Предпросмотр выдачи предупреждает о задачах, которые у группы
  уже были; поиск по каталогу ищет метку целиком; студент находится по имени
  в любом регистре; решения на проверку — только студентов.
  Проверка: `tests/test_mcp.py::test_preview_warns_about_problems_the_group_already_had`, `tests/test_mcp.py::test_search_finds_problems_by_whole_tag`, `tests/test_mcp.py::test_student_is_found_by_name_in_any_case`, `tests/test_mcp.py::test_solutions_for_review_include_students_but_not_the_teacher`

- **MCP-12** Ошибка инструмента и неверные аргументы возвращаются модели
  объяснением, а не падением.
  Проверка: `tests/test_mcp.py::test_assignment_errors_come_back_to_the_model`, `tests/test_mcp.py::test_bad_arguments_are_explained_not_crashed`

## Протокол

- **MCP-13** Сервер понимает оба поколения протокола: клиентов с
  рукопожатием `initialize` и без него. Неподдерживаемая версия получает
  список поддерживаемых; запрос, у которого заголовки расходятся с телом,
  отклоняется.
  Проверка: `tests/test_mcp.py::test_legacy_client_shakes_hands_and_calls_tools`, `tests/test_mcp.py::test_legacy_client_with_unknown_version_gets_the_newest_legacy_one`, `tests/test_mcp.py::test_modern_client_needs_no_handshake`, `tests/test_mcp.py::test_modern_request_whose_headers_disagree_with_the_body_is_refused`, `tests/test_mcp.py::test_modern_header_with_non_ascii_name_is_decoded`, `tests/test_mcp.py::test_unsupported_modern_version_names_the_supported_ones`

- **MCP-14** Страница чужого сайта до `/mcp` не достаёт; потокового канала
  сервер не предлагает.
  Проверка: `tests/test_mcp.py::test_page_from_another_site_cannot_reach_the_endpoint`, `tests/test_mcp.py::test_stream_endpoint_is_not_offered`

## Раздел «MCP»

- **MCP-15** Раздел «MCP» перечисляет то, что может роль, и не обещает
  инструментов закрытого раздела; у каждого инструмента — объяснение для
  людей, у всего, что копируют, — кнопка копирования. Преподаватель в режиме
  студента видит студенческую страницу. Пункт «MCP» неделю помечен как новый.
  Проверка: `tests/test_mcp.py::test_ai_page_lists_what_the_role_can_do`, `tests/test_mcp.py::test_ai_page_does_not_promise_tools_of_a_closed_section`, `tests/test_mcp.py::test_every_tool_explains_itself_to_people`, `tests/test_mcp.py::test_what_people_copy_has_a_copy_button`, `tests/test_mcp.py::test_teacher_looking_as_a_student_sees_the_student_page`, `tests/test_mcp.py::test_new_badge_hangs_for_a_week_and_then_goes`
