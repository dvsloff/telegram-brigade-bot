import os
from dotenv import load_dotenv

load_dotenv()

# Telegram Bot Token
BOT_TOKEN = os.getenv('BOT_TOKEN')

# amoCRM configuration
AMOCRM_DOMAIN = os.getenv('AMOCRM_DOMAIN')
AMOCRM_ACCESS_TOKEN = os.getenv('AMOCRM_ACCESS_TOKEN')
AMOCRM_PIPELINE_ID = os.getenv('AMOCRM_PIPELINE_ID', '12345')

# Для демо-режима (если нет доступа к amoCRM)
DEMO_MODE = os.getenv('DEMO_MODE', 'True').lower() == 'true'

# Demo data
DEMO_BRIGADES = [
    "Иванов Иван",
    "Петров Алексей",
    "Сидоров Дмитрий"
]

DEMO_OBJECTS = [
    "г. Прохладный, ул. Шаумяна (РЭС, подземный)",
    "г. Баксан, магистральный газопровод (надземный)",
    "г. Асбест, ГРП №2 (ПРГ)"
]