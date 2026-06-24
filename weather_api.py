import aiohttp

from config import WEATHER_URL, WEATHER_TOKEN

class WeatherAPI:

    def __init__(self, api_key: str = WEATHER_TOKEN):
        self.api = api_key
        self.base_url = WEATHER_URL

    async def get_weather_by_city(self, city_name: str):
        url = f"{self.base_url}/weather"
        parameters = {
            "q": city_name,
            "appid": self.api,
            "units": "metric",
            "lang": "ru"
        }

        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=parameters) as response:
                if response.status == 200:
                    return await response.json()
                return None

    async def get_weather_by_coords(self, latitude: float, longitude: float):
        url = f"{self.base_url}/weather"
        parameters = {
            "lat": latitude,
            "lon": longitude,
            "appid": self.api,
            "units": "metric",
            "lang": "ru"
        }

        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=parameters) as response:
                if response.status == 200:
                    return await response.json()
                return None

    async def get_cityname_by_coords(self, latitude: float, longitude: float):
        """Название города по координатам из погодного запроса"""
        weather_data = await self.get_weather_by_coords(latitude, longitude)
        if weather_data:
            return {
                "name": weather_data.get("name"),
                "lat": weather_data.get("coord", {}).get("lat"),
                "lon": weather_data.get("coord", {}).get("lon")
            }
        else:
            return None

    async def get_time_offset(self, city_name: str):
        """смещение часового пояса от utc через погодный запрос"""
        weather_data = await self.get_weather_by_city(city_name)
        if weather_data:
            return weather_data.get("timezone", 0)
        else:
            return 0

    async def get_forecast_by_city(self, city_name: str):
        """Прогноз на 5 дней по 3 часа"""
        url = f"{self.base_url}/forecast"
        parameters = {
            "q": city_name,
            "appid": self.api,
            "units": "metric",
            "lang": "ru"
        }

        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=parameters) as response:
                if response.status == 200:
                    return await response.json()
                return None

    async def get_forecast_by_coords(self, latitude: float, longitude: float):
        """Прогноз на 5 дней по 3 часа"""
        url = f"{self.base_url}/forecast"
        parameters = {
            "lat": latitude,
            "lon": longitude,
            "appid": self.api,
            "units": "metric",
            "lang": "ru"
        }

        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=parameters) as response:
                if response.status == 200:
                    return await response.json()
                return None

    def get_weather_advice(self, temp: float, description: str, wind: float):
        if temp < -15:
            return "❄️Очень холодно! Одевайтесь максимально тепло."
        elif temp < 0:
            return "🧥На улице минус. Не забудьте шапку и перчатки."
        elif temp > 30:
            return "🔥Сильная жара! Пейте больше воды, избегайте солнца."
        elif temp > 25:
            return "☀️Сегодня жарко. Не забывайте пить воду."
        elif "дождь" in description.lower():
            return "☂️Не забудьте взять зонт!"
        elif wind > 10:
            return "🍃Сильный ветер. Возьмите ветровку."
        return ""

    #Функции форматирования

    def format_weather(self, weather_data, advice_enabled: bool = True):
        if not weather_data:
            return "Не удалось получить текущий прогноз."

        temp = weather_data["main"]["temp"]
        feels_like = weather_data["main"]["feels_like"]
        humidity = weather_data["main"]["humidity"]
        wind = weather_data["wind"]["speed"]
        description = weather_data["weather"][0]["description"]
        city = weather_data["name"]

        rain_info = ""
        if "rain" in weather_data and "1h" in weather_data["rain"]:
            rain_mm = weather_data["rain"]["1h"]
            rain_info = f"🌧 Осадки: {rain_mm} мм за час\n"
        elif "snow" in weather_data and "1h" in weather_data["snow"]:
            snow_mm = weather_data["snow"]["1h"]
            rain_info = f"❄️ Снег: {snow_mm} мм за час\n"

        icon = '☁️'
        if description == "ясно":
            icon = '☀️'

        message = (
            f"Погода на текущий момент\n\n"
            f"🌍 Город: {city}\n"
            f"🌡️ Температура: {temp:.0f}℃ (ощущается как {feels_like:.0f}℃)\n"
            f"💧 Влажность: {humidity}%\n"
            f"🍃 Ветер: {wind} м/с\n"
            f"{icon} {description}\n"
            f"{rain_info}"
        )

        if advice_enabled:
            advice = self.get_weather_advice(temp, description, wind)
            if advice:
                message += f"\n\n💡 {advice}"

        return message

    def format_forecast(self, forecast_data, city_name: str, days: int = 5, advice_enabled: bool = True):

        if not forecast_data:
            return "Не удалось получить прогноз на 5 дней."

        days_data = {}
        days_order = []

        for i in forecast_data["list"]:
            date = i["dt_txt"].split()[0]

            if date not in days_data:
                days_data[date] = {
                    'temps': [],
                    'feels_like': [],
                    'descs': [],
                    'winds': [],
                    'humidities': [],
                    'pops': [],
                    'rains': []
                }
                days_order.append(date)

            days_data[date]['temps'].append(i['main']['temp'])
            days_data[date]['feels_like'].append(i['main']['feels_like'])
            days_data[date]['descs'].append(i['weather'][0]['description'])
            days_data[date]['winds'].append(i['wind']['speed'])
            days_data[date]['humidities'].append(i['main']['humidity'])
            days_data[date]['pops'].append(i.get('pop', 0))

            rain = 0
            if "rain" in i and "3h" in i["rain"]:
                rain = i["rain"]["3h"]
            days_data[date]['rains'].append(rain)

        result = [f"📅Прогноз на {days} дней\n📍 {city_name}\n"]

        for i in range(min(days, len(days_order))):
            date = days_order[i]
            data = days_data[date]

            temp_avg = sum(data['temps']) / len(data['temps'])
            feels_like_avg = sum(data['feels_like']) / len(data['feels_like'])
            temp_min = min(data['temps'])
            temp_max = max(data['temps'])
            desc = max(set(data['descs']), key=data['descs'].count)
            wind_avg = sum(data['winds']) / len(data['winds'])
            humidity_avg = sum(data['humidities']) / len(data['humidities'])
            pop_max = max(data['pops']) * 100
            rain_total = sum(data['rains'])

            icon = '☁️'
            desc_lower = desc.lower()
            if "ясно" in desc_lower:
                icon = '☀️'
            elif "дождь" in desc_lower:
                icon = '🌧️'
            elif "снег" in desc_lower:
                icon = '❄️'
            elif "облачно" in desc_lower:
                icon = '☁️'

            date_form = f"{date[5:]}"

            from datetime import datetime
            weekdays = ['ПН', 'ВТ', 'СР', 'ЧТ', 'ПТ', 'СБ', 'ВС']
            dt = datetime.strptime(date, '%Y-%m-%d')
            day_name = weekdays[dt.weekday()]

            result.append(f"\n📆 {day_name} {date_form}\n\n")
            result.append(f"🌡️{temp_min:.0f}°C … {temp_max:.0f}°C (в среднем {temp_avg:.0f}°C)")
            result.append(f"Ощущается как: {feels_like_avg:.0f}°C")
            result.append(f"💧Влажность: {humidity_avg:.0f}%")
            result.append(f"🍃Ветер: {wind_avg:.1f} м/с")
            result.append(f"{icon} {desc.capitalize()}")

            if rain_total > 0:
                result.append(f"🌧Осадки: {rain_total:.1f} мм")
            elif pop_max >= 70:
                result.append(f"🌧Вероятность дождя: {pop_max:.0f}%")
            elif pop_max >= 40:
                result.append(f"☔Вероятность дождя: {pop_max:.0f}%")

        if advice_enabled:
            all_temps = []
            for day in days_data.values():
                all_temps.extend(day['temps'])
            avg_temp = sum(all_temps) / len(all_temps) if all_temps else 0

            advice = self.get_weather_advice(avg_temp, "", 0)
            if advice:
                result.append(f"\n\n💡 {advice}")

        return "\n".join(result)

    async def get_tomorrow_weather(self, forecast_data, city_name: str, advice_enabled: bool = True):
        """Температура на завтра через запрос на 5 дней"""
        if not forecast_data:
            return None

        temps = []
        descs = []
        winds = []
        rains = []

        for i in forecast_data['list'][:8]:
            temps.append(i['main']['temp'])
            descs.append(i['weather'][0]['description'])
            winds.append(i['wind']['speed'])
            rains.append(i.get('pop', 0))

        if not temps:
            return None

        temp_min = min(temps)
        temp_max = max(temps)
        wind_avg = sum(winds) / len(winds)
        rain_prob = max(rains) * 100
        desc = max(set(descs), key=descs.count)

        message = (
            f"Прогноз погоды на завтра\n\n"
            f"🌍 Город: {city_name}\n"
            f"🌡️ Температура: {temp_min:.0f}℃ - {temp_max:.0f}℃\n"
            f"☁️ {desc}\n"
            f"🍃 Ветер: {wind_avg:.1f} м/с\n"
            f"🌧️ Дождь: {rain_prob:.0f}%"
        )

        if advice_enabled:
            advice = ""
            if rain_prob >= 70:
                advice = "\n\n🌧️ На завтра лучше ничего не планировать - будет дождь."
            elif rain_prob >= 40:
                advice = "\n\n☔ Завтра лучше взять с собой зонт."
            elif temp_min < 0:
                advice = "\n\n❄️ Завтра будет холодно, не забудьте одеться потеплее!"
            elif temp_max > 30:
                advice = "\n\n☀️ Завтра будет жарко! Пейте больше воды."

            if advice:
                message += advice

        return message