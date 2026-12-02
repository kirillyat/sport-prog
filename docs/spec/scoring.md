# Задания, зачёт и табло

Что идёт в зачёт, как двигается дедлайн и как считается место. Подробное
объяснение с примерами — в [«Заданиях и зачёте»](../scoring.md). Правило
зачёта в коде одно — `Cell.counts` ([PRI-5](principles.md)).

---

## Списки и выдача

- **SCR-1** Список задач собирается вставкой текста: ссылки и короткие коды
  LeetCode и Codeforces вперемешку, по одной в строке. Что не нашлось в
  каталоге — портал перечисляет явно. Задача LeetCode находится и по номеру
  (`45`, `lc:45`, `LC 45`, `LeetCode 45 — Jump Game II`), а строка без кода —
  по точному названию, если оно в каталоге одно.
  Почему: номером и названием задачу зовут люди и нейросеть — ассистент
  сам перечислил «LeetCode 45», а потом не нашёл её по этому номеру.
  Проверка: `tests/test_problem_parser.py::test_parses_every_supported_form`, `tests/test_problem_parser.py::test_leetcode_problem_is_found_by_its_number`, `tests/test_problem_parser.py::test_a_line_without_a_code_is_found_by_its_unique_title`, `tests/test_mcp.py::test_get_problem_accepts_a_leetcode_number`, `tests/test_problem_parser.py::test_contest_url_form`, `tests/test_problem_parser.py::test_reports_unknown_lines`, `tests/test_problem_parser.py::test_search_filters_by_platform`

- **SCR-2** Когда преподаватель выдаёт список нескольким группам, получается
  по заданию на каждую с одинаковыми сроками; если одна из групп неизвестна,
  не выдаётся ни одно.
  Почему: табло и напоминания живут по группам, и продлить срок одной группе
  можно, не задевая соседей.
  Проверка: `tests/test_deadlines.py::test_assignment_goes_to_every_checked_group`, `tests/test_deadlines.py::test_unknown_group_cancels_the_whole_assignment`, `tests/test_deadlines.py::test_form_offers_groups_as_checkboxes`

- **SCR-3** Марафон — то же задание, выданное всем сразу; отдельной сущности
  нет.
  Проверка: `tests/test_web.py::test_assignment_form_creates_marathon`, `tests/test_progress.py::test_club_wide_assignment_includes_everyone`

- **SCR-4** После выдачи у задания правятся только название и описание;
  дедлайн — по SCR-9…SCR-11.
  Почему: если ошиблись со стартом, задание удаляют и создают заново —
  тихая правка старта поменяла бы зачёт задним числом.
  Проверка: `tests/test_web.py::test_only_title_and_description_are_editable`

- **SCR-5** Когда преподаватель убирает задачу из задания, посылки студентов
  по ней остаются.
  Проверка: `tests/test_assignment_window.py::test_teacher_removes_a_problem_someone_already_solved`

## Что засчитывается

- **SCR-6** Задача задания засчитывается, когда она решена после выдачи и до
  дедлайна, код прислан (где задание его требует) и не отклонён.
  Проверка: `tests/test_progress.py::test_in_time_and_late`, `tests/test_progress.py::test_complete_when_all_solved`, `tests/test_leaderboard.py::test_place_counts_problems_solved_in_time`

- **SCR-7** Решение, сделанное до выдачи задания, не засчитывается и
  показывается отдельной отметкой — кроме заданий, где преподаватель при
  создании разрешил засчитывать прежние решения. Перерешанная после выдачи
  задача засчитывается как обычно.
  Почему: иначе зачёт капал бы за задачи, решённые год назад.
  Проверка: `tests/test_progress.py::test_solved_before_assignment_is_not_counted`, `tests/test_progress.py::test_prior_solves_counted_when_teacher_allows`, `tests/test_progress.py::test_resolve_after_prior_solve`, `tests/test_leaderboard.py::test_prior_solve_does_not_count`

- **SCR-8** Решение после дедлайна видно значком, но зачёта не даёт.
  Повторная посылка после дедлайна не снимает уже полученный зачёт.
  Почему: иначе «до дедлайна» перестаёт что-либо значить; а студент, нажавший
  Submit ещё раз, не должен терять честно заработанное.
  Проверка: `tests/test_progress.py::test_late_solve_is_visible_but_gives_nothing`, `tests/test_leaderboard.py::test_late_solve_does_not_count_but_is_shown`, `tests/test_leaderboard.py::test_latecomers_get_nothing`, `tests/test_progress.py::test_late_resubmit_keeps_the_credit_for_a_counted_prior_solve`

