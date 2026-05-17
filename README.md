# bottosp — SA-MP Mods Telegram Shop

Красивый Telegram‑бот на **aiogram 3** для продажи модов SA‑MP с:

- каталогом модов и админкой;
- привязкой собранного `.amx` к **IP‑адресу** сервера покупателя (мод не запустится на другом IP);
- автоматической компиляцией `.pwn → .amx` через `pawncc`;
- выдачей покупателю **zip**, внутри которого только `gamemodes/<slug>.amx`;
- оплатой через **Platega.io** (создание транзакции + webhook со статусом);
- сообщениями только с **premium‑эмодзи** из заданного списка (используются `MessageEntity` типа `custom_emoji`).

## Структура

```
bottosp/
├── bot/
│   ├── __init__.py
│   ├── config.py            # настройки из .env
│   ├── emoji.py             # premium-emoji форматтер (только ваши ID)
│   ├── db.py                # SQLite (aiosqlite)
│   ├── keyboards.py         # клавиатуры
│   ├── states.py            # FSM состояния
│   ├── compiler.py          # компиляция .pwn -> .amx + zip
│   ├── platega.py           # клиент платежки + webhook handler
│   └── handlers/
│       ├── __init__.py
│       ├── common.py        # /start, главное меню
│       ├── catalog.py       # каталог + покупка
│       ├── my_mods.py       # «Мои моды»
│       └── admin.py         # /admin: добавление, удаление, список
├── data/
│   └── mods/                # сюда кладутся исходники модов (см. ниже)
├── main.py                  # точка входа: бот + aiohttp вебхук
├── requirements.txt
├── .env.example
└── README.md
```

## Как класть моды

Каждый мод — отдельная папка `data/mods/<slug>/`:

```
data/mods/freeroam/
├── mod.json                 # метаданные (title, price, description, entry)
├── gamemode.pwn             # entry-point (имя берётся из mod.json -> "entry")
├── includes/                # любые .inc, доступные мод-сорцу
└── ip_lock.inc              # сгенерируется/обновится при сборке
```

`mod.json`:

```json
{
  "slug": "freeroam",
  "title": "Freeroam Pro",
  "price": 499.0,
  "currency": "RUB",
  "description": "Готовый freeroam с админкой, машинами, телепортами.",
  "entry": "gamemode.pwn"
}
```

В исходник нужно один раз добавить:

```pawn
#include "ip_lock.inc"
```

Файл `bot/compiler.py` сам сгенерирует `ip_lock.inc` с привязкой к IP покупателя
и встроит проверку в `OnGameModeInit`.

## Запуск

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# заполни BOT_TOKEN, PLATEGA_*, PAWNCC_PATH, ADMIN_IDS
python main.py
```

Бот стартует Telegram long‑polling и поднимает aiohttp на `WEB_HOST:WEB_PORT`
с эндпоинтом `POST /platega/webhook` для коллбэков от Platega.

## Premium emoji

В сообщениях используются ТОЛЬКО премиум‑эмодзи из списка, заданного в
`bot/emoji.py` (через `MessageEntity` типа `custom_emoji`). Если у получателя
нет Telegram Premium, клиент отрендерит обычные emoji‑заместители — это нормально.
