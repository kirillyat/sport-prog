# Свои задачи и судья

Задачи, которые живут на самом портале: условие, открытые и закрытые тесты,
проверка judge0, редактор кода. Как собрать архив — навык `task-set`,
как провести на них контрольную — [EXAM.md](../../EXAM.md).

---

## Архив задач

- **TSK-1** Набор загружается архивом: у задачи читаются название и
  ограничения; задача без открытых тестов или без файла ответа отклоняется.
  Повторная загрузка заменяет тесты, а не дописывает.
  Проверка: `tests/test_tasks.py::test_archive_reads_title_and_limits`, `tests/test_tasks.py::test_archive_without_open_tests_is_refused`, `tests/test_tasks.py::test_archive_without_answer_file_is_refused`, `tests/test_tasks.py::test_upload_replaces_tests_instead_of_adding`, `tests/test_tasks.py::test_teacher_uploads_a_set`

- **TSK-2** Открытый тест весит не больше 256 КБ, закрытый — не больше
  мегабайта.
  Почему: открытый тест показывается всем на странице, закрытый — нет, а
  задачам с n = 5·10⁴ не хватало 256 КБ.
  Проверка: `tests/test_tasks.py::test_a_closed_test_may_weigh_up_to_a_megabyte_and_an_open_one_cannot`

- **TSK-3** Своя задача попадает в список с приставкой `task:` (голый слаг
  считается задачей LeetCode) и открывается на портале из задания.
  Проверка: `tests/test_tasks.py::test_own_task_goes_into_a_problem_set_by_prefix`, `tests/test_tasks.py::test_own_task_in_an_assignment_opens_on_the_portal`

## Страница задачи и сдача

- **TSK-4** Страница задачи показывает условие и открытые тесты; закрытых на
  ней нет. Ввод примера копируется одним нажатием.
  Проверка: `tests/test_tasks.py::test_task_page_hides_closed_tests`, `tests/test_tasks.py::test_example_input_is_copied_in_one_click`

- **TSK-5** Студент пишет решение прямо в редакторе; поле с кодом лежит
  внутри формы, а кнопки отправляют его сами.
  Проверка: `tests/test_tasks.py::test_the_editor_is_sent_by_the_buttons_themselves`, `tests/test_tasks.py::test_the_editor_unfolds_together_with_its_buttons_and_result`, `tests/test_editor.py::test_editor_grows_with_the_code`, `tests/test_editor.py::test_shortcuts_are_bound_and_shown`

- **TSK-6** Если судья не ответил, то код остаётся в редакторе. Где судья не
  подключён, код принимается и тратит попытку, но вердикт не выдумывается.
  Проверка: `tests/test_tasks.py::test_code_stays_in_the_editor_when_the_judge_is_down`, `tests/test_tasks.py::test_submit_without_judge_saves_code_and_spends_attempt`

- **TSK-7** Попыток по умолчанию десять; кончились — сдача не принимается.
  Прогон на открытых тестах попытку не тратит.
  Проверка: `tests/test_tasks.py::test_students_get_ten_attempts_by_default`, `tests/test_tasks.py::test_attempts_run_out`, `tests/test_tasks.py::test_running_open_tests_does_not_spend_an_attempt`

- **TSK-8** У студента одновременно идёт не больше одного прогона; огромная
  вставка отклоняется до того, как попадёт к судье.
  Почему: десять нажатий подряд заняли бы десять воркеров судьи на всю
  группу, а мегабайт из буфера уехал бы к судье столько раз, сколько тестов.
  Проверка: `tests/test_tasks.py::test_one_run_at_a_time_per_student`, `tests/test_tasks.py::test_a_huge_paste_is_refused_before_the_judge_sees_it`

- **TSK-9** Студент пишет на языке из разрешённых преподавателем; без выбора —
  Python. Язык вне списка к судье не уходит, а разрешить можно только то, что
  судья умеет.
  Проверка: `tests/test_integrations.py::test_without_a_choice_students_write_python_as_before`, `tests/test_integrations.py::test_student_submits_in_a_language_the_teacher_allowed`, `tests/test_integrations.py::test_a_language_outside_the_list_is_not_sent_to_the_judge`, `tests/test_integrations.py::test_teacher_allows_only_languages_the_judge_offers`

