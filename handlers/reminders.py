from aiogram import Router, types, F
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove

from database import Database
from keyboards import main_keyboard

from datetime import datetime, timedelta, timezone

router = Router()
db = Database()

user_states = {}
#{user_id:
#   {'action': 'add'|'delete',
#    'step': 'date'|'time'|'text',
#    'data': {}}
#   }

reminders_keyboard = InlineKeyboardMarkup(inline_keyboard=[
    [
        InlineKeyboardButton(text="➕Добавить", callback_data="reminder_add"),
        InlineKeyboardButton(text="❌Удалить", callback_data="reminder_delete")
    ],
    [
        InlineKeyboardButton(text="🔙На главную", callback_data="reminder_back")
    ]
])

cancel_keyboard = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text="⛔Отмена")]],
    resize_keyboard=True
)


def format_reminders(user_id):
    """перевод времени и форматирование"""
    user = db.get_user(user_id)

    if not user or user.get('time_offset') is None:
        return (
            "⚠️Ваш часовой пояс не настроен! Вы не можете настраивать напоминания.\n"
            "Пожалуйста, настройте местоположение:\n"
            "📍/set_location — отправить геопозицию\n"
            "🏙️/set_city Москва — указать город\n\n"
            "После этого напоминания станут доступны."
        )

    reminders = db.get_user_reminders(user_id)

    if not reminders:
        return "📭У вас нет активных напоминаний."

    time_offset = user.get('time_offset')
    result = ["📋Ваши напоминания:\n"]

    for i in reminders:
        remind_at = datetime.strptime(i['remind_at_utc'], '%Y-%m-%d %H:%M:%S')
        remind_at_local = remind_at + timedelta(seconds=time_offset)
        date = remind_at_local.strftime('%d.%m.%Y в %H:%M')

        result.append(f"🔹{i['reminder_text']}")
        result.append(f"   ⏰{date}")
        result.append("")

    return "\n".join(result)

@router.message(Command("reminders"))
async def reminders(message: types.Message):
    await show_reminders(message)


@router.message(F.text == "⏰ Напоминание")
async def button_reminders(message: types.Message):
    await show_reminders(message)


async def show_reminders(message: types.Message):
    reminders_text = format_reminders(message.from_user.id)
    reminders = db.get_user_reminders(message.from_user.id)
    count = len(reminders)

    header = f"📋Напоминания ({count})\n\n" if count > 0 else "📋Напоминания\n\n"
    await message.answer(header + reminders_text, reply_markup=reminders_keyboard)

@router.message()
async def handle_reminder_input(message: types.Message):
    """обрабатывает ввод даты, времени и текста"""

    user_id = message.from_user.id
    if user_id not in user_states:
        return

    state = user_states[user_id]

    if message.text == "⛔Отмена":
        user_states.pop(user_id, None)
        await message.answer(
            "❌Операция отменена",
            reply_markup=main_keyboard
        )
        return

    if state['action'] == 'add':
        await proc_add_reminder(message, state)

    elif state['action'] == 'delete':
        await proc_delete_reminder(message, state)

