# Сергей Нарышев — личная страница

[Сайт](https://narysh.github.io/)

React, TypeScript и Vite. Два проекта, контакты, русский и английский языки,
светлая и тёмная темы. Исходники находятся в `site/`.

## Запуск через Flask (PowerShell)

Нужны Python 3.9+ и Node.js. Из корня репозитория:

```powershell
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd --prefix site ci
npm.cmd --prefix site run build
.venv\Scripts\python.exe -m flask --app app run --port 8781
```

Открыть http://127.0.0.1:8781/. Flask отдаёт сборку из `site/dist`.
После изменений React нужно повторить `npm.cmd --prefix site run build`.
Для разработки Python можно добавить `--debug` к команде Flask.

Маршруты: `/` — визитка, `/magic` — отдельная страница-заготовка.
Вход через Яндекс подключается через `.env` (см. `.env.example`).
Создайте приложение для авторизации в Яндекс OAuth с правом `login:info`.
Укажите тот же Redirect URI в кабинете и в `.env`.
Задайте случайный `FLASK_SECRET_KEY`, например с помощью
`.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"`.
`.env` содержит секреты и исключён из Git. Эффект на `/magic` пока не реализован.

Вход использует authorization code, PKCE и одноразовый `state` (10 минут).
В сессии сохраняются только ID, имя и CSRF-токен для выхода;
OAuth-токен после запроса профиля не сохраняется.
При публикации укажите HTTPS Redirect URI и `COOKIE_SECURE=1`.

Для входа через ВК зарегистрируйте Web-приложение в кабинете VK ID,
заполните `VK_CLIENT_ID` и `VK_REDIRECT_URI` в `.env`.
Локальный callback: `http://127.0.0.1:8781/auth/vk/callback`.
Доверенный URL в кабинете должен точно совпадать с конфигурацией.
Не запрашиваются дополнительные разрешения на почту и телефон.
Пока ID приложения не задан, кнопка VK ID неактивна.
Реальный вход через ВК требует проверки после регистрации приложения.
Аккаунты различаются по паре «провайдер + ID», автоматического объединения нет.

Для запуска без сервера разработки Flask (Waitress работает и в Windows):

```powershell
.venv\Scripts\waitress-serve.exe --host=127.0.0.1 --port=8781 --call app:create_app
```

Проверка сервера:

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

GitHub Pages обслуживает только статические файлы. Для публикации Flask
понадобится хостинг с поддержкой Python; существующий сайт на Pages остаётся
статической версией. Не копируйте сборку с `/magic` в Pages до смены хостинга.

## Разработка интерфейса через Vite

```sh
npm --prefix site ci
npm --prefix site run dev
```

## Обновление сайта

```sh
npm --prefix site run build
node scripts/sync-pages.mjs
```

Сборка проверяет TypeScript. GitHub Pages публикует корень ветки `main`,
поэтому исходники и обновлённую сборку нужно сохранять вместе.

## Предыдущая версия

Версия до перехода на React сохранена в ветке
[`archive/matrix-2026-11-16`](https://github.com/narysh/narysh.github.io/tree/archive/matrix-2026-11-16).
