# Сергей Нарышев — личная страница

[Сайт](https://narysh.github.io/)

[Версия с Flask и Magic](https://narysh-magic.onrender.com/)

## Размещение на Render

Отдельный бесплатный Docker-сервис `narysh-magic` собирает ветку `magic-matrix`.
`main` и GitHub Pages не меняются. Dockerfile собирает React через Node.js,
затем запускает Flask через Waitress на порту из переменной `PORT`.
`render.yaml` содержит настройки для повторного развёртывания через Blueprint.

В Render Environment заданы `FLASK_SECRET_KEY`, `YANDEX_CLIENT_ID`,
`YANDEX_CLIENT_SECRET` и `YANDEX_REDIRECT_URI`. Секреты не хранятся в Git.
Redirect URI: `https://narysh-magic.onrender.com/auth/yandex/callback`.
Этот адрес также добавлен в Яндекс OAuth; локальный адрес сохранён.
Контейнер включает `COOKIE_SECURE=1` для HTTPS.

Бесплатный Render засыпает после 15 минут простоя; пробуждение занимает около
минуты. SQLite в этой конфигурации временная: выбор пользователей теряется при
перезапуске, засыпании или новом развёртывании. Для постоянной памяти нужна
внешняя база либо постоянный диск на другом тарифе.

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
`.env` содержит секреты и исключён из Git.

## Magic: сцена в стиле «Матрицы»

Ветка `magic-matrix`, без слияния в `main`. После входа через Яндекс визитка
начинает сбоить, обращается к пользователю по имени и предлагает две таблетки.
Движение мыши во время сообщения вызывает реакцию; без движения выбор всё
равно появляется автоматически. Есть кнопка для продолжения с клавиатуры.

Красная таблетка открывает кодовый дождь и коридор. Двигайте курсор, чтобы
раздвинуть код, нажмите на дверь со своим именем и затем «Войти».
Синяя возвращает визитку с небольшой надписью внизу.

Выбор сохраняется на сервере в SQLite (`instance/magic.sqlite3`), привязан
к ID Яндекса и вспоминается при повторном входе. Каталог `instance/`
исключён из Git и недоступен через HTTP. Для размещения нужна постоянная
записываемая директория; путь можно изменить через `MAGIC_DATABASE` в
конфигурации Flask. Для новой демонстрации есть «Изменить выбор» / «Зайти снова».

Вход использует authorization code, PKCE и одноразовый `state` (10 минут).
В сессии сохраняются только ID, имя и CSRF-токен для выхода;
OAuth-токен после запроса профиля не сохраняется.
При публикации укажите HTTPS Redirect URI и `COOKIE_SECURE=1`.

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
