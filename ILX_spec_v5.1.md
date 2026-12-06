# I.L.X — межсетевой шлюз Reticulum ↔ Meshtastic

Версия: v5
Статус: черновик спецификации прототипа. Значения, помеченные как «проверить», нужно сверить с документацией и исходниками перед реализацией.

## Документация и полезные ресурсы

- Meshtastic: https://meshtastic.org/docs/overview/
- Репозиторий Meshtastic: https://github.com/meshtastic
- Документация Python-библиотеки Meshtastic: https://python.meshtastic.org/
- Reticulum, понимание сети и формат пакетов: https://markqvist.github.io/Reticulum/manual/understanding.html#wire-format
- LXMF на PyPI: https://pypi.org/project/lxmf/
- Reticulum Wiki: https://reticulum.miraheze.org/wiki/Welcome
- Moscow RNS: https://rns.moscow/#map
- Rmap: https://rmap.world/
- rns_recipes: https://rns.recipes/
- Meshmap: https://meshmap.net/
- Reticulum Forum:https://meshchatx.com/forum/

---

## Используемый Софт


NomadNet:https://github.com/markqvist/nomadnet
Sideband:https://github.com/markqvist/Sideband
Reticulum MeshChat:https://github.com/liamcottle/reticulum-meshchat
MeshChatX:https://github.com/Quad4-Software/MeshChatX/releases#release-v4.11.0 ( 4.12.0/4.12.1/4.12.2 биты)


## 0. Установка и запуск Reticulum

C:\Users\<имя>\.reticulum - Путь Где лежат файлы Reticulum,очиститить для запуска "Чистой" Установки

### 0.1. Установка и команды

Установка:
- Linux: `pipx install rns` или `pip install rns`
- Windows: `python -m pip install rns`

Команды, которые понадобятся:
- `rnsd` — системный демон Reticulum
- `rnstatus` — состояние интерфейсов и сети
- `rnpath` — маршруты до destination
- `rnprobe` — проверка доступности destination
- `rncp` — копирование файлов между узлами
- `rnid` — работа с identity
- `rnsh` — удалённая оболочка
- `rnx` — утилита для команд по сети
- `rngit` и `git-remote-rns` — работа с git через Reticulum

### 0.2. Пример конфига

Конфиг находится в `~/.reticulum/config` (на Windows в `%USERPROFILE%\.reticulum\config`). Файл создаётся при первом запуске, его можно отредактировать вручную.

```
[reticulum]
  enable_transport = False
  share_instance = Yes
  panic_on_interface_error = No

[logging]
  # 0 — критичные, 4 — обычные, 7 — отладка
  loglevel = 4

[interfaces]

  # Автоматический поиск пиров в локальной сети (Ethernet/WiFi)
  [[Default Interface]]
    type = AutoInterface
    enabled = Yes

  # TCP-сервер, к которому могут подключаться другие узлы
  [[TCP Server]]
    type = TCPServerInterface
    enabled = Yes
    listen_ip = 0.0.0.0
    listen_port = 4242
```

### 0.3. Пример серверной части

Скрипт `server.py` поднимает destination, отвечает на запрос `/status` и отвечает эхом на данные по установленному Link.

```python
#!/usr/bin/env python3
"""
Пример RNS-сервера.

Требования:
    pip install rns

Конфигурация Reticulum: ~/.reticulum/config (создаётся автоматически при первом запуске).
"""

import os
import time
import RNS

APP_NAME = "example_app"
ASPECT = "server"
IDENTITY_PATH = "server_identity"   # файл с закрытым ключом сервера
ANNOUNCE_INTERVAL = 300             # секунд между анонсами

# Запуск стека Reticulum (читает конфиг интерфейсов)
reticulum = RNS.Reticulum()

# Загружаем идентичность или создаём новую
if os.path.isfile(IDENTITY_PATH):
    identity = RNS.Identity.from_file(IDENTITY_PATH)
else:
    identity = RNS.Identity()
    identity.to_file(IDENTITY_PATH)

# Входящая точка назначения (destination) для одиночных соединений
destination = RNS.Destination(
    identity,
    RNS.Destination.IN,
    RNS.Destination.SINGLE,
    APP_NAME,
    ASPECT,
)

# ---------- Обработчики запросов ----------

def handle_status(path, data, request_id, link_id, remote_identity, requested_at):
    """Обрабатывает запрос по пути /status и возвращает ответ в виде bytes."""
    RNS.log(f"Запрос {path} от {RNS.prettyhexrep(remote_identity.hash) if remote_identity else 'аноним'}")
    response = f"OK; server time={time.time():.0f}"
    return response.encode("utf-8")

destination.register_request_handler(
    "/status",
    response_generator=handle_status,
    allow=RNS.Destination.ALLOW_ALL,
)

# ---------- Обработчики соединений (Link) ----------

def on_packet(message, packet):
    """Получает данные от клиента по уже установленному Link."""
    RNS.log(f"Получено {len(message)} байт: {message!r}")
    reply = b"ACK: " + message
    RNS.Packet(packet.link, reply).send()

def on_link_closed(link):
    RNS.log("Соединение закрыто")

def on_link_established(link):
    RNS.log(f"Установлено соединение: {link}")
    link.set_packet_callback(on_packet)
    link.set_link_closed_callback(on_link_closed)

destination.set_link_established_callback(on_link_established)

# ---------- Основной цикл ----------

def main():
    RNS.log(f"Сервер запущен. Адрес: {RNS.prettyhexrep(destination.hash)}")
    destination.announce()
    last_announce = time.time()

    try:
        while True:
            time.sleep(1)
            if time.time() - last_announce >= ANNOUNCE_INTERVAL:
                destination.announce()
                last_announce = time.time()
    except KeyboardInterrupt:
        RNS.log("Остановка сервера")

if __name__ == "__main__":
    main()
```