## Дедлайн

- **SCR-9** Дедлайн можно только отодвинуть или снять; сдвинуть раньше
  прежнего нельзя. Задание без дедлайна дедлайн не получает.
  Почему: ранний срок снял бы зачёт задним числом с тех, кто честно уложился.
  Проверка: `tests/test_deadlines.py::test_deadline_cannot_move_back`, `tests/test_deadlines.py::test_teacher_removes_deadline`, `tests/test_deadlines.py::test_teacher_shifts_deadline_from_assignment_page`, `tests/test_deadlines.py::test_assignment_without_deadline_does_not_get_one`

- **SCR-10** Когда дедлайн отодвинут, решённое до нового срока сразу
  засчитывается, а напоминание о дедлайне уходит заново.
  Проверка: `tests/test_deadlines.py::test_extended_deadline_credits_a_late_solve`, `tests/test_deadlines.py::test_extended_deadline_reminds_again`

- **SCR-11** Массовое продление (`extend-deadline`) без `--apply` только
  показывает, сколько зачётов прибавится; с `--apply` — сначала делает
  резервную копию и меняет все задания или ни одного.
  Проверка: `tests/test_deadlines.py::test_bulk_extension_dry_run_changes_nothing`, `tests/test_deadlines.py::test_bulk_extension_is_all_or_nothing`, `tests/test_deadlines.py::test_bulk_extension_backs_up_then_writes`

## Код решения

- **SCR-12** Где задание требует код решения, задача без присланного кода не
  засчитывается, даже если решена на площадке. Код на проверке зачёт даёт.
  Где не требует — код по нему не принимается. Своя задача портала кода
  отдельно не требует: он уже в посылке.
  Почему: проверять преподавателю было бы нечего; а студент, приславший код,
  своё сделал — снять зачёт может только отклонение.
  Проверка: `tests/test_solutions.py::test_without_the_code_there_is_no_credit`, `tests/test_solutions.py::test_student_sends_a_solution_and_it_waits_for_review`, `tests/test_solutions.py::test_accepted_solution_keeps_the_credit`, `tests/test_solutions.py::test_assignment_without_the_flag_takes_no_code`, `tests/test_tasks.py::test_own_task_does_not_ask_for_the_code_twice`

- **SCR-13** Когда преподаватель отклоняет код, зачёт по задаче снимается —
  в матрице, в прогрессе и на табло. Отклонить без комментария нельзя.
  Почему: снятие зачёта без объяснения — конфликт со студентом на ровном месте.
  Проверка: `tests/test_solutions.py::test_rejected_solution_removes_the_credit`, `tests/test_solutions.py::test_rejection_reaches_the_leaderboard`, `tests/test_solutions.py::test_rejecting_without_a_comment_is_refused`

- **SCR-14** Когда студент присылает код заново, новый заменяет старый,
  отклонение снимается и проверка начинается сначала.
  Проверка: `tests/test_solutions.py::test_resending_starts_the_review_over`

- **SCR-15** Пустой код и код длиннее 60 000 символов отклоняются.
  Проверка: `tests/test_solutions.py::test_empty_code_is_refused`, `tests/test_solutions.py::test_too_long_code_is_refused`

- **SCR-16** Присланный код видят только автор и преподаватель; проверяет
  только преподаватель. После решения открывается следующий код, после
  последнего — очередь. Очередь идёт по времени последней присылки, раньше
  присланное — первым.
  Проверка: `tests/test_solutions.py::test_student_cannot_read_a_foreign_solution`, `tests/test_solutions.py::test_student_cannot_review`, `tests/test_solutions.py::test_teacher_sees_the_queue`, `tests/test_solutions.py::test_after_a_decision_the_next_solution_opens`, `tests/test_solutions.py::test_the_last_decision_returns_to_the_queue`, `tests/test_solutions.py::test_the_queue_size_is_visible_while_reviewing`, `tests/test_solutions.py::test_a_student_sees_no_queue_on_their_own_solution`, `tests/test_solutions.py::test_the_queue_goes_by_last_sending_time_earliest_first`

