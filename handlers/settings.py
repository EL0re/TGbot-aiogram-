from aiogram import Router, types, F
from aiogram.filters import Command
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove, InlineKeyboardMarkup, InlineKeyboardButton

from database import Database
from weather_api import WeatherAPI
from keyboards import main_keyboard, setup_keyboard

router = Router()
db = Database()
weather = WeatherAPI()

def utc_to_local(utc_time: str, time_offset: int):
    if not utc_time:
        return "Мировое время не настроено."
    hours, minutes = map(int, utc_time.split(':'))
    local_hours = (hours + time_offset // 3600) % 24
    return f"{local_hours:02d}:{minutes:02d}"


def local_to_utc(local_time: str, time_offset: int):
    if not local_time:
        return "Локальное время не настроено."
    hours, minutes = map(int, local_time.split(':'))
    utc_hours = (hours - time_offset // 3600) % 24
    return f"{utc_hours:02d}:{minutes:02d}"


def is_morning_time(time:str):
    hours = int(time.split(':')[0])
    return (hours >= 0) and (hours <= 11)

def is_evening_time(time:str):
    hours = int(time.split(':')[0])
    return (hours >= 12) and (hours <= 23)

def get_location(user):
    priority = user.get('location_priority', 'city')
    if priority == 'coords' and user.get('latitude') is not None:
        return "📍Геопозиция (точный прогноз)"
    elif user.get('city'):
        return f"🏙️Город: {user['city']}"
    else:
        return "❌Не настроено"

async def show_settings(user_id, target_message):

    user = db.get_user(user_id)
    if not user:
        await target_message.answer(
            "Пользователь не найден.",
            reply_markup=main_keyboard
        )
        return

    time_offset = user.get('time_offset', 0)

    if time_offset is None:
        await target_message.answer(
            "⚠️Часовой пояс не настроен!\n\n"
            "Пожалуйста, настройте местоположение:\n"
            "📍/set_location — отправить геопозицию\n"
            "🏙️/set_city Москва — указать город",
            reply_markup=main_keyboard
        )
        return

    if user.get('morning_enabled'):
        morning_local = utc_to_local(user.get('morning_notify_time'), time_offset)
        morning_status = "✅"
    else:
        morning_local = "--:--"
        morning_status = "❌"

    if user.get('evening_enabled'):
        evening_local = utc_to_local(user.get('evening_notify_time'), time_offset)
        evening_status = "✅"
    else:
        evening_local = "--:--"
        evening_status = "❌"

    if user.get('advice_enabled'):
        advice_status = "✅"
    else:
        advice_status = "❌"

    priority = user.get('location_priority', 'city')
    if priority == 'coords':
        priority_text = "Геопозиция"
    else:
        priority_text = "Город"
    location = get_location(user)

    settings_text = (
        f"⚙️ <b>Ваши настройки:</b> \n\n"
        f"📍<b>Местоположение:</b>\n"
        f"   {location}\n\n"
        f"🎯<b>Приоритет:</b> {priority_text}\n\n"
        f"⏰<b>Уведомления погоды:</b>\n"
        f"   🌅Утро (00:00-11:59): {morning_local} {morning_status}\n"
        f"   🌙Вечер (12:00-23:59): {evening_local} {evening_status}\n\n"
        f"🔔<b>Оповещения</b>:\n"
        f"   💡Советы: {advice_status}\n\n"
        f"🌍<b>Часовой пояс:</b> UTC{time_offset//3600:+d}\n\n"
        f"📌Можно изменить:"
    )
    settings_keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="📍Геопозиция", callback_data="settings_location"),
            InlineKeyboardButton(text="🏙️Город", callback_data="settings_city")
        ],
        [
            InlineKeyboardButton(text="🌅Утро", callback_data="settings_morning"),
            InlineKeyboardButton(text="🌙Вечер", callback_data="settings_evening")
        ],
        [
            InlineKeyboardButton(text="💡Советы", callback_data="settings_advice")
        ],
        [
            InlineKeyboardButton(text="🎯Приоритет", callback_data="settings_priority")
        ],
        [
            InlineKeyboardButton(text="🔙Выход", callback_data="settings_back")
        ]
    ])

    await target_message.answer(settings_text, reply_markup=settings_keyboard, parse_mode="HTML")