async def proc_add_reminder(message: types.Message, state):
    user_id = message.from_user.id
    step = state['step']
    data = state['data']

    if step == 'date':
        user = db.get_user(user_id)
        if not user or user.get('time_offset') is None:
            await message.answer(
                "⚠️Для создания напоминаний нужен часовой пояс!\n\n"
                "Настройте местоположение:\n"
                "📍/set_location — отправить геопозицию\n"
                "🏙️/set_city Москва — указать город",
                reply_markup=main_keyboard
            )
            user_states.pop(user_id, None)
            return

        try:
            obj_date = datetime.strptime(message.text.strip(), '%d.%m.%Y')
            today = datetime.now().date()
            if obj_date.date() < today:
                await message.answer(
                    "❌Нельзя создавать напоминания на прошедшую дату.\n\n"
                    "Введите дату в формате <b>ДД.ММ.ГГГГ</b> (сегодня или позже):",
                    reply_markup=cancel_keyboard,
                    parse_mode="HTML"
                )
                return

            data['date'] = message.text.strip()
            state['step'] = 'time'
            user_states[user_id] = state

            await message.answer(
                f"📅Дата: {message.text.strip()}\n\n"
                "⏰Введите время в формате <b>ЧЧ:ММ</b>\n"
                "Пример: 15:30\n\n"
                "Для отмены нажмите '⛔Отмена'",
                reply_markup=cancel_keyboard,
                parse_mode="HTML"
            )
        except ValueError:
            await message.answer(
                "❌Неверный формат даты.\n"
                "Используйте формат <b>ДД.ММ.ГГГГ</b>\n"
                "Пример: 15.06.2026",
                reply_markup=cancel_keyboard,
                parse_mode="HTML"
            )

    elif step == 'time':
        try:
            hour, minute = map(int, message.text.strip().split(':'))
            if hour < 0 or hour > 23 or minute < 0 or minute > 59:
                raise ValueError

            time_str = f"{hour:02d}:{minute:02d}"
            user = db.get_user(user_id)
            time_offset = user['time_offset']

            date_str = data['date']
            now_utc = datetime.now(timezone.utc)
            now_local = now_utc + timedelta(seconds=time_offset)
            local_dt = datetime.strptime(f"{date_str} {time_str}", '%d.%m.%Y %H:%M')
            local_dt = local_dt.replace(tzinfo=timezone.utc) + timedelta(seconds=time_offset)

            if local_dt <= now_local:
                await message.answer(
                    f"❌Нельзя создавать напоминания на прошедшее время.\n\n"
                    f"Сейчас {now_local.strftime('%d.%m.%Y %H:%M')}\n"
                    f"Вы выбрали {local_dt.strftime('%d.%m.%Y %H:%M')}\n\n"
                    "Пожалуйста, выберите будущее время.",
                    reply_markup=cancel_keyboard,
                    parse_mode="HTML"
                )
                return

            data['time'] = time_str
            state['step'] = 'text'
            user_states[user_id] = state

            await message.answer(
                f"📅Дата: {data['date']}\n"
                f"⏰Время: {time_str}\n\n"
                "📝Введите текст напоминания:\n"
                "Пример: Купить молоко\n\n"
                "Для отмены нажмите '⛔Отмена'",
                reply_markup=cancel_keyboard,
                parse_mode="HTML"
            )
        except ValueError:
            await message.answer(
                "❌Неверный формат времени.\n"
                "Используйте формат <b>ЧЧ:ММ</b>\n"
                "Пример: 15:30",
                reply_markup=cancel_keyboard,
                parse_mode="HTML"
            )

    elif step == 'text':
        reminder_text = message.text.strip()

        if not reminder_text:
            await message.answer(
                "❌Текст напоминания не может быть пустым. Введите текст:",
                reply_markup=cancel_keyboard
            )
            return

        date_str = data['date']
        time_str = data['time']

        user = db.get_user(user_id)

        if not user or user.get('time_offset') is None:
            await message.answer(
                "⚠️Для создания напоминаний нужен часовой пояс!\n\n"
                "Настройте местоположение:\n"
                "📍/set_location — отправить геопозицию\n"
                "🏙️/set_city Москва — указать город",
                reply_markup=main_keyboard
            )
            user_states.pop(user_id, None)
            return

        time_offset = user['time_offset']
        now_utc = datetime.now(timezone.utc)
        now_local = now_utc + timedelta(seconds=time_offset)
        local_dt = datetime.strptime(f"{date_str} {time_str}", '%d.%m.%Y %H:%M')
        local_dt = local_dt.replace(tzinfo=timezone.utc) + timedelta(seconds=time_offset)

        if local_dt <= now_local:
            await message.answer(
                f"❌Нельзя создавать напоминания на прошедшее время.\n\n"
                f"Сейчас {now_local.strftime('%d.%m.%Y %H:%M')}\n"
                f"Вы выбрали {local_dt.strftime('%d.%m.%Y %H:%M')}\n\n"
                "Пожалуйста, выберите будущее время.",
                reply_markup=main_keyboard
            )
            user_states.pop(user_id, None)
            return

        local_date = datetime.strptime(f"{date_str} {time_str}", '%d.%m.%Y %H:%M')
        utc_dt = local_date - timedelta(seconds=time_offset)
        remind_at_utc = utc_dt.strftime('%Y-%m-%d %H:%M:%S')

        existing_reminders = db.get_user_reminders(user_id)

        for i in existing_reminders:
            if i['remind_at_utc'] == remind_at_utc:
                await message.answer(
                    f"❌На {date_str} в {time_str} уже есть напоминание:\n"
                    f"'{i['reminder_text']}'\n\n"
                    "Пожалуйста, выберите другое время.",
                    reply_markup=main_keyboard
                )
                user_states.pop(user_id, None)
                return

        db.add_reminder(user_id, reminder_text, remind_at_utc)
        user_states.pop(user_id, None)

        remind_at_local = datetime.strptime(remind_at_utc, '%Y-%m-%d %H:%M:%S') + timedelta(seconds=time_offset)
        date_format = remind_at_local.strftime('%d.%m.%Y в %H:%M')

        await message.answer(
            f"✅Напоминание создано!\n\n"
            f"📝{reminder_text}\n"
            f"⏰{date_format}\n\n"
            f"Управление напоминаниями: /reminders",
            reply_markup=main_keyboard
        )

