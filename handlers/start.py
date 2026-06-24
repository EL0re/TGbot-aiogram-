from aiogram import Router, types, F
from aiogram.filters import Command
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove, InlineKeyboardMarkup, InlineKeyboardButton

from database import Database
from weather_api import WeatherAPI
from keyboards import main_keyboard, setup_keyboard
router = Router()
db = Database()
weather = WeatherAPI()


greeted_users = set()

async def process_city(message: types.Message, city_name: str):
    """проверка города через апи"""
    await message.answer(f"🔍Проверяем город '{city_name}'...")
    print(f"process_city вызван для города '{city_name}' (user_id={message.from_user.id})")
    weather_data = await weather.get_weather_by_city(city_name)


    if not weather_data:
        await message.answer(
            f"❌Город '{city_name}' не найден.\n\n"
            f"Проверьте название или попробуйте снова.\n"
            f"Примеры: Москва, London, Санкт-Петербург"
        )
        return

    official_city = weather_data.get('name', city_name)
    time_offset = weather_data.get('timezone', 0)

    db.update_city_manual(message.from_user.id, official_city, time_offset)
    db.set_location_priority(message.from_user.id, 'city')

    user = db.get_user(message.from_user.id)
    advice_enabled = user.get('advice_enabled', 1) if user else 1

    await message.answer(
        f"✅Город '{official_city}' сохранён!\n\n"
        f"{weather.format_weather(weather_data, advice_enabled)}",
        reply_markup=main_keyboard
    )

@router.message(Command("start"))
async def start(message: types.Message):

    db.save_user(message.from_user.id, message.from_user.username)

    user = db.get_user(message.from_user.id)

    if user and (user.get('latitude') is not None or user.get('city')):
        welcome_text = (
            f"👋 С возвращением, {message.from_user.first_name}!\n\n"
            f"📍 Ваше местоположение: {user.get('city', 'не указано')}\n\n"
            f"Для взаимодействия используйте кнопки ниже.\n"
            f"Для получения полного списка команд используйте /help или кнопку ниже."
        )
        await message.answer(welcome_text, reply_markup=main_keyboard)
        return

    else:
        welcome_text = (
            f"Добро пожаловать, {message.from_user.first_name}!\n\n"
            f"Я - бот для мониторинга погоды. Вот, что я могу:\n"
            f"⛅ Текущая погода в вашем районе\n"
            f"📅 Прогноз на 5 дней: /forecast\n"
            f"🏙️ Прогноз в любом городе: /forecast Лондон\n"
            f"⚙️ Настройка уведомлений\n"
            f"📝 Напоминания о важных делах\n\n"
            f"❓ Помощь: /help или кнопка ниже"
        )
        await message.answer(welcome_text)

        setup_text = (
            f"📍 Для точной работы бота нужно настроить ваше местоположение.\n\n"
            f"Выберите удобный вам способ(советуем 'по геопозиции', для более точных прогнозов):"
        )
        await message.answer(setup_text, reply_markup=setup_keyboard)

@router.message(Command("help"))
async def help(message: types.Message):
    help_text = (
        f"📌<b>Доступные команды:</b>\n\n"
        "⛅ <b>/weather — ваша погода</b>\n"
        "📅 <b>/forecast — прогноз на 5 дней</b>\n"
        "🕰️ <b>/today — почасовой прогноз на сегодня</b>\n"
        "   /weather Москва — погода в другом городе\n"
        "   /forecast_city Москва — прогноз на 5 дней в другом городе\n"
        "⚙️ <b>/settings — настройки</b>\n"
        "   /set_city Москва — смена города\n"
        "   /set_location — смена геопозиции\n"
        "   /morning 8:00 — установить утреннее напоминание погоды\n"
        "   /morning_off — выключить утреннее напоминание погоды\n"
        "   /evening 18:00 — установить вечернее напоминание погоды\n"
        "   /evening_off — выключить вечернее напоминание\n"
        "   /advice_on — включить советы\n"
        "   /advice_off — выключить советы\n"
        "⏰ <b>/reminders — список напоминаний</b>\n"
    )
    await message.answer(help_text, parse_mode="HTML")

@router.message(F.text == "❓ Помощь")
async def button_help_pressed(message: types.Message):
    await help(message)

@router.message(Command("set_city"))
async def set_city_command(message: types.Message):
    city = message.text.replace('/set_city', '', 1).strip()

    if not city:
        await message.answer(
            "🏙️ Введите название города командой.\n\n"
            "Примеры: /set_city Москва\n\n"
        )
        return

    await process_city(message, city)

@router.message(F.location)
async def handle_location(message: types.Message):
    lat = message.location.latitude
    lon = message.location.longitude

    await message.answer("🔍Определяем город...", reply_markup=ReplyKeyboardRemove())

    city_data = await weather.get_cityname_by_coords(lat, lon)
    if not city_data:
        await message.answer(
            "❌Не удалось определить город по координатам.\n\n"
            "Попробуйте указать город вручную: /set_city Москва",
            reply_markup=main_keyboard
        )
        return

    city_name = city_data.get('name')
    full_city = city_name
    time_offset = await weather.get_time_offset(city_name)

    db.update_location(message.from_user.id, lat, lon, full_city, time_offset)
    db.set_location_priority(message.from_user.id, 'coords')

    user = db.get_user(message.from_user.id)
    advice_enabled = user.get('advice_enabled', 1) if user else 1

    weather_data = await weather.get_weather_by_coords(lat, lon)

    if weather_data:
        await message.answer(
            f"✅Местоположение сохранено: {full_city}\n\n"
            f"{weather.format_weather(weather_data, advice_enabled)}",
            reply_markup=main_keyboard
        )
    else:
        await message.answer(
            f"✅Местоположение сохранено: {full_city}",
            reply_markup=main_keyboard
        )