@router.message(Command("settings"))
async def settings(message):
    await show_settings(message.from_user.id, message)

@router.message(F.text == "⚙️ Настройки")
async def button_settings(message):
    await show_settings(message.from_user.id, message)

@router.message(Command("morning"))
async def morning(message):
    time = message.text.replace('/morning', '', 1).strip()

    if not time:
        await message.answer("🌅Пример: /morning 08:00\nОтключить: /morning_off")
        return

    if ':' not in time:
        await message.answer("❌Используйте формат чч:мм (например, 08:00)")
        return

    hours, minutes = map(int, time.split(':'))

    if hours < 0 or hours > 23 or minutes < 0 or minutes > 59:
        await message.answer("❌Неверное время!")
        return

    if not (0 <= hours <= 11):
        await message.answer(f"❌{time} — это не утро.\nУтро: 00:00 - 11:59\nИспользуйте /evening для вечера")
        return

    user = db.get_user(message.from_user.id)
    if not user or user.get('time_offset') is None:
        await message.answer("❌ Сначала настройте город: /set_city Москва")
        return

    time_offset = user['time_offset']
    utc_hours = (hours - time_offset // 3600) % 24
    utc_time = f"{utc_hours:02d}:{minutes:02d}"

    db.update_notify_time(message.from_user.id, 'morning', utc_time, 1)

    await message.answer(f"✅Утренние уведомления: {time}", reply_markup=main_keyboard)

@router.message(Command("morning_off"))
async def morning_off(message):
    db.update_flag(message.from_user.id, 'morning_enabled', 0)
    await message.answer("🌅Утренние уведомления выключены", reply_markup=main_keyboard)


@router.message(Command("evening"))
async def cmd_evening(message):
    time = message.text.replace('/evening', '', 1).strip()

    if not time:
        await message.answer("🌙Пример: /evening 19:00\nОтключить: /evening_off")
        return

    if ':' not in time:
        await message.answer("❌Используйте формат чч:мм (например, 19:00)")
        return

    hours, minutes = map(int, time.split(':'))

    if hours < 0 or hours > 23 or minutes < 0 or minutes > 59:
        await message.answer("❌Неверное время")
        return

    if not (12 <= hours <= 23):
        await message.answer(f"❌{time} — это не вечер.\nВечер: 12:00 - 23:59\nИспользуйте /morning для утра")
        return

    user = db.get_user(message.from_user.id)
    if not user or user.get('time_offset') is None:
        await message.answer("❌Сначала настройте город: /set_city Москва")
        return

    time_offset = user['time_offset']
    utc_hours = (hours - time_offset // 3600) % 24
    utc_time = f"{utc_hours:02d}:{minutes:02d}"

    db.update_notify_time(message.from_user.id, 'evening', utc_time, 1)

    await message.answer(f"✅Вечерние уведомления: {time}", reply_markup=main_keyboard)

@router.message(Command("evening_off"))
async def cmd_evening_off(message):
    db.update_flag(message.from_user.id, 'evening_enabled', 0)
    await message.answer("🌙Вечерние уведомления выключены", reply_markup=main_keyboard)

@router.message(Command("advice_on"))
async def advice_on(message):
    db.update_flag(message.from_user.id, 'advice_enabled', 1)
    await message.answer("💡Советы включены", reply_markup=main_keyboard)

@router.message(Command("advice_off"))
async def advice_off(message):
    db.update_flag(message.from_user.id, 'advice_enabled', 0)
    await message.answer("💡Советы выключены", reply_markup=main_keyboard)
