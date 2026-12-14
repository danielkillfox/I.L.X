# Будущие аннотации типов: позволяют писать типы вроде list[str] в старых версиях Python.
from __future__ import annotations

# os: создание папок и работа с путями к файлам.
import os
# time: пауза в главном цикле, чтобы процесс не загружал процессор.
import time
# dataclass: короткое объявление класса-контейнера для данных.
from dataclasses import dataclass
# Callable: тип для описания функции-обработчика, которую передаём извне.
from typing import Callable

# LXMF: протокол сообщений поверх Reticulum (доставка, шифрование, маршрутизация).
import LXMF
# RNS: ядро Reticulum (сеть, identity-ключи, адреса назначения).
import RNS


# frozen=True делает объект неизменяемым: после создания поля нельзя поменять.
# Это безопаснее, когда одна и та же часть передаётся в несколько мест.
@dataclass(frozen=True)
class MessagePart:
    # Идентификатор сообщения (хеш LXMF в hex). Нужен, чтобы понимать, к какому сообщению относится часть.
    message_id: str
    # Номер части, нумерация с нуля. Для целого сообщения сейчас всегда 0.
    index: int          # Нумерация с нуля
    # Сколько всего частей в сообщении. Сейчас всегда 1.
    total: int
    # Содержимое части в байтах.
    data: bytes


class LXMFReceiver:
    # Класс, который принимает LXMF-сообщения и передаёт их дальше через on_part.
    def __init__(
        self,
        # Функция, которую вызовем для каждой полученной части сообщения.
        on_part: Callable[[MessagePart], None],
        # Папка, где LXMF хранит свои данные и где лежит файл identity.
        storage_path: str = "./lxmf-storage",
        # Имя, которое видят другие узлы при announce. Не влияет на адрес.
        display_name: str = "LXMF receiver",
    ):
        # Сохраняем обработчик, чтобы вызывать его из _receive.
        self.on_part = on_part

        # Создаём папку хранения, если её нет. exist_ok=True: не ошибка, если уже существует.
        os.makedirs(storage_path, exist_ok=True)

        # Запускаем Reticulum. Читает конфиг из ~/.reticulum/config.
        self.reticulum = RNS.Reticulum()
        # Маршрутизатор LXMF: отвечает за приём, отправку и хранение сообщений.
        self.router = LXMF.LXMRouter(storagepath=storage_path)

        # Постоянная identity: адрес не меняется между запусками.
        # Ключ сохраняется в файл, при следующем старте загружается из него.
        identity_path = os.path.join(storage_path, "identity")
        if os.path.isfile(identity_path):
            # Файл уже есть: загружаем старый ключ.
            self.identity = RNS.Identity.from_file(identity_path)
        else:
            # Первый запуск: создаём новый ключ и сохраняем его.
            self.identity = RNS.Identity()
            self.identity.to_file(identity_path)

        # Регистрируем identity как точку доставки. Из неё получается destination с адресом.
        self.destination = self.router.register_delivery_identity(
            self.identity,
            display_name=display_name,
        )
        # Указываем, какую функцию вызывать при получении сообщения для этого адреса.
        self.router.register_delivery_callback(self._receive)

    @property
    # property: обращаемся как к полю (receiver.address_hash), без скобок.
    def address_hash(self) -> str:
        """Хеш назначения в hex — его можно сообщить отправителю."""
        # destination.hash — байты, hex() переводит их в строку вида "8ab3...".
        return self.destination.hash.hex()

    def announce(self) -> None:
        """Объявляет адрес в сети Reticulum."""
        # Рассылает в сеть, что этот адрес существует, чтобы другие узлы могли его найти.
        self.router.announce(self.destination.hash)

    def _receive(self, message) -> None:
        # Вызывается LXMF при получении сообщения. Подчёркивание в начале: метод для внутреннего использования.
        # Содержимое сообщения может быть строкой или байтами, приводим к байтам.
        content = message.content
        if isinstance(content, str):
            # Строка переводится в байты в кодировке UTF-8.
            payload = content.encode("utf-8")
        elif isinstance(content, bytes):
            # Уже байты, ничего не меняем.
            payload = content
        else:
            # Запасной вариант для других типов.
            payload = bytes(content)

        # Идентификатор, который LXMF уже вычислил для сообщения.
        # Используем его, а не свой хеш, чтобы не было совпадений.
        message_id = message.hash.hex()

        # Передаём всё сообщение как одну часть (пока без фрагментации).
        self.on_part(MessagePart(
            message_id=message_id,
            index=0,   # Первая и единственная часть
            total=1,   # Всего частей: одна
            data=payload,
        ))

        # Служебная строка в консоль: видно, что сообщение пришло и какого размера.
        print(f"Получено сообщение {message_id}: {len(payload)} байт")


def handle_part(part: MessagePart) -> None:
    # Обработчик частей: пока просто печатает текст. Позже здесь будет отправка в Meshtastic.
    # Байты переводим в текст. errors="replace" заменяет непонятные байты знаком �, а не падает.
    text = part.data.decode("utf-8", errors="replace")
    # Печатаем идентификатор в квадратных скобках и сам текст.
    print(f"[{part.message_id}] {text}")


# Блок выполняется только при прямом запуске файла (python файл.py), не при импорте.
if __name__ == "__main__":
    # Создаём приёмник и передаём ему функцию handle_part.
    receiver = LXMFReceiver(on_part=handle_part)

    # Выводим адрес, который нужно указать отправителю (например, в MeshChat).
    print("Адрес получателя:", receiver.address_hash)
    # Объявляем адрес в сети, чтобы его нашли другие узлы.
    receiver.announce()

    # Держим процесс запущенным, чтобы принимать сообщения.
    try:
        while True:
            # Пауза в секунду: процесс ждёт, не занимая процессор.
            time.sleep(1)
    except KeyboardInterrupt:
        # Ctrl+C завершает цикл без ошибки и выводит сообщение.
        print("Завершение.")