from __future__ import annotations
import os
import time
from dataclasses import dataclass
from typing import Callable
import LXMF
import RNS




@dataclass(frozen=True)
class MessagePart:
    message_id: str ## String информация
    index: int ## Цифровая информация
    total: int
    data: bytes ##Содержимое в битах


class LXMFReceiver:
    def __init__(
        self,

        on_part:Callable[[MessagePart],None]
            
            
            ):