import re
from datetime import datetime
import pytz


def get_current_date():
    tz = pytz.timezone('Europe/Moscow')
    return datetime.now(tz).strftime('%d.%m.%Y')


def parse_work_report(text):
    """
    Парсинг текста с объемами работ
    Теперь принимает более гибкие форматы
    """
    work_data = {
        'nadzemnye': 0.0,
        'podzemnye': 0.0,
        'prg': 0,
        'res': 0
    }

    try:
        # Более гибкие паттерны для поиска чисел
        patterns = {
            'nadzemnye': [
                r'Надземные\s*газопроводы:\s*([\d.,]+)\s*км',
                r'Надземные:\s*([\d.,]+)\s*км',
                r'Надземные\s*([\d.,]+)\s*км'
            ],
            'podzemnye': [
                r'Подземные\s*газопроводы:\s*([\d.,]+)\s*км',
                r'Подземные:\s*([\d.,]+)\s*км',
                r'Подземные\s*([\d.,]+)\s*км'
            ],
            'prg': [
                r'ПРГ:\s*(\d+)\s*шт',
                r'ПРГ\s*(\d+)\s*шт'
            ],
            'res': [
                r'РЭС:\s*(\d+)\s*шт',
                r'РЭС\s*(\d+)\s*шт'
            ]
        }

        for key, pattern_list in patterns.items():
            for pattern in pattern_list:
                match = re.search(pattern, text, re.IGNORECASE)
                if match:
                    value = match.group(1).replace(',', '.')
                    if key in ['nadzemnye', 'podzemnye']:
                        work_data[key] = float(value)
                    else:
                        work_data[key] = int(value)
                    break  # Нашли первое совпадение, выходим из цикла паттернов

    except Exception as e:
        print(f"Ошибка парсинга отчета: {e}")

    return work_data


def validate_work_report(text):
    """Улучшенная валидация формата отчета о работах"""
    # Проверяем, что текст содержит хотя бы одну корректную запись
    valid_patterns = [
        r'Надземные\s*газопроводы?\s*:?\s*[\d.,]+\s*км',
        r'Подземные\s*газопроводы?\s*:?\s*[\d.,]+\s*км',
        r'ПРГ\s*:?\s*\d+\s*шт',
        r'РЭС\s*:?\s*\d+\s*шт'
    ]

    # Проверяем наличие хотя бы одного валидного поля
    has_valid_data = False
    for pattern in valid_patterns:
        if re.search(pattern, text, re.IGNORECASE):
            has_valid_data = True
            break

    if not has_valid_data:
        return False

    # Дополнительная проверка: парсим и проверяем, что все значения >= 0
    try:
        work_data = parse_work_report(text)
        if (work_data['nadzemnye'] < 0 or work_data['podzemnye'] < 0 or
                work_data['prg'] < 0 or work_data['res'] < 0):
            return False
    except:
        return False

    return True


def format_final_report(context):
    """Форматирование финального отчета для пользователя"""
    user_data = context.user_data
    work_done = user_data.get('work_done', {})

    report_text = f"""✅ Отчет отправлен!

Дата: {get_current_date()}
Бригада: {user_data.get('brigade', 'Не указана')}
Объект: {user_data.get('object', 'Не указан')}

Выполненные работы:"""

    # Добавляем все значения, даже нулевые, для прозрачности
    report_text += f"\n• Надземные газопроводы: {work_done.get('nadzemnye', 0)} км"
    report_text += f"\n• Подземные газопроводы: {work_done.get('podzemnye', 0)} км"
    report_text += f"\n• ПРГ: {work_done.get('prg', 0)} шт"
    report_text += f"\n• РЭС: {work_done.get('res', 0)} шт"

    # Информация о проблемах
    if user_data.get('has_problems'):
        report_text += f"\n\nПроблемы: есть - {user_data.get('problem_text', 'Не указано')}"
    else:
        report_text += "\n\nПроблемы: нет"

    return report_text


def get_work_report_example():
    """Возвращает пример формата для отображения"""
    return """📝 *Пример правильного формата:*

Надземные газопроводы: 0 км
Подземные газопроводы: 4.2 км  
ПРГ: 2 шт
РЭС: 1 шт

💡 *Можно использовать сокращения:*
- Надземные: 2 км
- Подземные: 1.5 км
- ПРГ 3 шт
- РЭС 1 шт"""