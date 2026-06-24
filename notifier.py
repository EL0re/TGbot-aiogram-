import asyncio
from datetime import datetime
import pytz

from database import Database
from weather_api import WeatherAPI

class Notifier:

    def __init__(self, bot):

        self.bot = bot
        self.db = Database()
        self.weather = WeatherAPI()
        self.is_running = True

        self.last_check = datetime.now()

    async def start(self):
        print("Планировщик запущен")

        while self.is_running:
            try:
                utc = datetime.now(pytz.UTC)
                current_time = utc.strftime('%H:%M')

                await self.check_morning(current_time)
                await self.check_evening(current_time)
                await self.check_reminders()

                await self.clean_overdue_reminders()

            except Exception as e:
                print(f"Ошибка: {e}")

            await asyncio.sleep(15)

        print("Планировщик остановлен")

    def stop(self):
        self.is_running = False

    async def check_morning(self, current_time: str):
        users = self.db.get_users_to_notify(current_time, 'morning')
        tasks = []
        for user in users:
            task = asyncio.create_task(self.send_morning_notification(user))
            tasks.append(task)
        if tasks:
            await asyncio.gather(*tasks)

    async def check_evening(self, current_time: str):
        users = self.db.get_users_to_notify(current_time, 'evening')
        tasks = []
        for user in users:
            task = asyncio.create_task(self.send_evening_notification(user))
            tasks.append(task)
        if tasks:
            await asyncio.gather(*tasks)

    async def send_morning_notification(self, user):
        try:
            user_id = user['user_id']
            user_data = self.db.get_user(user_id)
            if not user_data:
                return

            advice_enabled = user_data.get('advice_enabled', 1)

            if user_data.get('latitude') is not None and user_data.get('location_priority') == 'coords':
                weather_data = await self.weather.get_weather_by_coords(
                    user_data['latitude'],
                    user_data['longitude']
                )
            else:
                weather_data = await self.weather.get_weather_by_city(
                    user_data.get('city', 'Москва')
                )

            if weather_data:
                weather_text = self.weather.format_weather(weather_data, advice_enabled)
                message = f"🌅Доброе утро!\n\n{weather_text}"
                await self.bot.send_message(user_id, message)
                self.db.update_morning_sent(user_id)
                print(f"Отправлена утренняя погода пользователю {user_id}")

        except Exception as e:
            print(f"Ошибка отправки утренней погоды {user.get('user_id')}: {e}")

    async def send_evening_notification(self, user):
        try:
            user_id = user['user_id']
            user_data = self.db.get_user(user_id)

            if not user_data:
                return

            advice_enabled = user_data.get('advice_enabled', 1)

            if user_data.get('latitude') is not None and user_data.get('location_priority') == 'coords':
                forecast_data = await self.weather.get_forecast_by_coords(
                    user_data['latitude'],
                    user_data['longitude']
                )
            else:
                forecast_data = await self.weather.get_forecast_by_city(
                    user_data.get('city', 'Москва')
                )

            if forecast_data:
                message = await self.weather.get_tomorrow_weather(
                    forecast_data,
                    user_data['city'],
                    advice_enabled
                )
                if message:
                    await self.bot.send_message(user_id, message)
                    self.db.update_evening_sent(user_id)
                    print(f"Отправлена вечерняя погода пользователю {user_id}")

        except Exception as e:
            print(f"Ошибка отправки вечерней погоды {user.get('user_id')}: {e}")


    async def check_reminders(self):
        utc = datetime.now(pytz.UTC).strftime('%Y-%m-%d %H:%M:%S')
        reminders = self.db.get_overdue_reminders(utc)

        for reminder in reminders:
            await self.send_reminder(reminder)

    async def send_reminder(self, reminder):
        try:
            await self.bot.send_message(
                reminder['user_id'],
                f"📢Напоминание\n\n{reminder['reminder_text']}"
            )
            self.db.delete_reminder(reminder['id'])
            print(f"Отправлено напоминание {reminder['id']}")
        except Exception as e:
            print(f"Ошибка отправки напоминания {reminder['id']}: {e}")


    async def clean_overdue_reminders(self):
        time = (datetime.now() - self.last_check).total_seconds()
        if time < 43200:  #12 часов
            return

        self.last_check = datetime.now()

        utc = datetime.now(pytz.UTC).strftime('%Y-%m-%d %H:%M:%S')
        overdue = self.db.get_overdue_reminders(utc)

        if not overdue:
            return

        for reminder in overdue:
            self.db.delete_reminder(reminder['id'])

        print(f"Удалено {len(overdue)} просроченных напоминаний")