Сигнатуры методов (`set_packet_callback`, `set_link_closed_callback`, `register_request_handler` и др.) проверить по версии RNS, которую ставишь.

### 0.4. Запуск

Linux:

```
cd ~/rns_server
python3 server.py
```

Windows (PowerShell):

```
cd $env:USERPROFILE\rns_server
python server.py
```

### 0.5. Автозапуск на Linux (systemd)

Юнит кладётся в отдельный файл `/etc/systemd/system/rns-server.service`. Конфиг Reticulum здесь не меняется.

```
[Unit]
Description=RNS example server
After=network-online.target
Wants=network-online.target

[Service]
User=<ваш_пользователь>
WorkingDirectory=/home/<ваш_пользователь>/rns_server
ExecStart=/usr/bin/python3 /home/<ваш_пользователь>/rns_server/server.py
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

После создания файла:

```
sudo systemctl daemon-reload
sudo systemctl enable --now rns-server
```

---

## 1. Цель

Приложение-шлюз, через которое пользователь Reticulum может отправлять текстовые сообщения пользователю Meshtastic и наоборот. Шлюз связывает сети на уровне приложения. Он не заменяет и не изменяет адресацию самих сетей.

## 2. Ключевые решения

- **Прокси, а не сквозная связь.** Шлюз принимает сообщение, извлекает содержимое и создаёт новое сообщение средствами сети-получателя. Шлюз является доверенной точкой и видит содержимое.
- **Адресация уровня приложения.** Общего адреса, который обе сети понимают нативно, нет. Приложение хранит собственный постоянный ID контакта и таблицу соответствий.
- **Перевод на уровне сообщений, а не пакетов.** Побайтная пересборка пакетов не используется. Шлюз работает с содержимым сообщения и метаданными.
- **Только текст в первой версии.** Остальные типы добавляются по одному, с отдельным проектированием формата и ограничений.
- **Явность.** Шлюз не создаёт впечатления успешной доставки, если функция не поддерживается или доставка не подтверждена.
- **Объявления не пересылаются вслепую.** Announce-пакеты Reticulum распространяются по правилам режимов интерфейса (раздел 11). Шлюз должен учитывать эти правила, иначе LoRa-сеть зальётся объявлениями.

## 3. Модель контакта

Запись контакта хранится в приложении:

- `contact_id` — постоянный ID контакта приложения (например, UUID)
- `display_name` — отображаемое имя
- `lxmf_destination` — Reticulum/LXMF destination hash собеседника
- `meshtastic_node_id` — настоящий ID узла Meshtastic (32-битное число, вид `!xxxxxxxx`)
- `meshtastic_short_name` — короткое имя, только для отображения
- `capabilities` — флаги поддерживаемых функций на стороне контакта
- `verified` — подтверждено ли соответствие пользователем вручную

Связывание на первом этапе ручное. Короткие имена не используются как ключ.

## 4. Формат envelope между шлюзом и приложением

Каждое сообщение, которое проходит через шлюз, оборачивается в envelope:

- `v` — версия протокола envelope
- `type` — тип сообщения (см. раздел 5)
- `msg_id` — уникальный ID сообщения, создаётся на стороне отправителя
- `origin_network` — сеть исходного отправителя: `reticulum` или `meshtastic`
- `origin_author` — имя или ID автора на исходной сети
- `origin_signature` — опционально: подпись автора (см. раздел 8)
- `ttl` — счётчик переходов через шлюзы, защита от петель
- `payload` — содержимое сообщения

## 5. Типы сообщений

| Тип | Reticulum → Meshtastic | Meshtastic → Reticulum | Статус |
|---|---|---|---|
| `text` | да | да | первая версия |
| `delivery_report` | да | да | первая версия |
| `nodeinfo` | да (уведомление о контакте) | да | обсуждается |
| `position` | нет | нет | не в первой версии |
| `file`, `image`, `voice`, `call` | нет | нет | не в первой версии, отдельное проектирование |
| `command`, `script`, `remote_exec` | запрещено | запрещено | не пересылается автоматически |

Для `text` действуют ограничения размера. Полезная нагрузка Meshtastic примерно 230 байт (проверить по текущей версии). Длинные сообщения режутся на части с номером и общим `msg_id`. Сборка выполняется на стороне получателя, если он поддерживает фрагментацию. Если нет, шлюз отправляет отказ с причиной.

## 6. Обработка сообщений

1. Шлюз получает сообщение от одной сети.
2. Проверяет `ttl` и `msg_id` по списку недавно обработанных. Дубликаты отбрасываются.
3. Ищет получателя в таблице контактов. Если соответствия нет, отправляет отказ отправителю.
4. Проверяет, поддерживает ли получатель тип сообщения. Если нет, отправляет отказ с причиной.
5. Формирует новое сообщение средствами сети-получателя и отправляет его.
6. Ждёт подтверждения доставки, если оно доступно в этой сети. Иначе помечает статус как «отправлено, без подтверждения».
7. Уведомляет отправителя о результате.

## 7. Ошибки и отказы

Шлюз всегда сообщает отправителю один из статусов:

- `delivered` — получено подтверждение от сети-получателя
- `sent_unconfirmed` — отправлено, подтверждения нет
- `unsupported_type` — получатель не поддерживает этот тип
- `no_contact` — соответствие не найдено
- `too_large` — сообщение не поместилось, фрагментация не поддерживается
- `gateway_error` — внутренняя ошибка шлюза
- `loop_dropped` — отброшено из-за TTL или дубликата

Текст уведомления в интерфейсе должен прямо говорить, что статус не означает «прочитано».

## 8. Безопасность

- Шлюз получает сообщения в расшифрованном виде. Шифрование одной сети не защищает от шлюза.
- Имя автора, которое передаёт шлюз, не проверяется. Любой может указать любое имя.
- Опционально: автор подписывает текст своим Reticulum-ключом, шлюз передаёт подпись. Проверить подпись могут только участники Reticulum. У Meshtastic такого механизма нет, поэтому это ограничение нужно документировать.
- Сквозное шифрование до конечного пользователя и управление ключами вынесены за пределы первой версии.
- Команды, скрипты и удалённое выполнение не пересылаются автоматически.
- Для Meshtastic шлюз использует канал с известным PSK. Все участники канала видят сообщения, отправленные через шлюз. Тип отправки (широковещательная или прямая) задаётся явно. Возможности прошивки для прямых сообщений проверить отдельно.
- Reticulum поддерживает IFAC (Interface Access Code). Если он включён на интерфейсе, пакеты без правильного кода отбрасываются. Для шлюза это вариант защиты от посторонних узлов на LoRa-стороне (проверить, поддерживается ли он нужным интерфейсом).

## 9. План прототипа

1. Текстовая пересылка в обе стороны.
2. Ручное связывание контактов между LXMF destination и Meshtastic node ID.
3. Явная индикация межсетевого сообщения в интерфейсе.
4. Статусы доставки и отказов по разделу 7.
5. Фрагментация текста по необходимости.
6. Добавление других типов по одному.

## 10. Пример пакета Meshtastic

Пример взят из документации Meshtastic: пакет с позицией, отправленный в широковещательный канал.

```
from: 305419896
to: 4294967295
channel: 0
id: 2271560481
hop_limit: 2
hop_start: 3
priority: DEFAULT
relay_node: 18
rx_time: 1772514955
rx_snr: -1.5
rx_rssi: -105
decoded {
   portnum: POSITION_APP
   payload: "latitude_i: 480000000 longitude_i: 110000000 altitude: 0 time: 1772514893 location_source: LOC_MANUAL precision_bits: 15"
   bitfield: 1
}
```

Что здесь важно для шлюза:

- `from` — ID отправителя в виде десятичного числа. Это 305419896, то есть `0x12345678`. Для шлюза его нужно хранить как `meshtastic_node_id` в таблице контактов.
- `to` — адресат. Значение 4294967295 равно `0xFFFFFFFF`, это широковещательная отправка. Для прямого сообщения здесь будет ID конкретного узла.
- `channel` — индекс канала. Шлюз должен знать, какой канал использует для связи.
- `id` — ID пакета. Используется для защиты от дубликатов (раздел 6, шаг 2).
- `hop_limit` и `hop_start` — оставшиеся и начальные переходы. В примере пакет прошёл один переход (3 − 2 = 1). Это поможет в оценке TTL и петель.
- `relay_node` — последний байт ID узла, который ретранслировал пакет (проверить по документации, как именно он задаётся).
- `rx_time`, `rx_snr`, `rx_rssi` — локальные метаданные приёма на ноде, которая логирует пакет. Они не передаются по эфиру, поэтому в envelope не нужны.
- `priority` — внутреннее поле маршрутизатора, в эфир не уходит. В envelope его не переносим.
- `decoded.portnum` — тип содержимого. `POSITION_APP` означает позицию, для текста будет `TEXT_MESSAGE_APP`.
- `decoded.payload` — здесь показано в человекочитаемом виде. В эфире это protobuf-сообщение `Position` (поля `latitude_i`, `longitude_i` и др.). Для разбора нужны protobuf-описания из `meshtastic/protobufs`.
- `bitfield` — служебные флаги, которые зависят от версии прошивки.

Пример также показывает, что широковещательный пакет с позицией и текстом приходит одинаково. Для шлюза различие видно только по `portnum`.

## 11. Формат пакета Reticulum и режимы интерфейсов

### 11.1. Структура пакета

Пакет Reticulum на проводе состоит из полей:

`[HEADER 2 байта] [IFAC, опционально] [ADDRESSES 16 или 32 байта] [CONTEXT 1 байт] [DATA 0–465 байт]`

- **HEADER, байт 1:** флаг IFAC, тип заголовка, context flag, тип распространения, тип destination и тип пакета.
- **HEADER, байт 2:** количество переходов (hops).
- **IFAC (Interface Access Code):** присутствует, только если установлен флаг IFAC. Длина от 1 до 64 байт, зависит от интерфейса и конфигурации.
- **ADDRESSES:** один или два адреса по 16 байт. Количество задаёт тип заголовка. Адреса — это SHA-256 хеши, обрезанные до 16 байт.
- **CONTEXT:** 1 байт, по которому Reticulum определяет контекст пакета.
- **DATA:** полезная нагрузка от 0 до 465 байт.

Значения полей:

- Тип пакета: `data` (00), `announce` (01), `link request` (10), `proof` (11).
- Тип destination: `single` (00), `group` (01), `plain` (10), `link` (11).
- Тип распространения: `broadcast` (0), `transport` (1).
- Тип заголовка: `type 1` — один адрес, `type 2` — два адреса.

Примерные размеры пакетов на проводе, без IFAC (проверить по версии RNS):

- Path Request: 51 байт
- Announce: 167 байт
- Link Request: 83 байта
- Link Proof: 115 байт
- Link RTT packet: 99 байт
- Link keepalive: 20 байт

### 11.2. Что это значит для шлюза

- **Размер DATA до 465 байт, а полезная нагрузка Meshtastic около 230.** Текст Reticulum надо резать на фрагменты, даже если он умещается в один DATA-блок. Заголовки Reticulum и Meshtastic тоже занимают место, поэтому реальный объём для текста меньше.
- **Announce 167 байт.** Теоретически он может поместиться в полезную нагрузку Meshtastic, но с учётом заголовка Meshtastic места остаётся мало. Вопрос: переносить ли announce через шлюз вообще или передавать только `nodeinfo` в своём envelope. Вариант с `nodeinfo` выглядит проще и экономнее.
- **Link-пакеты** (request, proof, RTT, keepalive) для шлюза не переносим в первой версии. Они завязаны на установку сквозного соединения между двумя конечными узлами, а шлюз такого соединения не даёт.
- **Поля `hops` и `propagation type`** Reticulum не переносим как есть. Для шлюза используем собственный `ttl` из envelope.
- **Адреса 16 байт** (хеши) и адреса Meshtastic (4 байта) не совпадают по размеру и смыслу. Это ещё одно обоснование таблицы контактов (раздел 3).

### 11.3. Режимы интерфейсов и распространение announce

Объявления (announce) Reticulum распространяются от интерфейса к интерфейсу в зависимости от режима каждого интерфейса. Режимы: `Full`, `AP`, `Boundary`, `Roaming`, `Gateway`, `Internal`.

Матрица: строка — источник announce, столбец — куда он переслан (✓ переслан, ✗ не переслан):

| источник ↓ / назначение → | Full | AP | Boundary | Roaming | Gateway | Internal |
|---|---|---|---|---|---|---|
| Full | ✓ | ✗ | ✓ | ✓ | ✓ | ✓ |
| Gateway | ✓ | ✗ | ✓ | ✓ | ✓ | ✓ |
| AP | ✓ | ✗ | ✓ | ✓ | ✓ | ✓ |
| Boundary | ✓ | ✗ | ✓ | ✗ | ✓ | ✗ |
| Internal | ✓ | ✗ | ✓ | ✗ | ✓ | ✓ |
| Roaming | ✓ | ✗ | ✗ | ✗ | ✓ | ✓ |

Схемы из второй картинки показывают то же правило по шагам: слева источники, которые принимаются в выбранный режим, справа режимы, куда announce уходит дальше. Точную логику лучше сверить в самом мануале, потому что я читал её по изображению.

Что это значит для шлюза:

- Интерфейс Meshtastic-стороны лучше сделать в режиме, который ограничивает распространение announce (например, `Boundary` или `Roaming`). Тогда объявления из LoRa-сети не будут лавинообразно уходить в другие интерфейсы. Конкретный выбор зависит от того, с какими сетями шлюз должен связывать.
- Из таблицы видно, что `AP` не получает announce ни из одного источника. Если шлюз работает как точка доступа, это стоит учесть.
- Выбор режима влияет на то, какие контакты видит каждая сторона. Это нужно описать в конфигурации шлюза.

Статус: режимы и размеры проверены по материалам, которые я получил. Точная конфигурация интерфейсов и поведение конкретной версии RNS проверяются по документации.

## 12. Библиотеки и API

Ссылки на библиотеки, которые будем использовать для разработки. Перед использованием каждую нужно проверить по документации и версии.

### 12.1. Meshtastic (Python)

- Установка: https://pypi.org/project/meshtastic/ (`pip install meshtastic`)
- Документация: https://python.meshtastic.org/

Что нужно выяснить по этой библиотеке:
- подписка на входящие сообщения через `pubsub`;
- отправка текста на конкретный узел и на широковещательный адрес;
- получение подтверждений (ACK) и ошибок отправки, это нужно для статусов `delivered` и `sent_unconfirmed`;
- поля `MeshPacket` и `Data` в актуальной версии и значения `portnum`.

### 12.2. LXMF (Python)

- Библиотека: https://pypi.org/project/lxmf/ (`pip install lxmf`)

Что нужно выяснить по этой библиотеке:
- создание `Destination` и объявление (announce);
- отправка `LXMessage` и колбэк о доставке;
- структура LXMF-сообщения: заголовок, подпись, поле для произвольных данных. Нужно, чтобы понять, куда класть `msg_id` и `ttl` из envelope;
- сохранение и загрузка identity, чтобы у шлюза был постоянный адрес.

Структура LXMF-сообщения, по имеющимся материалам:

```
Пункт назначения
Источник
Ed25519 подпись
Полезная нагрузка
    Временная метка
    Контент
    Титул
    Поля
