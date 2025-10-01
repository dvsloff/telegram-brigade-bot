import logging
import sys
import warnings


# Игнорируем предупреждения
warnings.filterwarnings("ignore", message="pkg_resources is deprecated")

from telegram import (
    Update,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
    InlineKeyboardMarkup,
    InlineKeyboardButton
)
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    ConversationHandler,
    filters
)

from config import *
from amocrm_integration import AmoCRMIntegration
from utils import parse_work_report, format_final_report, validate_work_report, get_current_date, get_work_report_example
# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Состояния диалога
BRIGADE, OBJECT, WORK_REPORT, PROBLEMS, PROBLEM_DESCRIPTION, PHOTOS = range(6)

# Инициализация интеграции с amoCRM
amocrm = AmoCRMIntegration()


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Начало диалога - выбор бригады"""
    try:
        context.user_data.clear()
        brigades = amocrm.get_brigades_list()

        # ← ИЗМЕНЕНО: добавляем кнопку отмены
        keyboard = [[brigade["name"]] for brigade in brigades]
        keyboard.append(["❌ Отмена"])  # ← ДОБАВЛЕНО
        reply_markup = ReplyKeyboardMarkup(keyboard, one_time_keyboard=True, resize_keyboard=True)

        await update.message.reply_text(
            "👷 Добро пожаловать! Выберите вашу бригаду из списка:",
            reply_markup=reply_markup
        )

        context.user_data['available_brigades'] = brigades
        return BRIGADE
    except Exception as e:
        logger.error(f"Ошибка в start: {e}")
        await update.message.reply_text("❌ Произошла ошибка. Попробуйте снова.")
        return ConversationHandler.END


async def brigade_chosen(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обработка выбора бригады"""
    try:
        selected_brigade_name = update.message.text

        # ← ДОБАВЛЕНО: проверка на отмену
        if selected_brigade_name == "❌ Отмена":
            return await cancel(update, context)

        available_brigades = context.user_data.get('available_brigades', [])
        selected_brigade = next((b for b in available_brigades if b["name"] == selected_brigade_name), None)

        if not selected_brigade:
            await update.message.reply_text("❌ Бригада не найдена. Начните заново с /start")
            return ConversationHandler.END

        context.user_data['brigade'] = selected_brigade["name"]
        context.user_data['brigade_id'] = selected_brigade["id"]

        objects = amocrm.get_active_objects()

        # ← ИЗМЕНЕНО: добавляем кнопку отмены
        keyboard = [[obj["name"]] for obj in objects]
        keyboard.append(["❌ Отмена"])  # ← ДОБАВЛЕНО
        reply_markup = ReplyKeyboardMarkup(keyboard, one_time_keyboard=True, resize_keyboard=True)

        await update.message.reply_text("🏗 Выберите объект для отчета:", reply_markup=reply_markup)

        context.user_data['available_objects'] = objects
        return OBJECT
    except Exception as e:
        logger.error(f"Ошибка в brigade_chosen: {e}")
        await update.message.reply_text("❌ Ошибка выбора бригады. Начните заново с /start")
        return ConversationHandler.END