## Вердикт

- **TSK-10** Принятая сдача отмечается решённой и говорит, что пройдены все
  тесты; дальше зачёт идёт по общему правилу ([SCR-6](scoring.md)).
  Проверка: `tests/test_tasks.py::test_accepted_submission_counts_as_solved`, `tests/test_tasks.py::test_accepted_submission_says_all_tests_passed`

- **TSK-11** На проваленном открытом тесте студент видит ввод, ожидаемый
  ответ и вывод решения; на закрытом — только вердикт. Поток ошибок
  закрытого теста не возвращается никогда ([PRI-8](principles.md)).
  Проверка: `tests/test_tasks.py::test_a_failed_open_test_shows_input_answer_and_output`, `tests/test_tasks.py::test_a_failed_closed_test_shows_only_its_verdict`, `tests/test_tasks.py::test_the_judge_never_returns_stderr_of_a_closed_test`

- **TSK-12** Сдача своей задачи из выданного задания сама встаёт в очередь
  проверки преподавателя, и отдельно присылать код не нужно. Вне задания
  посылка сохраняется, но в проверку не уходит. Код в проверке подсвечен
  по своему языку.
  Почему: автопроверка не заменяет взгляда на код.
  Проверка: `tests/test_tasks.py::test_submission_always_goes_to_the_teacher`, `tests/test_tasks.py::test_own_task_does_not_ask_for_the_code_twice`, `tests/test_integrations.py::test_submitted_code_is_highlighted_by_its_language`

## Контрольная на своих задачах

- **TSK-13** В задании из двух и более своих задач они переключаются
  буквами в строку; если в задании есть задача с площадки, остаётся обычный
  список.
  Проверка: `tests/test_tasks.py::test_an_exam_on_own_tasks_switches_problems_by_letters`, `tests/test_tasks.py::test_an_exam_with_a_leetcode_problem_keeps_the_plain_list`

## Подключение судьи

- **TSK-14** Судья подключается и отключается со страницы «Интеграции» без
  перезапуска портала; страница задач сама судью не настраивает, а студенты
  к интеграциям не допускаются.
  Обновление страницы после действия возвращает в раздел, а не на ошибку.
  Проверка: `tests/test_tasks.py::test_judge_is_connected_and_disconnected_without_a_restart`, `tests/test_tasks.py::test_teacher_connects_the_judge_from_the_page`, `tests/test_tasks.py::test_judge_is_configured_outside_the_tasks_page`, `tests/test_integrations.py::test_old_judge_address_leads_to_integrations`, `tests/test_integrations.py::test_students_cannot_touch_integrations`, `tests/test_tasks.py::test_reloading_a_judge_action_returns_to_the_section`

- **TSK-15** Если судья недоступен, то адрес сохраняется, а недоступность
  видна сразу, без отдельной проверки; проверка связи не ждёт столько,
  сколько прогон. Страница интеграций сама судью не зовёт.
  Проверка: `tests/test_tasks.py::test_unreachable_judge_keeps_the_address_and_says_so`, `tests/test_tasks.py::test_a_judge_that_went_down_is_visible_without_a_separate_check`, `tests/test_tasks.py::test_the_connection_check_does_not_wait_like_a_run`, `tests/test_integrations.py::test_the_integrations_page_does_not_call_the_judge`

- **TSK-16** Пустое поле ключа при повторном сохранении оставляет прежний
  ключ — и у судьи, и у модели; опечатка в имени модели называется.
  Проверка: `tests/test_tasks.py::test_reconnecting_with_an_empty_token_field_keeps_the_token`, `tests/test_integrations.py::test_an_empty_key_field_keeps_the_saved_key`, `tests/test_integrations.py::test_a_typo_in_the_model_name_is_reported`

## Ресурсы

- **TSK-17** Пока судья думает, портал не держит соединение с базой и не
  держит все тесты в памяти: каждый тест читается прямо перед отправкой.
  Почему: SQLite одна на всех, а на контрольной сдают все сразу.
  Проверка: `tests/test_tasks.py::test_the_database_is_released_while_the_judge_thinks`, `tests/test_tasks.py::test_a_submission_does_not_hold_every_test_in_memory`, `tests/test_tasks.py::test_the_judge_reads_each_test_right_before_sending_it`
