# Восстановление пароля VERSAL AI

Механизм использует случайный одноразовый токен в URL-фрагменте (не передаётся HTTP-серверу), хранит только SHA-256-хеш, ограничивает срок действия 30 минут и ограничивает запросы восстановления до 3 в час на сочетание email/IP. Ответ API не раскрывает, существует ли аккаунт. После смены пароля увеличивается token_version, поэтому все ранее выданные access-токены становятся недействительными.

## Настройка Render

Для отправки писем необходимо настроить SMTP-переменные окружения (значения предоставляет ваш почтовый провайдер):
- VERSAL_SMTP_HOST — SMTP-сервер.
- VERSAL_SMTP_PORT — обычно 587 для STARTTLS или 465 для SSL.
- VERSAL_SMTP_USERNAME — имя пользователя SMTP, если требуется.
- VERSAL_SMTP_PASSWORD — пароль приложения/SMTP, если требуется.
- VERSAL_SMTP_FROM — подтверждённый адрес отправителя.
- VERSAL_SMTP_USE_SSL — true для SSL (обычно порт 465), иначе false (STARTTLS).
- VERSAL_PASSWORD_RESET_URL — https://versal97.github.io/nexus-as/

До настройки SMTP endpoint восстановления вернёт 503, а не будет сообщать, что письмо отправлено. SMTP-секреты нельзя добавлять в репозиторий или клиентский код.

## API

- POST /v1/auth/request-password-reset с телом {"email":"user@example.com"}
- POST /v1/auth/reset-password с телом {"token":"one-time-token","password":"new-password-at-least-12-chars"}
