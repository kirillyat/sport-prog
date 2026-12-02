# Ассистент портала

Чат на странице `/assistant`: языковая модель, подключённая на «Интеграциях»
(GigaChat, Anthropic или OpenAI-совместимая), отвечает на вопросы и сама
смотрит портал через те же инструменты, что отдаются по MCP
([MCP-4](mcp.md), [PRI-7](principles.md)). Ключ к модели — преподавателя,
поэтому главное здесь — чтобы чат не стал бесплатным доступом к этому ключу.

---

## Кому виден

- **AST-1** Раздел «Ассистент» открыт студентам и преподавателям, пока
  преподаватель не закрыл его в «Видимости разделов». Закрытый студентам
  раздел студент не видит ни в рейке, ни по адресу, а вопрос отклоняется.
  Первые две недели пункт помечен как новый. Раздел «MCP» (свои нейросети
  по ключам) закрывается отдельно и ассистента не выключает.
  Почему: ключ к модели один на портал — на время контрольной его закрывают
  одной галочкой.
  Проверка: `tests/test_assistant.py::test_assistant_is_open_to_everyone_and_marked_new`, `tests/test_assistant.py::test_closed_assistant_is_hidden_from_students`, `tests/test_assistant.py::test_closing_mcp_does_not_close_the_assistant`

## Что видит модель

- **AST-2** Модель получает инструменты MCP с правами спрашивающего и только
  на чтение: студенту — студенческие, преподавателю — преподавательские,
  без инструментов записи. Инструмент, которого в этом списке нет, модель
  вызвать не может, даже если назовёт его.
  Почему: изменение портала уходит студентам и в Telegram — такое делается
  руками или ключом на запись, а не по фразе в чате.
  Проверка: `tests/test_assistant.py::test_the_model_gets_only_read_tools_of_the_role`, `tests/test_assistant.py::test_a_write_tool_named_by_the_model_is_refused`

- **AST-9** Модель с первого вопроса знает, кто спрашивает: имя, роль и
  группы. Студента она не переспрашивает о группе, а его задания берёт
  инструментом с его правами — только те, что видит он сам.
  Почему: «какая у тебя группа?» в ответ на «что мне сдать?» — бесполезный
  ход, который тратит токены и терпение.
  Проверка: `tests/test_assistant.py::test_the_model_knows_who_asks_and_their_groups`

## Не открытый доступ к ключу

- **AST-3** Системную подсказку и прошлые реплики берёт портал: страница
  присылает только текст нового вопроса, ограниченный по длине. Модели
  уходят последние реплики чата в пределах потолка по числу и длине, а
  запрос с чужого сайта или без входа на портал отклоняется.
  Почему: иначе страница превращается в бесплатный прокси к модели
  преподавателя — с любой подсказкой и любой «историей».
  Проверка: `tests/test_assistant.py::test_chat_accepts_only_a_question_of_bounded_length`, `tests/test_assistant.py::test_client_cannot_replace_the_system_prompt`, `tests/test_assistant.py::test_chat_from_another_site_is_refused`, `tests/test_assistant.py::test_the_model_gets_recent_history_within_the_ceiling`

- **AST-4** Каждый студент тратит за неделю не больше своего лимита токенов,
  а все студенты вместе — не больше общего недельного запаса портала. Когда
  лимит исчерпан, чат отказывает, не обращаясь к модели; неделя начинается
  в понедельник. Преподаватель спрашивает без лимита, и его токены общий
  запас не тратят; расход его считается так же, для статистики.
  Почему: запас делится между студентами; преподаватель готовит курс
  и проверяет ассистента перед парой — упереться в лимит посреди
  подготовки или выесть запас студентов он не должен.
  Проверка: `tests/test_assistant.py::test_spent_weekly_limit_stops_the_chat_before_the_model`, `tests/test_assistant.py::test_portal_wide_weekly_cap_stops_everyone`, `tests/test_assistant.py::test_usage_is_counted_per_week`, `tests/test_assistant.py::test_teacher_asks_without_a_limit_and_spends_no_student_tokens`

- **AST-5** Пока человек ждёт ответа, второй вопрос от него не принимается.
  Проверка: `tests/test_assistant.py::test_second_question_while_waiting_is_refused`

## Разговор

- **AST-6** Чат у каждого человека один и хранится неделю: после
  перезагрузки страницы он на месте, реплики старше семи дней портал
  удаляет сам. Чат видит только его хозяин — преподаватель чужих не видит
  ни на странице, ни в базе через инструменты, — и только хозяин может его
  очистить. Вопрос, на который модель не ответила, в чате не остаётся.
  Почему: разговор продолжают на следующий день, но переписка студента с
  моделью — его дело, и копить её дольше недели незачем.
  Проверка: `tests/test_assistant.py::test_chat_survives_reload`, `tests/test_assistant.py::test_messages_older_than_a_week_are_deleted`, `tests/test_assistant.py::test_chat_is_seen_only_by_its_owner`, `tests/test_assistant.py::test_owner_can_clear_the_chat`, `tests/test_assistant.py::test_unanswered_question_is_not_kept`

- **AST-7** Ответ модели показывается как разметка, а HTML из ответа
  экранируется.
  Проверка: `tests/test_assistant.py::test_html_in_the_answer_is_escaped`

## Подключение модели

- **AST-8** Модель выбирается и меняется на «Интеграциях» без перезапуска:
  GigaChat (ключ авторизации меняется на токен доступа, токен
  переиспользуется, пока не истёк), Anthropic или OpenAI-совместимый
  сервер. Сохранённый ключ страница не показывает.
  Проверка: `tests/test_assistant.py::test_gigachat_key_is_exchanged_once_and_reused`, `tests/test_assistant.py::test_provider_is_chosen_in_integrations`
