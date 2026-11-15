# Курс и материалы

Файлы, которые студент читает на портале или скачивает. Подробно — в
[«Разделах портала»](../sections.md#курс).

Общее правило раздела: всё, что приходит извне, — архив курса, загруженный
файл, ноутбук — открывается на домене портала под сессией студента. Поэтому
ничто из этого не исполняет скриптов и не пишет за пределы своего каталога.

---

## Курс

- **MAT-1** Курс читается с диска: из тома данных, если там есть курс,
  иначе из копии рядом с кодом. Нет ни того ни другого — пункта «Курс» в
  рейке нет; это решается при старте портала.
  Проверка: `tests/test_course_source.py::test_course_root_prefers_the_volume`, `tests/test_course.py::test_index_lists_weeks`, `tests/test_course.py::test_about_page_renders`, `tests/test_pages_smoke.py::test_portal_without_logo_and_course_works_and_hides_the_course`

- **MAT-2** Неделя показывает карточку и слоты только для файлов, которые
  есть в источнике; неделя без ноутбуков помечается как будущая; отсутствующая
  неделя возвращает к оглавлению с ошибкой.
  Проверка: `tests/test_course.py::test_week_shows_card_and_slots`, `tests/test_course.py::test_week_without_notebooks_is_marked_ahead`, `tests/test_course.py::test_missing_week_goes_back_with_error`, `tests/test_course.py::test_notebook_opens_on_the_portal`

- **MAT-3** Когда приходит архив курса, он распаковывается без верхнего
  каталога, целиком заменяет прежние материалы и не выходит за свой каталог.
  Проверка: `tests/test_course_source.py::test_unpack_drops_the_archive_top_level`, `tests/test_course_source.py::test_unpack_replaces_previous_materials`, `tests/test_course_source.py::test_unpack_refuses_to_escape_the_directory`

- **MAT-4** Имя файла недели не выводит за пределы недели; файл недели
  отдаётся вложением, а не открывается в браузере.
  Проверка: `tests/test_course.py::test_file_name_cannot_escape_the_week`, `tests/test_course.py::test_attachment_is_downloaded_not_opened`

## Материалы

- **MAT-5** Преподаватель выкладывает файл всем или группе; студент другой
  группы его не видит и не открывает; студент выкладывать не может.
  Проверка: `tests/test_materials.py::test_teacher_publishes_and_student_downloads`, `tests/test_materials.py::test_material_for_a_group_is_hidden_from_others`, `tests/test_materials.py::test_student_cannot_publish`, `tests/test_notebook_view.py::test_stranger_cannot_view_a_group_material`

- **MAT-6** Принимаются только непустые файлы из белого списка расширений,
  до 25 МБ; HTML и SVG в списке нет.
  Почему: они выполнили бы скрипт на домене портала.
  Проверка: `tests/test_materials.py::test_bad_uploads_are_refused`, `tests/test_materials.py::test_oversized_file_is_refused`, `tests/test_materials.py::test_svg_is_refused_though_it_looks_like_a_picture`

- **MAT-7** Имя на диске случайное — пользовательское имя в путь не попадает;
  удаление материала удаляет и файл.
  Проверка: `tests/test_materials.py::test_directories_in_the_name_never_reach_the_disk`, `tests/test_materials.py::test_delete_removes_the_file_too`

## Просмотр на портале

- **MAT-8** Ноутбук и markdown показываются на портале: текст, код и
  картинки вывода, таблицы. Кнопка «Смотреть» есть только у того, что портал
  умеет показать; сломанный ноутбук показывается текстом.
  Проверка: `tests/test_notebook_view.py::test_notebook_shows_markdown_code_and_images`, `tests/test_notebook_view.py::test_markdown_file_is_rendered`, `tests/test_notebook_view.py::test_markdown_tables_are_rendered`, `tests/test_notebook_view.py::test_view_button_only_for_files_we_can_show`, `tests/test_notebook_view.py::test_broken_notebook_falls_back_to_plain_text`

- **MAT-9** Ноутбук не приносит на страницу своих скриптов: HTML-вывод
  ячеек не рисуется, SVG показывается картинкой через `<img>`.
  Проверка: `tests/test_notebook_view.py::test_notebook_never_brings_its_own_scripts`, `tests/test_notebook_view.py::test_svg_output_is_shown_as_an_image`, `tests/test_notebook_view.py::test_svg_drawn_inside_markdown_is_shown`

- **MAT-10** Формулы превращаются в MathML на сервере и рисуются шрифтом,
  который лежит у портала; MathML чистится по белому списку.
  Почему: `latex2mathml` пропускает `\text{…}` как есть, и
  `$\text{<img onerror=…>}$` стал бы рабочим тегом.
  Проверка: `tests/test_notebook_view.py::test_formulas_become_mathml`, `tests/test_notebook_view.py::test_math_cannot_smuggle_a_tag`, `tests/test_notebook_view.py::test_formulas_are_drawn_with_a_bundled_math_font`, `tests/test_notebook_view.py::test_the_math_font_is_served_as_a_font`
