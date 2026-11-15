# Площадки и синхронизация

Аккаунты Codeforces и LeetCode, подтверждение владения, забор посылок и
исходников. Подробно — в [«Входе и аккаунтах»](../login.md) и
[«Заданиях и зачёте»](../scoring.md#исходники-посылок).

---

## Подтверждение аккаунта

- **PLT-1** Когда студент привязывает аккаунт площадки, портал выдаёт код,
  который нужно поставить в профиль площадки; аккаунт подтверждается, только
  когда код там найден. Несуществующий аккаунт отклоняется сразу.
  Проверка: `tests/test_verification.py::test_start_verification_issues_code`, `tests/test_verification.py::test_confirm_requires_code_in_profile`, `tests/test_verification.py::test_unknown_handle_rejected_early`, `tests/test_platforms.py::test_codeforces_profile_exposes_verification_fields`, `tests/test_platforms.py::test_leetcode_profile_searchable_text`

- **PLT-2** Один аккаунт площадки не привязать к двум людям; перепривязка
  сбрасывает подтверждение.
  Проверка: `tests/test_verification.py::test_handle_cannot_be_claimed_twice`, `tests/test_verification.py::test_relinking_resets_verification`

- **PLT-3** Код подтверждения не называет вуз, а выданный до смены префикса
  код по-прежнему подтверждает.
  Проверка: `tests/test_verification.py::test_prefix_does_not_name_a_university`, `tests/test_verification.py::test_code_issued_before_the_prefix_change_still_confirms`

## Синхронизация

- **PLT-4** Фоновый синк забирает посылки только подтверждённых аккаунтов
  и только тех, кто давно не обновлялся.
  Проверка: `tests/test_sync.py::test_unverified_account_is_skipped`, `tests/test_sync.py::test_due_for_sync_respects_staleness`

- **PLT-5** Повторный синк ничего не дублирует. Посылка задачи, которой ещё
  нет в каталоге, сохраняется непривязанной и привязывается, когда задача
  появится.
  Проверка: `tests/test_sync.py::test_sync_is_idempotent`, `tests/test_sync.py::test_sync_links_submissions_to_catalog`, `tests/test_sync.py::test_unknown_problem_stays_unlinked_then_relinks`, `tests/test_sync.py::test_submission_saved_without_problem_is_healed_by_next_sync`, `tests/test_platforms.py::test_leetcode_submission_without_problem_waits_for_next_sync`, `tests/test_platforms.py::test_codeforces_submissions_verdicts`, `tests/test_platforms.py::test_leetcode_recent_accepted`

- **PLT-6** Если площадка ответила ошибкой, то синк записывает её в аккаунт,
  где её видит студент, а не падает. LeetCode повторяет запрос при 429, 403,
  5xx и сетевой ошибке; запросы к площадке разнесены во времени для всех
  клиентов.
  Проверка: `tests/test_sync.py::test_platform_error_is_recorded_not_raised`, `tests/test_platforms.py::test_leetcode_retries_then_fails`, `tests/test_platforms.py::test_limiter_spaces_requests_across_clients`

- **PLT-7** Первый синк Codeforces забирает историю глубже обычного.
  Проверка: `tests/test_sync.py::test_codeforces_first_sync_backfills_deeper`

- **PLT-8** Человек обновляет свои результаты кнопкой в профиле, только когда
  аккаунт подтверждён; студент — только свои, преподаватель — любой профиль,
  всех участников задания или группу целиком.
  Проверка: `tests/test_web.py::test_profile_sync_button_updates_own_results`, `tests/test_web.py::test_profile_sync_requires_verified_account`, `tests/test_web.py::test_student_cannot_sync_someone_else`, `tests/test_sync.py::test_group_sync_updates_every_student`, `tests/test_web.py::test_student_syncs_own_results_from_the_profile_but_not_others`

## Каталог

- **PLT-9** Каталог содержит задачи Codeforces (включая acm.sgu) и LeetCode;
  каталог LeetCode забирается постранично.
  Проверка: `tests/test_platforms.py::test_codeforces_problems_include_acmsguru`, `tests/test_platforms.py::test_leetcode_problem_catalog_paginates`

- **PLT-10** Несуществующий пользователь площадки распознаётся как
  «не найден», а не как ошибка.
  Проверка: `tests/test_platforms.py::test_codeforces_unknown_handle`, `tests/test_platforms.py::test_leetcode_missing_user_is_not_found`

## Исходники посылок

- **PLT-11** Портал сам исходники посылок не добывает; их приносит скрипт
  с машины преподавателя по токену `INGEST_TOKEN`. Пустой токен выключает
  приём совсем, неверный — отклоняется.
  Почему: страницы посылок закрыты Cloudflare и входом, а открытую ручку
  лучше не иметь вовсе.
  Проверка: `tests/test_ingest.py::test_script_asks_what_to_fetch`, `tests/test_ingest.py::test_code_is_stored_and_shown`, `tests/test_ingest.py::test_wrong_token_is_refused`, `tests/test_ingest.py::test_ingest_is_off_without_a_token`

- **PLT-12** Исходник чужой посылки студенту не открывается.
  Проверка: `tests/test_ingest.py::test_student_cannot_read_a_foreign_submission`
