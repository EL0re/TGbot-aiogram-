from aiogram import Router, types, F
from aiogram.filters import Command

from database import Database
from weather_api import WeatherAPI
from keyboards import main_keyboard

from datetime import datetime

router = Router()
db = Database()
weather = WeatherAPI()


@router.message(Command("weather"))
async def weather_command(message: types.Message):
    """погода с возм.дописать другой город"""
    text = message.text.strip()

    if text.startswith('/weather'):
        city = text.replace('/weather', '', 1).strip()
    else:
        city = None

    user = db.get_user(message.from_user.id)
    advice_enabled = user.get('advice_enabled', 1) if user else 1

    if city:
        weather_data = await weather.get_weather_by_city(city)
        if not weather_data:
            await message.answer(f"❌ Город '{city}' не найден.", reply_markup=main_keyboard)
            return
        await message.answer(weather.format_weather(weather_data, advice_enabled), reply_markup=main_keyboard)
        return

    if not user:
        await message.answer(
            "Пользователь не найден.",
            reply_markup=main_keyboard
        )
        return

    if user.get('latitude') is not None and user.get('location_priority') == 'coords':
        weather_data = await weather.get_weather_by_coords(user['latitude'], user['longitude'])
        if weather_data:
            await message.answer(weather.format_weather(weather_data, advice_enabled), reply_markup=main_keyboard)
            return

    if user.get('city'):
        weather_data = await weather.get_weather_by_city(user['city'])
        if weather_data:
            await message.answer(weather.format_weather(weather_data, advice_enabled), reply_markup=main_keyboard)
            return

    await message.answer(
        "📍 Настройте местоположение:\n"
        "/set_location — отправить геопозицию\n"
        "/set_city Москва — указать город",
        reply_markup=main_keyboard
    )


@router.message(F.text == "⛅ Текущая погода")
async def button_weather(message: types.Message):
    await weather_command(message)


@router.message(Command("forecast"))
async def forecast(message: types.Message):
    """прогноз на 5 дней в нашем городе"""
    user = db.get_user(message.from_user.id)
    advice_enabled = user.get('advice_enabled', 1) if user else 1

    if not user:
        await message.answer(
            "Пользователь не найден.",
            reply_markup=main_keyboard
        )
        return

    if user.get('latitude') is not None and user.get('location_priority') == 'coords':
        forecast_data = await weather.get_forecast_by_coords(user['latitude'], user['longitude'])
        if forecast_data:
            await message.answer(
                weather.format_forecast(forecast_data, user['city'], days=5, advice_enabled=advice_enabled),
                reply_markup=main_keyboard
            )
            return

    if user.get('city'):
        forecast_data = await weather.get_forecast_by_city(user['city'])
        if forecast_data:
            await message.answer(
                weather.format_forecast(forecast_data, user['city'], days=5, advice_enabled=advice_enabled),
                reply_markup=main_keyboard
            )
            return

    await message.answer(
        "📍Настройте местоположение:\n"
        "/set_location — отправить геопозицию\n"
        "/set_city Москва — указать город",
        reply_markup=main_keyboard
    )


@router.message(F.text == "📅 Прогноз на 5 дней")
async def button_forecast(message: types.Message):
    await forecast(message)


@router.message(Command("forecast_city"))
async def forecast_city(message: types.Message):
    city_name = message.text.replace('/forecast_city', '', 1).strip()
    if not city_name:
        await message.answer(
            "🏙️Укажите город.\n"
            "Пример: /forecast_city Лондон",
            reply_markup=main_keyboard
        )
        return

    user = db.get_user(message.from_user.id)
    advice_enabled = user.get('advice_enabled', 1) if user else 1

    forecast_data = await weather.get_forecast_by_city(city_name)
    if forecast_data:
        await message.answer(
            weather.format_forecast(forecast_data, city_name, 5, advice_enabled),
            reply_markup=main_keyboard
        )
    else:
        await message.answer(f"❌Город '{city_name}' не найден.", reply_markup=main_keyboard)


@router.message(Command("today"))
async def today(message: types.Message):
    user = db.get_user(message.from_user.id)
    advice_enabled = user.get('advice_enabled', 1) if user else 1

    if not user:
        await message.answer(
            "❌Пользователь не найден.",
            reply_markup=main_keyboard
        )
        return

    if user.get('latitude') is not None and user.get('location_priority') == 'coords':
        forecast_data = await weather.get_forecast_by_coords(user['latitude'], user['longitude'])
        city_name = user.get('city')
    elif user.get('city'):
        forecast_data = await weather.get_forecast_by_city(user['city'])
        city_name = user['city']
    else:
        await message.answer(
            "📍 Настройте местоположение:\n"
            "/set_location — отправить геопозицию\n"
            "/set_city Москва — указать город",
            reply_markup=main_keyboard
        )
        return

    if not forecast_data:
        await message.answer(f"❌Не удалось получить прогноз для города {city_name}.", reply_markup=main_keyboard)
        return

    text = await format_hourly_forecast(forecast_data, city_name, advice_enabled)
    await message.answer(text, reply_markup=main_keyboard)


@router.message(F.text == "🕐 Почасовая погода")
async def button_today(message: types.Message):
    await today(message)


async def format_hourly_forecast(forecast_data, city_name: str, advice_enabled: bool = True):
    result = [f"📅Почасовой прогноз на сегодня\n🌍Город: {city_name}\n\n"]

    today = datetime.now().strftime('%Y-%m-%d')

    hourly_data = []
    for i in forecast_data['list']:
        dt_str = i['dt_txt']
        if dt_str.startswith(today):
            time_str = dt_str.split()[1][:5]
            temp = i['main']['temp']
            feels_like = i['main']['feels_like']
            description = i['weather'][0]['description']
            wind = i['wind']['speed']
            humidity = i['main']['humidity']
            pop = i.get('pop', 0) * 100

            hourly_data.append({
                'time': time_str,
                'temp': temp,
                'feels_like': feels_like,
                'description': description,
                'wind': wind,
                'humidity': humidity,
                'pop': pop
            })

    if not hourly_data:
        return "❌Не удалось получить данные на сегодняшний день."

    for data in hourly_data:
        icon = "☁️"
        desc = data['description'].lower()
        if "дождь" in desc:
            icon = "🌧️"
        elif "облачно" in desc:
            icon = "☁️"
        elif "ясно" in desc:
            icon = "☀️"
        elif "снег" in desc:
            icon = "❄️"

        rain_icon = ""
        if data['pop'] >= 70:
            rain_icon = " 🌧"
        elif data['pop'] >= 40:
            rain_icon = " ☔"

        result.append(
            f"{data['time']}  {icon} {data['temp']:.0f}°C "
            f"(ощущается {data['feels_like']:.0f}°C)  "
            f"{data['description']}{rain_icon}"
        )

    if advice_enabled:
        temps = [d['temp'] for d in hourly_data]
        min_temp = min(temps)
        max_temp = max(temps)
        max_pop = max([d['pop'] for d in hourly_data])

        advice = ""
        if max_pop >= 70:
            advice = "🌧️Сегодня будет дождь. Возьмите зонт!"
        elif max_pop >= 40:
            advice = "☔Возможен дождь. Лучше взять зонт."
        elif min_temp < -20:
            advice = "❄️Сегодня очень холодно! Одевайтесь потеплее."
        elif min_temp < 0:
            advice = "🧥Сегодня холодно. Не забудьте шапку и перчатки."
        elif max_temp > 25:
            advice = "☀️Сегодня жарко! Не забывайте пить воду."

        if advice:
            result.append(f"\n💡 {advice}")

    return "\n".join(result)