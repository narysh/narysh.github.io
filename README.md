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
Авторизация и эффект на `/magic` пока не реализованы.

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
