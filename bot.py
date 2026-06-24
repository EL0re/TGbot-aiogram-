from aiogram import Bot, Dispatcher
import asyncio

from handlers import start, reminders, settings, weather, callbacks, unknown
from config import TG_TOKEN
from database import Database
from notifier import Notifier

bot = Bot(token=TG_TOKEN)
dp = Dispatcher()

dp.include_router(start.router)
dp.include_router(settings.router)
dp.include_router(weather.router)
dp.include_router(reminders.router)
dp.include_router(callbacks.router)
dp.include_router(unknown.router)
db = Database()

async def main():
    notifier = Notifier(bot)
    asyncio.create_task(notifier.start())
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())