async def proc_delete_reminder(message: types.Message, state):
    user_id = message.from_user.id
    step = state['step']
    data = state['data']

    if step == 'date':
        user = db.get_user(user_id)
        if not user or user.get('time_offset') is None:
            await message.answer(
                "⚠️Для удаления напоминаний нужен часовой пояс!\n\n"
                "Настройте местоположение:\n"
                "📍/set_location — отправить геопозицию\n"
                "🏙️/set_city Москва — указать город",
                reply_markup=main_keyboard
            )
            user_states.pop(user_id, None)
            return

        try:
            datetime.strptime(message.text.strip(), '%d.%m.%Y')
            data['date'] = message.text.strip()
            state['step'] = 'time'
            user_states[user_id] = state

            await message.answer(
                f"📅Дата: {message.text.strip()}\n\n"
                "⏰Введите время в формате <b>ЧЧ:ММ</b>\n"
                "Пример: 15:30\n\n"
                "Для отмены нажмите '⛔Отмена'",
                reply_markup=cancel_keyboard,
                parse_mode="HTML"
            )
        except ValueError:
            await message.answer(
                "❌Неверный формат даты.\n"
                "Используйте формат <b>ДД.ММ.ГГГГ</b>\n"
                "Пример: 15.06.2026",
                reply_markup=cancel_keyboard,
                parse_mode="HTML"
            )

    elif step == 'time':
        try:
            hours, minutes = map(int, message.text.strip().split(':'))
            if hours < 0 or hours > 23 or minutes < 0 or minutes > 59:
                raise ValueError

            time_str = f"{hours:02d}:{minutes:02d}"
            date_str = data['date']

            user = db.get_user(user_id)

            if not user or user.get('time_offset') is None:
                await message.answer(
                    "⚠️Для удаления напоминаний нужен часовой пояс!\n\n"
                    "Настройте местоположение:\n"
                    "📍/set_location — отправить геопозицию\n"
                    "🏙️/set_city Москва — указать город",
                    reply_markup=main_keyboard
                )
                user_states.pop(user_id, None)
                return

            time_offset = user['time_offset']
            local_date = datetime.strptime(f"{date_str} {time_str}", '%d.%m.%Y %H:%M')
            utc_dt = local_date - timedelta(seconds=time_offset)
            remind_at_utc = utc_dt.strftime('%Y-%m-%d %H:%M:%S')

            reminders = db.get_user_reminders(user_id)
            found = None
            for i in reminders:
                if i['remind_at_utc'] == remind_at_utc:
                    found = i
                    break

            if not found:
                await message.answer(
                    f"❌На {date_str} в {time_str} нет напоминаний.\n\n"
                    "Проверьте дату и время.",
                    reply_markup=main_keyboard
                )
                user_states.pop(user_id, None)
                return

            db.delete_user_reminder(user_id, found['id'])
            user_states.pop(user_id, None)

            await message.answer(
                f"✅Напоминание удалено!\n\n"
                f"📝{found['reminder_text']}\n"
                f"⏰{date_str} в {time_str}\n\n"
                f"Управление напоминаниями: /reminders",
                reply_markup=main_keyboard
            )

        except ValueError:
            await message.answer(
                "❌Неверный формат времени.\n"
                "Используйте формат <b>ЧЧ:ММ</b>\n"
                "Пример: 15:30",
                reply_markup=cancel_keyboard,
                parse_mode="HTML"
            )

@router.message(Command("my_reminders"))
async def cmd_my_reminders(message: types.Message):
    await show_reminders(message)


