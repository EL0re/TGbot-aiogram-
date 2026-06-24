from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove, InlineKeyboardMarkup, InlineKeyboardButton

main_keyboard = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="⛅ Текущая погода"), KeyboardButton(text="⚙️ Настройки")],
        [KeyboardButton(text="📅 Прогноз на 5 дней"), KeyboardButton(text="🕐 Почасовая погода")],
        [KeyboardButton(text="⏰ Напоминание"), KeyboardButton(text="❓ Помощь")]
    ],
    resize_keyboard=True
)

setup_keyboard = InlineKeyboardMarkup(
    inline_keyboard=[
        [InlineKeyboardButton(text="📍По геопозиции", callback_data="setup_location"),
         InlineKeyboardButton(text="🏙️По названию города", callback_data="setup_city")]
    ]
)

priority_keyboard = InlineKeyboardMarkup(inline_keyboard=[
    [
        InlineKeyboardButton(text="📍 Геопозиция", callback_data="priority_coords"),
        InlineKeyboardButton(text="🏙 Город", callback_data="priority_city")
    ]
])

