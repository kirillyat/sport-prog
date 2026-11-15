# Лента, объявления, сообщения и Telegram

Как группа узнаёт, что происходит. Подробно — в
[«Разделах портала»](../sections.md).

---

## Лента решений

- **COM-1** Событие ленты — первое принятое решение задачи конкретным
  студентом; перерешивания и неудачные попытки в ленту не попадают.
  Проверка: `tests/test_feed.py::test_only_first_accept_per_problem`, `tests/test_feed.py::test_failed_submissions_never_appear`

- **COM-2** Студент видит в ленте только одногруппников и себя, с фильтром
  по своим группам; преподаватель — всех студентов, с фильтром по группе.
  В профиле лента сужается до одного человека.
  Проверка: `tests/test_feed.py::test_student_sees_only_groupmates`, `tests/test_feed.py::test_visible_ids_include_self_without_group`, `tests/test_feed.py::test_teacher_sees_everyone`, `tests/test_feed.py::test_group_filter`, `tests/test_feed.py::test_only_user_narrows_feed_to_one_person`, `tests/test_feed.py::test_feed_page_renders`

- **COM-3** Преподаватели в ленте не показываются никому ([PRI-10](principles.md)).
  Проверка: `tests/test_feed.py::test_teachers_never_appear_in_the_feed`

- **COM-4** Решение задачи из выданного задания, сделанное после выдачи,
  подписывается ссылкой на задание; сделанное до выдачи — нет.
  Проверка: `tests/test_feed.py::test_item_is_tagged_with_assignment`, `tests/test_feed.py::test_solve_before_assignment_is_not_tagged`

- **COM-5** У решения с Codeforces есть ссылка на публичную посылку, у
  LeetCode — нет ([PRI-11](principles.md)).
  Проверка: `tests/test_feed.py::test_codeforces_item_links_to_the_public_submission`, `tests/test_feed.py::test_leetcode_item_has_no_submission_link`

## Объявления

- **COM-6** Объявление адресуется всем или одной группе; другой группе оно
  не видно ни на странице, ни в строке ближайшего события.
  Проверка: `tests/test_announcements.py::test_group_announcement_hidden_from_other_groups`, `tests/test_ticker.py::test_ticker_respects_group_visibility`

- **COM-7** Состояние объявления — скоро, идёт, прошло — считается по
  времени начала и конца; без конца событие уходит в прошедшие через сутки,
  без времени — объявление просто текст. Закреплённые — первыми, будущие —
  по времени начала, на главной идущие — раньше будущих.
  Проверка: `tests/test_announcements.py::test_state_upcoming_live_and_past`, `tests/test_announcements.py::test_state_without_times_is_plain`, `tests/test_announcements.py::test_open_ended_event_goes_stale_after_a_day`, `tests/test_announcements.py::test_pinned_comes_first`, `tests/test_announcements.py::test_upcoming_sorted_by_start`, `tests/test_announcements.py::test_dashboard_shows_live_before_upcoming`

- **COM-8** Ссылка в объявлении принимается только со схемой `http` или
  `https`.
  Почему: `javascript:` в объявлении — скрипт на домене портала.
  Проверка: `tests/test_announcements.py::test_teacher_publishes_announcement_with_link`, `tests/test_announcements.py::test_link_must_be_http`

- **COM-9** Человек убирает объявление со своей главной и из строки события;
  у остальных оно остаётся, а вернуть его можно со страницы объявлений.
  Почему: снимать закрепление ради одного нельзя — его не увидят другие.
  Проверка: `tests/test_announcements.py::test_student_hides_a_pinned_announcement`, `tests/test_announcements.py::test_hidden_announcement_comes_back`, `tests/test_announcements.py::test_hiding_is_personal`, `tests/test_ticker.py::test_ticker_can_be_hidden_from_any_page`

- **COM-10** Строка над страницей показывает идущее событие раньше
  ближайшего будущего; без событий со временем её нет.
  Проверка: `tests/test_ticker.py::test_ticker_prefers_live_over_upcoming`, `tests/test_ticker.py::test_ticker_picks_nearest_upcoming`, `tests/test_ticker.py::test_ticker_hidden_without_timed_events`

## Сообщения к заданию

- **COM-11** Преподаватель пишет короткие сообщения к заданию; их видит
  только адресат задания, студент писать не может. Ссылки кликабельны,
  остальное остаётся текстом.
  Проверка: `tests/test_messages.py::test_the_group_sees_the_room_link_and_another_group_does_not`, `tests/test_messages.py::test_a_student_cannot_post`, `tests/test_messages.py::test_links_are_clickable_and_everything_else_stays_text`, `tests/test_messages.py::test_empty_or_endless_messages_are_refused`

