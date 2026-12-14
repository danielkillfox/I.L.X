class Meshtastic: ## Таблица для пакетов Meshtastic
    def __init__(self,from_id,to_id,channel,id,hop_limit,hop_start,priority,relay_node,rx_time,rx_snr):
        self.from_id = from_id
        self.to_id = to_id
        self.id = id


class Reticulum:
    def __init__(self,destination_hash):
        self.destination_hash: destination_hash
        