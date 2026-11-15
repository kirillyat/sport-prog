# Соревнования

Раздел `/contest` — отдельный мир на своих таблицах (`contests`,
`contest_teams`, `contest_runs`). Общие с учёбой только задачи портала и
судья. Правила — в `app/services/contests.py`, у страниц и MCP они одни
([PRI-7](principles.md)).

---

## Раздел и подготовка

- **CON-1** Пока преподаватель не открыл раздел, студенты его не видят
  вовсе ([ACC-30](access.md)); черновик соревнования студентам не виден.
  Проверка: `tests/test_contests.py::test_contest_section_is_closed_to_students_until_teacher_opens_it`, `tests/test_contests.py::test_draft_is_invisible_to_students`

- **CON-2** Соревнование без задач не стартует, и портал говорит почему.
  Проверка: `tests/test_contests.py::test_start_needs_problems`, `tests/test_contests.py::test_start_without_problems_says_why`

- **CON-3** Пока преподаватель не нажал «Старт», задачи закрыты.
  Проверка: `tests/test_contests.py::test_problems_stay_closed_until_the_start_button`

- **CON-4** Идущие соревнования стоят в разделе первыми, среди них — то, где
  участвует сам человек.
  Проверка: `tests/test_contests.py::test_running_contest_is_on_top_of_the_section_page`, `tests/test_contests.py::test_own_running_contest_goes_first_and_running_ones_above_the_rest`

## Команды

- **CON-5** Команда набирается до своего размера; один человек — в одной
  команде. В личном соревновании регистрируется команда из одного, названная
  именем участника.
  Проверка: `tests/test_contests.py::test_team_fills_up_to_its_size_and_one_person_is_in_one_team`, `tests/test_contests.py::test_individual_contest_registers_a_team_of_one_named_after_the_person`

- **CON-6** Когда капитан уходит, команда переходит следующему участнику.
  Проверка: `tests/test_contests.py::test_captain_leaving_hands_the_team_to_the_next_member`

## Посылки

- **CON-7** Посылка тура не пишется в `submissions`: решённая на
  соревновании задача не закрывает домашку и не всплывает в ленте.
  Проверка: `tests/test_contests.py::test_contest_run_stays_out_of_course_submissions`

- **CON-8** Во время тура посылка без команды отклоняется; посылка после
  конца — дорешивание, табло она не трогает.
  Проверка: `tests/test_contests.py::test_submission_without_a_team_during_the_round_is_refused`, `tests/test_contests.py::test_run_after_the_end_is_practice_and_leaves_the_board_alone`

- **CON-9** Код чужой команды не читается.
  Проверка: `tests/test_contests.py::test_other_teams_code_is_not_readable`

## Табло

- **CON-10** По правилам ICPC штраф — минута решения плюс 20 минут за каждую
  неудачную попытку до неё; ошибка компиляции и попытки после принятой не
  штрафуются. По правилам IOI берётся лучший прогон по задаче.
  Проверка: `tests/test_contests.py::test_icpc_penalty_is_solve_minute_plus_twenty_per_failed_try`, `tests/test_contests.py::test_ioi_takes_the_best_run_per_problem`

- **CON-11** Пока табло заморожено, участники видят только факт попыток
  после заморозки, без результата; преподаватель видит всё. С концом
  соревнования заморозка снимается.
  Проверка: `tests/test_contests.py::test_freeze_hides_late_runs_from_participants_but_not_from_teacher`

## Оформление и MCP

- **CON-12** Знак учреждения без варианта для соревнований остаётся и там:
  запасной нейтральный знак его не подменяет.
  Проверка: `tests/test_contests.py::test_contest_mark_never_replaces_the_institution_mark`

- **CON-13** Преподаватель готовит соревнование через MCP так же, как на
  странице; пока раздел закрыт для студентов, у студенческого ключа нет
  инструментов соревнований.
  Проверка: `tests/test_contests.py::test_teacher_sets_up_a_contest_through_mcp_like_on_the_page`, `tests/test_contests.py::test_student_key_gets_no_contest_tools_while_the_section_is_closed`