```

Проверить по исходникам LXMF, какие поля обязательные и можно ли добавить в `Поля` свои данные для envelope.

### 12.3. Reticulum API (неподтверждённый источник)

- Ссылка: https://github.com/attermann/ReticulumAPI
- Статус: не проверено. Я не знаю, что это за проект, поддерживается ли он и соответствует ли текущей версии RNS. Использовать только после ручной проверки. Основной источник для RNS остаётся официальный репозиторий `markqvist/Reticulum` и его документация.

### 12.4. Экосистема LXMF

Клиенты, построенные на LXMF:
- Sideband
- MeshChatX
- Nomad Network
- Columba

Сообщество и утилиты для LXMF:
- LXMFy
- LXMF-Bot
- LXMF Messageboard
- LXMEvent
- RangeMap
- LXMF Tools

## 13. Источники

- Документация Meshtastic: https://meshtastic.org/docs/overview/
- Документация Python-библиотеки Meshtastic: https://python.meshtastic.org/
- Пакет Meshtastic на PyPI: https://pypi.org/project/meshtastic/
- Reticulum, понимание сети и формат пакетов: https://markqvist.github.io/Reticulum/manual/understanding.html#wire-format
- Пакет LXMF на PyPI: https://pypi.org/project/lxmf/
- Описания protobuf: репозиторий `meshtastic/protobufs`
- Reticulum: репозиторий `markqvist/Reticulum`, документация RNS и LXMF
- Reticulum API (не проверено): https://github.com/attermann/ReticulumAPI

## 14. Открытые вопросы

- Нужна ли подпись автора в первой версии или достаточно пометки «через шлюз».
- Как хранить ключ канала Meshtastic: в конфиге шлюза или в зашифрованном хранилище.
- Какой тип отправки в Meshtastic использовать по умолчанию: широковещательный или прямой.
- Какие значения portnum использовать для служебного трафика шлюза, чтобы не конфликтовать с официальными.
- Как отображать контакты, которые известны только по одной сети.
- Как задаётся `relay_node` и есть ли у него полное значение, а не только последний байт.
- Переносить ли announce через шлюз или заменить его на `nodeinfo` в envelope.
- Какой режим интерфейса выбрать для Meshtastic-стороны шлюза и для Reticulum-стороны.
- Поддерживает ли нужный интерфейс IFAC, и стоит ли его включать на LoRa-стороне.
- Что делает `ReticulumAPI` и можно ли на него опираться (раздел 12.3).
- Как работает ACK в Python-библиотеке Meshtastic и что возвращает отправка.
- Какой формат полей у LXMF-сообщения, и можно ли передать в нём `msg_id`.

---

## Итог обсуждения

**Что мы поняли:**
- Reticulum и Meshtastic нельзя напрямую соединить на уровне пакетов. У них разные адресные пространства, форматы, размеры и механизмы доставки.
- Рабочий вариант для прототипа — шлюз на уровне приложения, который принимает сообщение, извлекает содержимое и отправляет новое сообщение в сеть получателя.
- Адресация строится через таблицу контактов, которая связывает LXMF destination и Meshtastic node ID под постоянным ID приложения.
- Шлюз является доверенной точкой. Сквозной безопасности между пользователями разных сетей он не даёт.
- Поддержка функций различается. Текст реалистичен в первой версии. Звонки, файлы и картинки в Meshtastic практически не передаются из-за размера и скорости канала. Команды и удалённое выполнение не пересылаются.
- Реализация на Python. Meshtastic-часть работает через внешний процесс, который подключается к ноде по USB, TCP, BLE или MQTT. Reticulum-часть работает через RNS и LXMF.
- Собственный интерфейс Reticulum возможен в будущем, но начинать стоит с шлюза-приложения.
- Для анализа нужен уровень пакетов, а не эфира. Эфирный уровень понадобится позже, когда появится RNode.
- Пакеты Reticulum имеют фиксированную структуру: заголовок, адреса, контекст и данные до 465 байт. Announce распространяется по режимам интерфейсов, поэтому шлюз должен учитывать эти режимы, чтобы не создавать лавину объявлений.
- Для разработки есть официальные Python-библиотеки Meshtastic и LXMF с документацией. Их API нужно изучить перед кодом.



## Тест_1 Связь между узлами и  Логирование(-vvvv) 06.12.2026

┌──(kali㉿Kali)-[~]
└─$ rnsd -vvvv
[2026-12-06 11:25:12] [Debug]    Reticulum running in interpreted mode
[2026-12-06 11:25:12] [Verbose]  Loaded Transport Identity from storage
[2026-12-06 11:25:12] [Verbose]  Identity keys created for <037d01f59d35e4a53e5c8794a2a5cbf7>
[2026-12-06 11:25:12] [Debug]    Started dataplane ingress control: High/mid/low water marks are 921/696/102 packets
[2026-12-06 11:25:12] [Debug]    Started dataplane egress control
[2026-12-06 11:25:12] [Debug]    Started shared instance interface: Shared Instance[rns/default]
[2026-12-06 11:25:12] [Extra]    Cleaning resource and packet caches...
[2026-12-06 11:25:12] [Verbose]  Bringing up system interfaces...
[2026-12-06 11:25:12] [Extra]    AutoInterface[Default Interface] No link-local IPv6 address configured for lo, skipping interface
[2026-12-06 11:25:12] [Extra]    AutoInterface[Default Interface] Selecting link-local address fe80::a00:27ff:fe5b:ba7d for interface eth0
[2026-12-06 11:25:12] [Extra]    AutoInterface[Default Interface] Creating unicast discovery listener on eth0 with address fe80::a00:27ff:fe5b:ba7d
[2026-12-06 11:25:12] [Extra]    AutoInterface[Default Interface] Creating multicast discovery listener on eth0 with address ff12:0:d70b:fb1c:16e4:5e39:485e:31e1
[2026-12-06 11:25:12] [Extra]    AutoInterface[Default Interface] Selecting link-local address fe80::6d39:f9c0:8e3b:2ba0 for interface happ-xray
[2026-12-06 11:25:12] [Extra]    AutoInterface[Default Interface] Creating unicast discovery listener on happ-xray with address fe80::6d39:f9c0:8e3b:2ba0
[2026-12-06 11:25:12] [Extra]    AutoInterface[Default Interface] Creating multicast discovery listener on happ-xray with address ff12:0:d70b:fb1c:16e4:5e39:485e:31e1
[2026-12-06 11:25:12] [Extra]    AutoInterface[Default Interface] hardware MTU set to 1196
[2026-12-06 11:25:12] [Verbose]  AutoInterface[Default Interface] discovering peers for 1.92 seconds...
[2026-12-06 11:25:14] [Extra]    TCPServerInterface[Try Understand Reticulum/0.0.0.0:4242] hardware MTU set to 16384
[2026-12-06 11:25:14] [Verbose]  System interfaces are ready
[2026-12-06 11:25:14] [Debug]    Utilising cryptography backend "openssl, PyCA 51.0.0"
[2026-12-06 11:25:14] [Verbose]  Configuration loaded from /home/kali/.reticulum/config
[2026-12-06 11:25:14] [Verbose]  Loaded 0 known destinations from storage in 42.92µs
[2026-12-06 11:25:14] [Debug]    Unused path linger time is 1h and 45m
[2026-12-06 11:25:14] [Debug]    Loaded announce rate table from storage
[2026-12-06 11:25:14] [Verbose]  Loaded 0 path table entries from storage
[2026-12-06 11:25:14] [Verbose]  Loaded 0 tunnel table entries from storage
[2026-12-06 11:25:14] [Verbose]  Transport instance <5bd4389344f77b3054af07043ccc4f82> started
[2026-12-06 11:25:14] [Debug]    Starting stamp worker
[2026-12-06 11:25:14] [Notice]   Started rnsd version 1.6.1
[2026-12-06 11:26:12] [Verbose]  Accepting incoming TCP connection
[2026-12-06 11:26:12] [Extra]    TCPInterface[Client on Try Understand Reticulum/192.168.0.101:51774] hardware MTU set to 16384
[2026-12-06 11:26:12] [Verbose]  Spawned new TCPClient Interface: TCPInterface[Client on Try Understand Reticulum/192.168.0.101:51774]
[2026-12-06 11:26:12] [Pathing]  Tunnel endpoint <7ad009e05017a31c5de7df4f2d95bd874f68342fc7b9f7a0125cec5860c8733b> established.
[2026-12-06 11:26:14] [Debug]    Heap trimmed, RSS 52.47 MB
[2026-12-06 11:26:37] [Extra]    Unstamped path request for <8ab334b687e62653fea5fd2917f5590f>
[2026-12-06 11:26:37] [Pathing]  Path request for <8ab334b687e62653fea5fd2917f5590f> on TCPInterface[Client on Try Understand Reticulum/192.168.0.101:51774]
[2026-12-06 11:26:37] [Pathing]  Ignoring path request for <8ab334b687e62653fea5fd2917f5590f> on TCPInterface[Client on Try Understand Reticulum/192.168.0.101:51774], no path known
[2026-12-06 11:26:45] [Verbose]  Accepting incoming TCP connection
[2026-12-06 11:26:45] [Extra]    TCPInterface[Client on Try Understand Reticulum/192.168.0.124:59854] hardware MTU set to 16384
[2026-12-06 11:26:45] [Verbose]  Spawned new TCPClient Interface: TCPInterface[Client on Try Understand Reticulum/192.168.0.124:59854]
[2026-12-06 11:26:45] [Pathing]  Tunnel endpoint <8efd4739a712df2fc8a3a8c43289854ba51fd14fd22eb1d6e4e3c54cdd7e433a> established.
[2026-12-06 11:27:24] [Pathing]  Stamped path request for <1c8dd46a74171227e13896967050357b> with value 18.1015625
[2026-12-06 11:27:24] [Pathing]  Path request for <1c8dd46a74171227e13896967050357b> on TCPInterface[Client on Try Understand Reticulum/192.168.0.124:59854]
[2026-12-06 11:27:24] [Pathing]  Ignoring path request for <1c8dd46a74171227e13896967050357b> on TCPInterface[Client on Try Understand Reticulum/192.168.0.124:59854], no path known
[2026-12-06 11:27:26] [Extra]    In-flight path request entry for <8ab334b687e62653fea5fd2917f5590f> timed out and was removed
[2026-12-06 11:27:26] [Extra]    Removed 1 in-flight path request entry
[2026-12-06 11:27:30] [Pathing]  Stamped path request for <bb72ea78f81ee7c9ce6201dd5834ef27> with value 18.96484375
[2026-12-06 11:27:30] [Pathing]  Path request for <bb72ea78f81ee7c9ce6201dd5834ef27> on TCPInterface[Client on Try Understand Reticulum/192.168.0.124:59854]
[2026-12-06 11:27:30] [Pathing]  Ignoring path request for <bb72ea78f81ee7c9ce6201dd5834ef27> on TCPInterface[Client on Try Understand Reticulum/192.168.0.124:59854], no path known
[2026-12-06 11:27:36] [Pathing]  Stamped path request for <bb72ea78f81ee7c9ce6201dd5834ef27> with value 17.45703125
[2026-12-06 11:27:36] [Pathing]  Path request on TCPInterface[Client on Try Understand Reticulum/192.168.0.124:59854] for <bb72ea78f81ee7c9ce6201dd5834ef27> already in-flight, batching to existing
[2026-12-06 11:27:47] [Pathing]  Skipping ingress limit check for <bb72ea78f81ee7c9ce6201dd5834ef27> due to waiting path requests
[2026-12-06 11:27:47] [Extra]    Valid announce for <bb72ea78f81ee7c9ce6201dd5834ef27> (v:n) 1 hops away, received on TCPInterface[Client on Try Understand Reticulum/192.168.0.101:51774]
[2026-12-06 11:27:47] [Pathing]  Got matching announce, answering waiting discovery path request for <bb72ea78f81ee7c9ce6201dd5834ef27> on TCPInterface[Client on Try Understand Reticulum/192.168.0.124:59854]
[2026-12-06 11:27:47] [Pathing]  Destination <bb72ea78f81ee7c9ce6201dd5834ef27> (v:n) is now 1 hops away via <bb72ea78f81ee7c9ce6201dd5834ef27> on TCPInterface[Client on Try Understand Reticulum/192.168.0.101:51774]
[2026-12-06 11:27:47] [Pathing]  Path to <bb72ea78f81ee7c9ce6201dd5834ef27> associated with tunnel <7ad009e05017a31c5de7df4f2d95bd874f68342fc7b9f7a0125cec5860c8733b>
[2026-12-06 11:27:47] [Extra]    Valid announce for <b72bd560dea9f56d6d74f6278de97b8d> (v:n) 1 hops away, received on TCPInterface[Client on Try Understand Reticulum/192.168.0.101:51774]
[2026-12-06 11:27:47] [Pathing]  Destination <b72bd560dea9f56d6d74f6278de97b8d> (v:n) is now 1 hops away via <b72bd560dea9f56d6d74f6278de97b8d> on TCPInterface[Client on Try Understand Reticulum/192.168.0.101:51774]
[2026-12-06 11:27:47] [Pathing]  Path to <b72bd560dea9f56d6d74f6278de97b8d> associated with tunnel <7ad009e05017a31c5de7df4f2d95bd874f68342fc7b9f7a0125cec5860c8733b>
[2026-12-06 11:27:47] [Extra]    Valid announce for <bb72ea78f81ee7c9ce6201dd5834ef27> (v:n) 1 hops away, received on TCPInterface[Client on Try Understand Reticulum/192.168.0.101:51774]
[2026-12-06 11:27:47] [Pathing]  Destination <bb72ea78f81ee7c9ce6201dd5834ef27> (v:n) is now 1 hops away via <bb72ea78f81ee7c9ce6201dd5834ef27> on TCPInterface[Client on Try Understand Reticulum/192.168.0.101:51774]
[2026-12-06 11:27:47] [Pathing]  Path to <bb72ea78f81ee7c9ce6201dd5834ef27> associated with tunnel <7ad009e05017a31c5de7df4f2d95bd874f68342fc7b9f7a0125cec5860c8733b>
[2026-12-06 11:27:47] [Extra]    Valid announce for <b72bd560dea9f56d6d74f6278de97b8d> (v:n) 1 hops away, received on TCPInterface[Client on Try Understand Reticulum/192.168.0.101:51774]
[2026-12-06 11:27:47] [Pathing]  Destination <b72bd560dea9f56d6d74f6278de97b8d> (v:n) is now 1 hops away via <b72bd560dea9f56d6d74f6278de97b8d> on TCPInterface[Client on Try Understand Reticulum/192.168.0.101:51774]
[2026-12-06 11:27:47] [Pathing]  Path to <b72bd560dea9f56d6d74f6278de97b8d> associated with tunnel <7ad009e05017a31c5de7df4f2d95bd874f68342fc7b9f7a0125cec5860c8733b>
[2026-12-06 11:27:47] [Extra]    Valid announce for <bb72ea78f81ee7c9ce6201dd5834ef27> (v:n) 1 hops away, received on TCPInterface[Client on Try Understand Reticulum/192.168.0.101:51774]
[2026-12-06 11:27:47] [Extra]    Valid announce for <b72bd560dea9f56d6d74f6278de97b8d> (v:n) 1 hops away, received on TCPInterface[Client on Try Understand Reticulum/192.168.0.101:51774]
[2026-12-06 11:27:47] [Extra]    Valid announce for <bb72ea78f81ee7c9ce6201dd5834ef27> (v:n) 1 hops away, received on TCPInterface[Client on Try Understand Reticulum/192.168.0.101:51774]
[2026-12-06 11:27:47] [Extra]    Valid announce for <b72bd560dea9f56d6d74f6278de97b8d> (v:n) 1 hops away, received on TCPInterface[Client on Try Understand Reticulum/192.168.0.101:51774]
[2026-12-06 11:27:48] [Extra]    Valid announce for <bb72ea78f81ee7c9ce6201dd5834ef27> (v:n) 1 hops away, received on TCPInterface[Client on Try Understand Reticulum/192.168.0.101:51774]
[2026-12-06 11:27:48] [Extra]    Valid announce for <b72bd560dea9f56d6d74f6278de97b8d> (v:n) 1 hops away, received on TCPInterface[Client on Try Understand Reticulum/192.168.0.101:51774]
[2026-12-06 11:27:48] [Pathing]  Rebroadcasting announce for <bb72ea78f81ee7c9ce6201dd5834ef27> with hop count 1
[2026-12-06 11:27:48] [Pathing]  Rebroadcasting announce for <b72bd560dea9f56d6d74f6278de97b8d> with hop count 1
[2026-12-06 11:27:48] [Extra]    Added announce to queue (height 1) on AutoInterface[Default Interface] for processing in 8ms 886µs
[2026-12-06 11:27:48] [Extra]    Added announce to queue (height 1) on TCPServerInterface[Try Understand Reticulum/0.0.0.0:4242] for processing in 8ms 363µs
[2026-12-06 11:27:48] [Extra]    Added announce to queue (height 1) on TCPInterface[Client on Try Understand Reticulum/192.168.0.101:51774] for processing in 7ms 844µs
[2026-12-06 11:27:48] [Extra]    Added announce to queue (height 1) on TCPInterface[Client on Try Understand Reticulum/192.168.0.124:59854] for processing in 7ms 391µs
[2026-12-06 11:27:48] [Extra]    Valid announce for <bb72ea78f81ee7c9ce6201dd5834ef27> (v:n) 1 hops away, received on TCPInterface[Client on Try Understand Reticulum/192.168.0.101:51774]
[2026-12-06 11:27:48] [Extra]    Valid announce for <b72bd560dea9f56d6d74f6278de97b8d> (v:n) 1 hops away, received on TCPInterface[Client on Try Understand Reticulum/192.168.0.101:51774]
[2026-12-06 11:27:48] [Extra]    Valid announce for <bb72ea78f81ee7c9ce6201dd5834ef27> (v:n) 1 hops away, received on TCPInterface[Client on Try Understand Reticulum/192.168.0.101:51774]
[2026-12-06 11:27:48] [Pathing]  Destination <bb72ea78f81ee7c9ce6201dd5834ef27> (v:n) is now 1 hops away via <bb72ea78f81ee7c9ce6201dd5834ef27> on TCPInterface[Client on Try Understand Reticulum/192.168.0.101:51774]
[2026-12-06 11:27:48] [Pathing]  Path to <bb72ea78f81ee7c9ce6201dd5834ef27> associated with tunnel <7ad009e05017a31c5de7df4f2d95bd874f68342fc7b9f7a0125cec5860c8733b>
[2026-12-06 11:27:48] [Extra]    Valid announce for <b72bd560dea9f56d6d74f6278de97b8d> (v:n) 1 hops away, received on TCPInterface[Client on Try Understand Reticulum/192.168.0.101:51774]
[2026-12-06 11:27:48] [Pathing]  Destination <b72bd560dea9f56d6d74f6278de97b8d> (v:n) is now 1 hops away via <b72bd560dea9f56d6d74f6278de97b8d> on TCPInterface[Client on Try Understand Reticulum/192.168.0.101:51774]
[2026-12-06 11:27:48] [Pathing]  Path to <b72bd560dea9f56d6d74f6278de97b8d> associated with tunnel <7ad009e05017a31c5de7df4f2d95bd874f68342fc7b9f7a0125cec5860c8733b>
[2026-12-06 11:27:48] [Extra]    Valid announce for <bb72ea78f81ee7c9ce6201dd5834ef27> (v:n) 1 hops away, received on TCPInterface[Client on Try Understand Reticulum/192.168.0.101:51774]
[2026-12-06 11:27:48] [Extra]    Valid announce for <b72bd560dea9f56d6d74f6278de97b8d> (v:n) 1 hops away, received on TCPInterface[Client on Try Understand Reticulum/192.168.0.101:51774]
[2026-12-06 11:27:48] [Extra]    Proof received on correct interface, transporting it via TCPInterface[Client on Try Understand Reticulum/192.168.0.124:59854]
[2026-12-06 11:27:49] [Extra]    Valid announce for <bb72ea78f81ee7c9ce6201dd5834ef27> (v:n) 1 hops away, received on TCPInterface[Client on Try Understand Reticulum/192.168.0.101:51774]
[2026-12-06 11:27:49] [Extra]    Valid announce for <b72bd560dea9f56d6d74f6278de97b8d> (v:n) 1 hops away, received on TCPInterface[Client on Try Understand Reticulum/192.168.0.101:51774]
[2026-12-06 11:27:49] [Pathing]  Rebroadcasting announce for <bb72ea78f81ee7c9ce6201dd5834ef27> with hop count 1
[2026-12-06 11:27:49] [Pathing]  Rebroadcasting announce for <b72bd560dea9f56d6d74f6278de97b8d> with hop count 1
[2026-12-06 11:27:49] [Extra]    Added announce to queue (height 1) on AutoInterface[Default Interface] for processing in 8ms 985µs
[2026-12-06 11:27:49] [Extra]    Added announce to queue (height 1) on TCPServerInterface[Try Understand Reticulum/0.0.0.0:4242] for processing in 8ms 264µs
[2026-12-06 11:27:49] [Extra]    Added announce to queue (height 1) on TCPInterface[Client on Try Understand Reticulum/192.168.0.101:51774] for processing in 7ms 803µs
[2026-12-06 11:27:49] [Extra]    Added announce to queue (height 1) on TCPInterface[Client on Try Understand Reticulum/192.168.0.124:59854] for processing in 7ms 377µs
[2026-12-06 11:27:49] [Extra]    Valid announce for <bb72ea78f81ee7c9ce6201dd5834ef27> (v:n) 1 hops away, received on TCPInterface[Client on Try Understand Reticulum/192.168.0.101:51774]
[2026-12-06 11:27:49] [Extra]    Valid announce for <b72bd560dea9f56d6d74f6278de97b8d> (v:n) 1 hops away, received on TCPInterface[Client on Try Understand Reticulum/192.168.0.101:51774]
[2026-12-06 11:27:55] [Pathing]  Rebroadcasting announce for <bb72ea78f81ee7c9ce6201dd5834ef27> with hop count 1
[2026-12-06 11:27:55] [Pathing]  Rebroadcasting announce for <b72bd560dea9f56d6d74f6278de97b8d> with hop count 1
[2026-12-06 11:27:55] [Extra]    Added announce to queue (height 1) on AutoInterface[Default Interface] for processing in 8ms 924µs
[2026-12-06 11:27:55] [Extra]    Added announce to queue (height 1) on TCPServerInterface[Try Understand Reticulum/0.0.0.0:4242] for processing in 8ms 438µs
[2026-12-06 11:27:55] [Extra]    Added announce to queue (height 1) on TCPInterface[Client on Try Understand Reticulum/192.168.0.101:51774] for processing in 7ms 941µs
[2026-12-06 11:27:55] [Extra]    Added announce to queue (height 1) on TCPInterface[Client on Try Understand Reticulum/192.168.0.124:59854] for processing in 7ms 423µs
[2026-12-06 11:27:56] [Extra]    Completed announce processing for <bb72ea78f81ee7c9ce6201dd5834ef27>, local rebroadcast limit reached
[2026-12-06 11:27:56] [Extra]    Completed announce processing for <b72bd560dea9f56d6d74f6278de97b8d>, local rebroadcast limit reached



## Test_2 Захват пакетов через WireShark: 06.12.2026
1) 7E        метка начала письма
2) 50        шапка: «адресов два, письмо нужно переслать дальше»
3) 00        сколько раз письмо уже пересылали (пока 0)
5bd4389344f77b3054af07043ccc4f82   адрес ретранслятора, то есть самой Kali
bb72ea78f81ee7c9ce6201dd5834ef27   адрес получателя
8ab334b687e62653fea5fd2917f5590f - адресс отправителя

## Итог 1.0

LXMF - Адрес полученый из Публичного ключа

Публичный ключ у узла Reticulum состоит из двух частей: один для шифрования (X25519), один для подписей (Ed25519).
 Вместе это 64 байта.

 Адрес (16 байт, 32 hex-символа) получается хешированием этого публичного ключа вместе с названием приложения (lxmf.delivery). Хеш короче и удобнее для маршрутизации, но обратно из него ключ не восстановить.

 публичный ключ, которым реально шифруют, передаётся отдельно, в пакетах announce.


 Проблемы расшифровки через Приватный ключ:
-В Reticulum у связи (Link) свои ключи: они создаются заново для каждой сессии (ephemeral keys). Приватный ключ узла используется только для установки соединения. Поэтому содержимое Link-трафика по одному приватному ключу не расшифровать. Это так называемая прямая секретность (forward secrecy). Проверь в исходниках Link.py.
-Одиночные пакеты (DATA на SINGLE destination) шифруются с ephemeral ключом отправителя, и получатель выводит общий ключ из своего приватного. Тут приватный ключ работает, но нужна обвязка на Python через RNS API.