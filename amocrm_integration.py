import requests
import json
from config import *

class AmoCRMIntegration:
    def __init__(self):
        self.base_url = f"https://{AMOCRM_DOMAIN}.amocrm.ru/api/v4"
        self.headers = {
            'Authorization': f'Bearer {AMOCRM_ACCESS_TOKEN}',
            'Content-Type': 'application/json'
        }

    def get_brigades_list(self):
        """Получение списка бригад из amoCRM"""
        if DEMO_MODE:
            return [{"id": i+1, "name": brigade} for i, brigade in enumerate(DEMO_BRIGADES)]  # ← ИЗМЕНЕНО

        try:
            response = requests.get(
                f"{self.base_url}/contacts?query=бригада",
                headers=self.headers
            )
            response.raise_for_status()

            brigades = []
            contacts = response.json().get('_embedded', {}).get('contacts', [])
            for contact in contacts:
                contact_id = contact.get('id')
                name = contact.get('name', 'Неизвестный')
                brigades.append({"id": contact_id, "name": name})  # ← ИЗМЕНЕНО

            return brigades if brigades else [{"id": i+1, "name": brigade} for i, brigade in enumerate(DEMO_BRIGADES)]  # ← ИЗМЕНЕНО

        except Exception as e:
            print(f"Ошибка получения бригад из amoCRM: {e}")
            return [{"id": i+1, "name": brigade} for i, brigade in enumerate(DEMO_BRIGADES)]  # ← ИЗМЕНЕНО

    def get_active_objects(self):
        """Получение активных объектов из amoCRM"""
        if DEMO_MODE:
            return [{"id": i+1, "name": obj} for i, obj in enumerate(DEMO_OBJECTS)]  # ← ИЗМЕНЕНО

        try:
            response = requests.get(
                f"{self.base_url}/leads?filter[pipeline_id]={AMOCRM_PIPELINE_ID}",
                headers=self.headers
            )
            response.raise_for_status()

            objects = []
            leads = response.json().get('_embedded', {}).get('leads', [])
            for lead in leads:
                lead_id = lead.get('id')
                lead_name = lead.get('name', 'Объект без названия')
                objects.append({"id": lead_id, "name": lead_name})  # ← ИЗМЕНЕНО

            return objects if objects else [{"id": i+1, "name": obj} for i, obj in enumerate(DEMO_OBJECTS)]  # ← ИЗМЕНЕНО

        except Exception as e:
            print(f"Ошибка получения объектов из amoCRM: {e}")
            return [{"id": i+1, "name": obj} for i, obj in enumerate(DEMO_OBJECTS)]  # ← ИЗМЕНЕНО

    def send_report_to_amocrm(self, report_data):
        """Отправка отчета в amoCRM"""
        if DEMO_MODE:
            print(f"ДЕМО РЕЖИМ: Отчет отправлен в amoCRM")
            print(f"Данные: {json.dumps(report_data, ensure_ascii=False, indent=2)}")
            return True

        try:
            # 1. Создание примечания к сделке
            note_text = self._format_report_text(report_data)
            note_data = {
                "entity_id": report_data['amocrm_lead_id'],  # ← Теперь здесь реальный ID
                "note_type": "common",
                "params": {
                    "text": note_text
                }
            }

            response = requests.post(
                f"{self.base_url}/leads/notes",
                headers=self.headers,
                json=note_data
            )
            response.raise_for_status()

            print(f"Отчет успешно отправлен в amoCRM для сделки {report_data['amocrm_lead_id']}")
            return True

        except Exception as e:
            print(f"Ошибка отправки отчета в amoCRM: {e}")
            return False

    def _format_report_text(self, report_data):
        """Форматирование текста отчета для amoCRM"""
        text = f"""📊 Ежедневный отчет бригады

Дата: {report_data['date']}
Бригада: {report_data['brigade']}
Объект: {report_data['object']}

Выполненные работы:
"""

        work_done = report_data['work_done']
        if work_done.get('nadzemnye', 0) > 0:
            text += f"• Надземные газопроводы: {work_done['nadzemnye']} км\n"
        if work_done.get('podzemnye', 0) > 0:
            text += f"• Подземные газопроводы: {work_done['podzemnye']} км\n"
        if work_done.get('prg', 0) > 0:
            text += f"• ПРГ: {work_done['prg']} шт\n"
        if work_done.get('res', 0) > 0:
            text += f"• РЭС: {work_done['res']} шт\n"

        if report_data['has_problems']:
            text += f"\n⚠️ Проблемы: {report_data['problem_text']}\n"
        else:
            text += "\n✅ Проблемы отсутствуют\n"

        if report_data.get('photos'):
            text += f"\n📎 Прикреплено фото: {len(report_data['photos'])} шт."

        return text