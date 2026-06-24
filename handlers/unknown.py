from aiogram import Router, types, F
from aiogram.types import ReplyKeyboardRemove

from database import Database
from keyboards import main_keyboard
router = Router()
db = Database()



@router.message()
async def handle_unknown_message(message: types.Message):
    user_id = message.from_user.id

    user = db.get_user(user_id)

    if user and (user.get('latitude') is not None or user.get('city')):
        await message.answer(
            "❓ Простите, я не понимаю эту команду.\n\n"
            "Пожалуйста, используйте кнопки меню или команды:\n"
            "⛅ /weather — погода\n"
            "⚙️ /settings — настройки\n"
            "📝 /remind — напоминания\n"
            "❓ /help — список команд",
            reply_markup=main_keyboard
        )
    else:
        await message.answer(
            "❓Простите, я не понимаю эту команду.\n\n"
            "Для начала работы отправьте /start",
            reply_markup=main_keyboard
        )