- **COM-12** Сообщение висит на главной три часа, страница подтягивает только
  новые, преподаватель может его забрать и после отправки остаётся на той
  же странице. В Telegram сообщение уходит только по галочке.
  Почему: сообщения на паре затем и пишутся на портале, чтобы не дёргать
  мессенджер.
  Проверка: `tests/test_messages.py::test_a_message_leaves_the_home_page_after_the_class`, `tests/test_messages.py::test_the_page_picks_up_only_newer_messages`, `tests/test_messages.py::test_the_teacher_can_take_a_message_back`, `tests/test_messages.py::test_the_teacher_stays_where_the_message_was_written`, `tests/test_messages.py::test_telegram_only_when_asked`

## Telegram

- **COM-13** Объявление уходит в чат группы, иначе в общий чат; если чата
  нет, бот пишет каждому адресату лично. Если писать некому — не уходит
  ничего. Личное задание в общий чат не попадает никогда.
  Проверка: `tests/test_notify.py::test_announcement_goes_to_group_chat_when_set`, `tests/test_notify.py::test_announcement_falls_back_to_club_chat`, `tests/test_notify.py::test_without_chat_bot_writes_to_everyone_personally`, `tests/test_notify.py::test_group_announcement_reaches_only_its_members`, `tests/test_notify.py::test_nothing_sent_when_there_is_nobody_to_write_to`, `tests/test_notify.py::test_personal_assignment_never_goes_to_the_club_chat`, `tests/test_notify.py::test_publishing_announcement_notifies`

- **COM-14** Текст сообщения несёт заголовок, время и кнопку со ссылкой.
  Кнопка — только при публичном адресе портала; если Telegram кнопку
  отклонил, сообщение уходит повторно со ссылкой в тексте.
  Проверка: `tests/test_notify.py::test_announcement_text_has_title_time_and_button`, `tests/test_notify.py::test_assignment_text_and_route`, `tests/test_notify_buttons.py::test_button_needs_a_public_address`, `tests/test_notify_buttons.py::test_message_carries_the_button`, `tests/test_notify_buttons.py::test_local_address_falls_back_to_a_link_in_the_text`, `tests/test_notify_buttons.py::test_refused_button_is_retried_without_it`, `tests/test_notify_buttons.py::test_document_gets_the_button_too`, `tests/test_notify_buttons.py::test_buttons_point_where_expected`

- **COM-15** Материал уходит в чат файлом; без чата — лично каждому адресату
  с Telegram. Потерянный или слишком большой файл заменяется ссылкой.
  Проверка: `tests/test_notify_files.py::test_material_goes_to_the_chat_as_a_file`, `tests/test_notify_files.py::test_without_a_chat_the_file_goes_to_each_student`, `tests/test_notify_files.py::test_lost_file_still_sends_a_link`, `tests/test_notify_files.py::test_oversized_file_is_not_uploaded`, `tests/test_notify_files.py::test_oversized_material_goes_out_as_a_link`

- **COM-16** Напоминание о событии отправляется только внутри окна до его
  начала и отмечается отправленным один раз — даже если не дошло.
  Проверка: `tests/test_notify.py::test_reminders_only_inside_window_and_once`

- **COM-17** Напоминание о дедлайне уходит один раз, лично и только тем, кто
  задание не закрыл, — с тем, что осталось каждому, и с часами до срока.
  Задание без дедлайна, далёкий и прошедший дедлайн не напоминают; студентов
  без Telegram напоминание пропускает.
  Проверка: `tests/test_deadline_reminders.py::test_reminder_goes_only_to_those_who_have_not_finished`, `tests/test_deadline_reminders.py::test_reminder_counts_what_is_left_for_each`, `tests/test_deadline_reminders.py::test_reminder_is_sent_once`, `tests/test_deadline_reminders.py::test_far_deadline_and_past_deadline_are_left_alone`, `tests/test_deadline_reminders.py::test_assignment_without_a_deadline_never_reminds`, `tests/test_deadline_reminders.py::test_students_without_telegram_are_skipped`, `tests/test_deadline_reminders.py::test_text_mentions_the_hours_left`, `tests/test_deadline_reminders.py::test_reminder_says_the_deadline_is_final`

- **COM-18** Чат группы задаётся числовым идентификатором Telegram; другое
  не принимается.
  Проверка: `tests/test_notify.py::test_group_chat_id_validation`