- **SCR-17** Матрица задания показывает, кто не прислал код и по какой
  именно задаче.
  Проверка: `tests/test_solutions.py::test_matrix_shows_who_has_not_sent_the_code`, `tests/test_solutions.py::test_matrix_marks_the_problem_where_the_code_is_missing`

- **SCR-18** Преподаватель видит пары похожих по устройству решений одной
  задачи; переименование переменных и комментарии сходства не прячут.
  Короткие решения не сравниваются, своё решение с самим собой — тоже, а
  между группами порог сходства выше, чем внутри одной. Студенту отчёт не
  открывается.
  Проверка: `tests/test_similarity.py::test_renamed_variables_and_comments_do_not_hide_a_copy`, `tests/test_similarity.py::test_short_solutions_are_not_compared`, `tests/test_similarity.py::test_an_own_solution_of_the_same_problem_is_not_reported`, `tests/test_similarity.py::test_a_student_with_the_problem_in_two_assignments_is_not_compared_with_himself`, `tests/test_similarity.py::test_across_groups_needs_more_similarity_than_inside_one`, `tests/test_similarity.py::test_a_copy_from_another_group_is_found`, `tests/test_similarity.py::test_teacher_sees_the_pair_and_compares_it_side_by_side`, `tests/test_similarity.py::test_a_student_cannot_open_the_report`

## Табло

- **SCR-19** Место определяет одно число — сколько выданных задач ушло в
  зачёт; равный счёт разводит тот, кто раньше закончил. Баллов и весов по
  сложности нет.
  Почему: задачи у всей группы одни и те же, нафармить лёгких нельзя.
  Проверка: `tests/test_leaderboard.py::test_place_counts_problems_solved_in_time`, `tests/test_leaderboard.py::test_equal_score_is_broken_by_who_finished_earlier`, `tests/test_leaderboard.py::test_club_wide_assignment_counts_for_everyone`

- **SCR-20** Бонусы жюри и опоздания видны рядом с именем, но место не
  меняют.
  Проверка: `tests/test_leaderboard.py::test_manual_bonus_is_shown_but_does_not_move_anyone`, `tests/test_web.py::test_bonus_form_survives_clumsy_input`

- **SCR-21** Табло всегда про одну группу: общего табло нет. Студент без
  группы видит объяснение, а не пустую таблицу.
  Почему: у разных групп разные задания — общее место ничего не значит.
  Пустой выбор группы открывает первую свою.
  Проверка: `tests/test_leaderboard.py::test_board_page_has_no_all_option`, `tests/test_leaderboard.py::test_board_defaults_to_the_first_own_group`, `tests/test_leaderboard.py::test_student_without_groups_sees_an_explanation`, `tests/test_export.py::test_leaderboard_export_is_always_about_one_group`, `tests/test_web.py::test_filters_accept_the_all_option`

- **SCR-22** Стрелка у места показывает движение за неделю; пока недельной
  истории нет, стрелки нет.
  Почему: иначе она показывала бы выдуманный рост.
  Проверка: `tests/test_leaderboard.py::test_movement_shows_the_week`, `tests/test_leaderboard.py::test_no_movement_without_history`

- **SCR-23** Первым решившим задачу отмечается самый ранний; если в задании
  один участник, отметки нет — соревноваться не с кем.
  Проверка: `tests/test_leaderboard.py::test_first_solver_is_the_earliest_and_needs_a_rival`, `tests/test_web.py::test_leaderboard_shows_podium_and_first_solver`

- **SCR-24** Список заданий группы на табло видит преподаватель, студент — нет.
  Проверка: `tests/test_leaderboard.py::test_board_lists_group_assignments_for_teacher`, `tests/test_leaderboard.py::test_student_does_not_see_the_assignment_list`

## Выгрузка

- **SCR-25** Табло выгружается в CSV строкой на студента и всегда по одной
  группе; задание — матрицей «студент × задача». Выгружает только
  преподаватель, кнопка видна только ему. Выгрузка несуществующего задания
  не роняет портал.
  Проверка: `tests/test_export.py::test_leaderboard_export_has_a_row_per_student`, `tests/test_export.py::test_leaderboard_export_is_always_about_one_group`, `tests/test_export.py::test_assignment_export_is_a_matrix`, `tests/test_export.py::test_students_cannot_export`, `tests/test_export.py::test_export_button_is_shown_to_the_teacher_only`, `tests/test_export.py::test_missing_assignment_does_not_crash_the_export`, `tests/test_export.py::test_assignment_export_button_is_shown_to_the_teacher_only`