async def object_chosen(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обработка выбора объекта"""
    try:
        selected_object_name = update.message.text

        # ← ДОБАВЛЕНО: проверка на отмену
        if selected_object_name == "❌ Отмена":
            return await cancel(update, context)

        available_objects = context.user_data.get('available_objects', [])
        selected_object = next((obj for obj in available_objects if obj["name"] == selected_object_name), None)

        if not selected_object:
            await update.message.reply_text("❌ Объект не найден. Начните заново с /start")
            return ConversationHandler.END

        context.user_data['object'] = selected_object["name"]
        context.user_data['amocrm_lead_id'] = selected_object["id"]

        # ← ИЗМЕНЕНО: добавляем кнопку отмены в текстовом режиме
        await update.message.reply_text(
            "📊 Укажите объем выполненных работ (пример):\n"
            "Надземные газопроводы: 0 км\nПодземные газопроводы: 4.2 км\n"
            "ПРГ: 2 шт\nРЭС: 1 шт\n\n💡 Пустые поля приравниваются к нулю.\n\n"
            "❌ Для отмены отправьте /cancel",
            reply_markup=ReplyKeyboardRemove()
        )
        return WORK_REPORT
    except Exception as e:
        logger.error(f"Ошибка в object_chosen: {e}")
        await update.message.reply_text("❌ Ошибка выбора объекта. Начните заново с /start")
        return ConversationHandler.END


async def work_report_received(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обработка отчета о выполненной работе"""
    try:
        work_text = update.message.text

        # Проверка на отмену
        if work_text == "/cancel":
            return await cancel(update, context)

        if not validate_work_report(work_text):
            from utils import get_work_report_example  # ← ИМПОРТИРУЕМ НОВУЮ ФУНКЦИЮ

            await update.message.reply_text(
                "❌ *Неверный формат данных*\n\n"
                f"{get_work_report_example()}\n\n"
                "🔄 *Попробуйте еще раз:*",
                parse_mode='Markdown'
            )
            return WORK_REPORT

        context.user_data['work_done'] = parse_work_report(work_text)

        keyboard = [
            [InlineKeyboardButton("✅ Нет проблем", callback_data="no_problems")],
            [InlineKeyboardButton("⚠️ Есть проблемы", callback_data="has_problems")],
            [InlineKeyboardButton("❌ Отмена", callback_data="cancel")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await update.message.reply_text(
            "❓ *Есть ли проблемы на объекте?*",
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )
        return PROBLEMS
    except Exception as e:
        logger.error(f"Ошибка в work_report_received: {e}")
        await update.message.reply_text("❌ Ошибка обработки отчета. Начните заново с /start")
        return ConversationHandler.END


async def problems_choice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обработка выбора о наличии проблем"""
    try:
        query = update.callback_query
        await query.answer()

        # ← ДОБАВЛЕНО: обработка отмены из инлайн-кнопки
        if query.data == "cancel":
            return await cancel_callback(query, context)

        if query.data == "no_problems":
            context.user_data['has_problems'] = False
            context.user_data['problem_text'] = ""
            return await final_confirmation(query, context)
        else:
            context.user_data['has_problems'] = True
            await query.edit_message_text("📝 Опишите проблему:\n\n❌ Для отмены отправьте /cancel")
            return PROBLEM_DESCRIPTION
    except Exception as e:
        logger.error(f"Ошибка в problems_choice: {e}")
        await context.bot.send_message(chat_id=query.message.chat_id, text="❌ Ошибка. Начните заново с /start")
        return ConversationHandler.END


async def problem_description_received(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обработка описания проблемы"""
    try:
        problem_text = update.message.text

        # ← ДОБАВЛЕНО: проверка на отмену
        if problem_text == "/cancel":
            return await cancel(update, context)

        context.user_data['problem_text'] = problem_text
        await update.message.reply_text(
            "📷 Прикрепите фото проблем (до 3 шт).\n"
            "💡 Если фото не нужно, отправьте любой текст для продолжения.\n\n"
            "❌ Для отмены отправьте /cancel"
        )
        return PHOTOS
    except Exception as e:
        logger.error(f"Ошибка в problem_description_received: {e}")
        await update.message.reply_text("❌ Ошибка. Начните заново с /start")
        return ConversationHandler.END


async def photos_received(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обработка загруженных фото"""
    try:
        user_input = update.message.text

        # ← ДОБАВЛЕНО: проверка на отмену
        if user_input == "/cancel":
            return await cancel(update, context)

        if 'photos' not in context.user_data:
            context.user_data['photos'] = []

        if update.message.photo:
            photo = update.message.photo[-1]
            context.user_data['photos'].append(photo.file_id)

            count = len(context.user_data['photos'])
            if count >= 3:
                await update.message.reply_text("✅ Максимальное количество фото достигнуто (3 шт.).")
                return await final_confirmation(update, context)
            else:
                remaining = 3 - count
                await update.message.reply_text(
                    f"✅ Фото сохранено. Можно загрузить еще {remaining} фото.\n\n❌ Для отмены отправьте /cancel")
                return PHOTOS
        else:
            return await final_confirmation(update, context)
    except Exception as e:
        logger.error(f"Ошибка в photos_received: {e}")
        await update.message.reply_text("❌ Ошибка. Начните заново с /start")
        return ConversationHandler.END

async def cancel_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Отмена диалога из callback"""
    query = update.callback_query
    await query.answer()
    await query.edit_message_text('❌ Диалог отменен. Для начала нового отчета отправьте /start')
    context.user_data.clear()
    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Отмена диалога"""
    await update.message.reply_text('❌ Диалог отменен. Для начала нового отчета отправьте /start',
                                    reply_markup=ReplyKeyboardRemove())
    context.user_data.clear()
    return ConversationHandler.END


async def final_confirmation(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Формирование и отправка финального отчета"""
    try:
        report_text = format_final_report(context)

        report_data = {
            'date': get_current_date(),
            'brigade': context.user_data.get('brigade', ''),
            'object': context.user_data.get('object', ''),
            'work_done': context.user_data.get('work_done', {}),
            'has_problems': context.user_data.get('has_problems', False),
            'problem_text': context.user_data.get('problem_text', ''),
            'photos': context.user_data.get('photos', []),
            'amocrm_lead_id': context.user_data.get('amocrm_lead_id')
        }

        success = amocrm.send_report_to_amocrm(report_data)

        # Правильное определение chat_id
        if hasattr(update, 'message') and update.message:
            chat_id = update.message.chat_id
        elif hasattr(update, 'effective_chat'):
            chat_id = update.effective_chat.id
        else:
            # Для callback query
            chat_id = update.message.chat_id if hasattr(update, 'message') else None

        if not chat_id:
            logger.error("Не удалось определить chat_id")
            return ConversationHandler.END

        if success:
            await context.bot.send_message(chat_id=chat_id, text=report_text)
        else:
            error_text = "❌ Произошла ошибка при отправке отчета."
            await context.bot.send_message(chat_id=chat_id, text=error_text)

        context.user_data.clear()
        return ConversationHandler.END
    except Exception as e:
        logger.error(f"Ошибка в final_confirmation: {e}")

        # Определяем chat_id для сообщения об ошибке
        if hasattr(update, 'message') and update.message:
            chat_id = update.message.chat_id
        elif hasattr(update, 'effective_chat'):
            chat_id = update.effective_chat.id
        else:
            return ConversationHandler.END

        await context.bot.send_message(chat_id=chat_id, text="❌ Ошибка отправки отчета.")
        return ConversationHandler.END

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработчик ошибок"""
    logger.error("Exception while handling an update:", exc_info=context.error)
    if update and update.effective_chat:
        try:
            await context.bot.send_message(chat_id=update.effective_chat.id,
                                           text="❌ Произошла ошибка. Попробуйте с /start")
        except Exception as e:
            logger.error(f"Ошибка при отправке сообщения об ошибке: {e}")

def main():
    """Запуск бота"""
    try:
        if not BOT_TOKEN or BOT_TOKEN == "your_telegram_bot_token_here":
            print("❌ ОШИБКА: Токен бота не установлен!")
            return

        print("🤖 Инициализация бота...")
        print(f"📍 Токен: {BOT_TOKEN[:10]}...")
        print(f"📍 Демо-режим: {DEMO_MODE}")

        application = Application.builder().token(BOT_TOKEN).build()

        conv_handler = ConversationHandler(
            entry_points=[CommandHandler('start', start)],
            states={
                BRIGADE: [MessageHandler(filters.TEXT & ~filters.COMMAND, brigade_chosen)],
                OBJECT: [MessageHandler(filters.TEXT & ~filters.COMMAND, object_chosen)],
                WORK_REPORT: [MessageHandler(filters.TEXT & ~filters.COMMAND, work_report_received)],
                PROBLEMS: [CallbackQueryHandler(problems_choice)],
                PROBLEM_DESCRIPTION: [MessageHandler(filters.TEXT & ~filters.COMMAND, problem_description_received)],
                PHOTOS: [MessageHandler(filters.TEXT | filters.PHOTO, photos_received)],
            },
            fallbacks=[CommandHandler('cancel', cancel)],
        )

        application.add_handler(conv_handler)
        application.add_error_handler(error_handler)

        print("✅ Бот успешно инициализирован!")
        print("🚀 Запуск polling...")
        print("📍 Для остановки нажмите Ctrl+C")

        application.run_polling(drop_pending_updates=True)

    except Exception as e:
        logger.error(f"Критическая ошибка при запуске бота: {e}")
        print(f"❌ Критическая ошибка: {e}")

if __name__ == '__main__':
    main()