from aiogram import Router, types, F
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove, InlineKeyboardMarkup, InlineKeyboardButton

from database import Database
from keyboards import main_keyboard
from handlers.settings import show_settings
from handlers.reminders import user_states, cancel_keyboard, show_reminders, format_reminders
router = Router()
db = Database()


@router.callback_query()
async def handle_all_callbacks(callback: types.CallbackQuery):
    """все колбэки"""
    user_id = callback.from_user.id

    if callback.data == "setup_location":
        await callback.message.delete()
        location_keyboard = ReplyKeyboardMarkup(
            keyboard=[[KeyboardButton(text="📍Отправить геопозицию", request_location=True)]],
            resize_keyboard=True,
            one_time_keyboard=True
        )
        await callback.message.answer(
            "📍Нажмите на кнопку ниже и отправьте геопозицию:",
            reply_markup=location_keyboard
        )
        await callback.answer()
        return

    elif callback.data == "setup_city":
        await callback.message.delete()
        await callback.message.answer(
            "🏙️Введите город командой:\n\n"
            "`/set_city Москва`\n\n"
            "Примеры: Москва, London, Санкт-Петербург",
            reply_markup=ReplyKeyboardRemove()
        )
        await callback.answer()
        return

#settings
    elif callback.data == "settings_location":
        await callback.answer()
        location_keyboard = ReplyKeyboardMarkup(
            keyboard=[[KeyboardButton(text="📍Отправить геопозицию", request_location=True)]],
            resize_keyboard=True,
            one_time_keyboard=True
        )
        await callback.message.answer(
            "📍Отправьте вашу геопозицию, нажав на кнопку ниже.",
            reply_markup=location_keyboard
        )
        await callback.message.delete()
        return

    elif callback.data == "settings_city":
        await callback.answer()
        await callback.message.answer(
            "🏙️Введите город: /set_city Москва\n\n"
            "Примеры: Москва, London, Санкт-Петербург"
        )
        await callback.message.delete()
        return

    elif callback.data == "settings_morning":
        await callback.answer()
        await callback.message.answer(
            "🌅<b>Утреннее уведомление</b>\n\n"
            "Утро — время с 00:00 до 11:59\n\n"
            "/morning 08:00 — включить\n"
            "/morning_off — выключить",
            parse_mode="HTML"
        )
        return

    elif callback.data == "settings_evening":
        await callback.answer()
        await callback.message.answer(
            "🌙<b>Вечернее уведомление</b>\n\n"
            "Вечер — время с 12:00 до 23:59\n\n"
            "/evening 18:00 — включить\n"
            "/evening_off — выключить",
            parse_mode="HTML"
        )
        return

    elif callback.data == "settings_advice":
        user = db.get_user(user_id)
        if user:
            current = user.get('advice_enabled', 1)
            new_value = 0 if current else 1
            db.update_flag(user_id, 'advice_enabled', new_value)
            await callback.answer(f"💡Советы {'включены' if new_value else 'выключены'}")
            await callback.message.delete()
            await show_settings(user_id, callback.message)
        else:
            await callback.answer("❌Ошибка")
        return

    elif callback.data == "settings_priority":
        await callback.answer()
        user = db.get_user(user_id)
        buttons = []
        if user and user.get('latitude') is not None:
            buttons.append([InlineKeyboardButton(text="📍Геопозиция", callback_data="priority_coords")])
        if user and user.get('city') is not None:
            buttons.append([InlineKeyboardButton(text="🏙️Город", callback_data="priority_city")])
        if not buttons:
            await callback.message.answer("❌Сначала настройте местоположение")
            return
        priority_keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
        await callback.message.answer(
            "🎯<b>Выбор приоритета</b>\n\n"
            "Что использовать для получения погоды?",
            reply_markup=priority_keyboard,
            parse_mode="HTML"
        )
        return

    elif callback.data == "settings_back":
        await callback.answer()
        await callback.message.delete()
        await callback.message.answer("🔙Выход из настроек", reply_markup=main_keyboard)
        return

    elif callback.data == "priority_coords":
        db.set_location_priority(user_id, 'coords')
        await callback.answer("✅ Приоритет: геопозиция")
        await callback.message.delete()
        await show_settings(user_id, callback.message)
        return

    elif callback.data == "priority_city":
        db.set_location_priority(user_id, 'city')
        await callback.answer("✅ Приоритет: город")
        await callback.message.delete()
        await show_settings(user_id, callback.message)
        return

#Напоминания

    elif callback.data == "reminder_add":
        user = db.get_user(user_id)
        if not user or user.get('time_offset') is None:
            await callback.answer(
                "⚠️Для создания напоминаний нужен часовой пояс.\n"
                "Настройте местоположение: /set_location или /set_city", show_alert=True)
            return

        user_states.pop(user_id, None)
        user_states[user_id] = {'action': 'add', 'step': 'date', 'data': {}}

        await callback.message.answer(
            "📅<b>Добавление напоминания</b>\n\n"
            "Введите дату в формате <b>ДД.ММ.ГГГГ</b>\n"
            "Пример: 15.06.2026\n\n"
            "Для отмены нажмите кнопку '⛔Отмена'",
            reply_markup=cancel_keyboard,
            parse_mode="HTML"
        )
        await callback.answer()
        return

    elif callback.data == "reminder_delete":
        reminders = db.get_user_reminders(user_id)
        if not reminders:
            await callback.answer("❌У вас нет активных напоминаний для удаления", show_alert=True)
            return

        user_states.pop(user_id, None)
        user_states[user_id] = {'action': 'delete', 'step': 'date', 'data': {}}

        await callback.message.answer(
            "🗑️<b>Удаление напоминания</b>\n\n"
            "Введите дату напоминания в формате <b>ДД.ММ.ГГГГ</b>\n"
            "Пример: 15.06.2026\n\n"
            "Для отмены нажмите кнопку '⛔Отмена'",
            reply_markup=cancel_keyboard,
            parse_mode="HTML"
        )
        await callback.answer()
        return

    elif callback.data == "reminder_back":
        user_states.pop(user_id, None)
        await callback.message.delete()
        await callback.message.answer("🔙Возврат в меню", reply_markup=main_keyboard)
        await callback.answer()
        return