## Ведомость

- **SCR-26** Ведомость группы — занятия с посещаемостью и оценками и
  отдельные столбцы. Студент видит только свою строку.
  Проверка: `tests/test_sheet.py::test_a_student_sees_only_their_own_row`, `tests/test_sheet.py::test_the_sheet_keeps_lessons_together_and_standalone_columns_last`, `tests/test_sheet.py::test_every_sheet_page_renders_with_a_dated_lesson`

- **SCR-27** Пустая оценка — не то же, что неудовлетворительная; работа,
  которую ещё не оценили, считается отдельно от незачтённой; неотмеченное
  занятие — не пропуск. Стереть оценку вместе с комментарием — убрать запись,
  а оценка с одним комментарием остаётся.
  Проверка: `tests/test_sheet.py::test_an_empty_grade_is_not_the_same_as_a_failing_one`, `tests/test_sheet.py::test_untouched_works_are_counted_apart_from_failed_ones`, `tests/test_sheet.py::test_an_unmarked_lesson_is_not_a_miss`, `tests/test_sheet.py::test_clearing_a_grade_removes_the_row`, `tests/test_sheet.py::test_manual_column_holds_a_grade_and_a_comment`

- **SCR-28** Посещаемость считает занятия и прощает уважительные пропуски;
  баллы и «зачёт/незачёт» считаются раздельно. Процент баллов и зачётов —
  от всего курса, включая неоценённое; посещаемость — от отмеченных занятий.
  Где считать нечего, процента нет, а не ноль.
  Проверка: `tests/test_sheet.py::test_attendance_counts_lessons_and_forgives_excused`, `tests/test_sheet.py::test_points_and_pass_fail_are_counted_apart`, `tests/test_sheet.py::test_percent_is_counted_from_the_whole_course`, `tests/test_sheet.py::test_percent_is_absent_rather_than_zero_when_there_is_nothing_to_count`, `tests/test_sheet.py::test_a_week_without_a_seminar_has_no_attendance`, `tests/test_sheet.py::test_the_student_screen_shows_percents_and_a_dot_per_lesson`

- **SCR-29** Столбец задания считается сам из зачёта и руками не правится.
  Проверка: `tests/test_sheet.py::test_assignment_column_counts_itself`, `tests/test_sheet.py::test_assignment_column_is_not_editable_by_hand`

- **SCR-30** Занятие создаётся со страницы с выбранными частями, без единой
  оценки не создаётся; заполняется целиком одним сохранением; переименование
  и смена даты оценок не трогают; удаление уносит его столбцы и отметки.
  Проверка: `tests/test_sheet.py::test_a_lesson_is_created_from_the_page_with_chosen_parts`, `tests/test_sheet.py::test_a_lesson_without_any_grade_is_refused`, `tests/test_sheet.py::test_a_lesson_gets_all_its_grades_at_once`, `tests/test_sheet.py::test_a_whole_lesson_is_filled_in_one_save`, `tests/test_sheet.py::test_attendance_is_marked_from_the_lesson_page`, `tests/test_sheet.py::test_the_lesson_page_shows_every_grade_of_the_lesson`, `tests/test_sheet.py::test_a_lesson_can_be_trimmed_to_what_actually_happened`, `tests/test_sheet.py::test_a_lesson_can_be_renamed_and_dated_afterwards`, `tests/test_sheet.py::test_clearing_the_date_leaves_the_lesson_alone`, `tests/test_sheet.py::test_editing_does_not_touch_the_grades`, `tests/test_sheet.py::test_deleting_a_lesson_takes_its_columns_and_marks`

- **SCR-31** Копия ведомости в другую группу переносит структуру и занятия,
  но не оценки и не даты.
  Проверка: `tests/test_sheet.py::test_copying_columns_takes_the_structure_but_not_the_grades`, `tests/test_sheet.py::test_copying_carries_lessons_but_not_their_dates`

- **SCR-32** CSV ведомости несёт те же числа, что страница.
  Проверка: `tests/test_sheet.py::test_csv_carries_the_same_numbers_as_the_page`
