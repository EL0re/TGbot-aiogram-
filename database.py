import sqlite3

from config import DATABASE

class Database:

    def __init__(self, db: str = DATABASE):
        self.db = db
        self._init_tables()

    def _init_tables(self):
        connection = sqlite3.connect(self.db)
        cursor = connection.cursor()

        cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            city TEXT,
            latitude REAL,
            longitude REAL,
            time_offset INTEGER,
            location_priority TEXT DEFAULT 'coords',
            registered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_active TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            morning_notify_time TEXT,
            evening_notify_time TEXT,
            morning_enabled INTEGER DEFAULT 0,
            evening_enabled INTEGER DEFAULT 0,
            alert_enabled INTEGER DEFAULT 0,
            advice_enabled INTEGER DEFAULT 1,
            last_morning_sent DATE,
            last_evening_sent DATE
            )
        ''')

        cursor.execute('''
        CREATE TABLE IF NOT EXISTS reminders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            reminder_text TEXT NOT NULL,
            remind_at_utc TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
            )
        ''')

        connection.commit()
        connection.close()

    def save_user(self, user_id, username=None):

        connection = sqlite3.connect(self.db)
        cursor = connection.cursor()

        cursor.execute(
            'INSERT OR IGNORE INTO users (user_id, username) VALUES (?, ?)',
            (user_id, username)
        )
        connection.commit()
        connection.close()

    def get_user(self, user_id):
        connection = sqlite3.connect(self.db)
        cursor = connection.cursor()

        cursor.execute(
            'SELECT * FROM users WHERE user_id = ?',
            (user_id,)
        )
        row = cursor.fetchone()
        connection.close()

        if row:
            return {
                'user_id': row[0],
                'username': row[1],
                'city': row[2],
                'latitude': row[3],
                'longitude': row[4],
                'time_offset': row[5],
                'location_priority': row[6],
                'registered_at': row[7],
                'last_active': row[8],
                'morning_notify_time': row[9],
                'evening_notify_time': row[10],
                'morning_enabled': row[11],
                'evening_enabled': row[12],
                'alert_enabled': row[13],
                'advice_enabled': row[14],
            }
        else:
            return None

    def update_location(self, user_id, latitude, longitude, city, time_offset):
        connection = sqlite3.connect(self.db)
        cursor = connection.cursor()

        cursor.execute('''
            UPDATE users SET latitude = ?, longitude = ?, city = ?, time_offset = ?, 
            location_priority = 'coords', last_active = CURRENT_TIMESTAMP
            WHERE user_id = ?''',
            (latitude, longitude, city, time_offset, user_id)
        )

        connection.commit()
        connection.close()

    def update_city_manual(self, user_id, city, time_offset):
        connection = sqlite3.connect(self.db)
        cursor = connection.cursor()

        cursor.execute('''
            UPDATE users SET city = ?, time_offset = ?, location_priority = 'city', 
            last_active = CURRENT_TIMESTAMP
            WHERE user_id = ?''',
            (city, time_offset, user_id)
        )

        connection.commit()
        connection.close()

    def set_location_priority(self, user_id, location_priority):
        """флаг приоритета запроса апи погоды"""
        connection = sqlite3.connect(self.db)
        cursor = connection.cursor()

        cursor.execute('UPDATE users SET location_priority = ? WHERE user_id = ?',
                       (location_priority, user_id)
                       )
        connection.commit()
        connection.close()

    def update_notify_time(self, user_id, notify_type, notify_time_utc, enabled):
        """изменение времени и флага уведом. утро/вечер"""
        connection = sqlite3.connect(self.db)
        cursor = connection.cursor()

        if notify_type == 'morning':
            cursor.execute('''
                UPDATE users SET morning_notify_time = ?, morning_enabled = ?, 
                last_active = CURRENT_TIMESTAMP WHERE user_id = ?''',
                (notify_time_utc, enabled, user_id)
            )
        else:
            cursor.execute('''
                UPDATE users SET evening_notify_time = ?, evening_enabled = ?, 
                last_active = CURRENT_TIMESTAMP WHERE user_id = ?''',
                (notify_time_utc, enabled, user_id)
            )
        connection.commit()
        connection.close()

    def update_flag(self, user_id, flag_name, value):
        """обновление флагов уведомлений"""
        connection = sqlite3.connect(self.db)
        cursor = connection.cursor()

        cursor.execute(
            f'UPDATE users SET {flag_name} = ?, last_active = CURRENT_TIMESTAMP WHERE user_id = ?',
            (value, user_id)
        )
        connection.commit()
        connection.close()

    def get_users_to_notify(self, current_time_utc, notify_type):
        """Возв.пользователей, которым пора отправить уведомление"""
        connection = sqlite3.connect(self.db)
        cursor = connection.cursor()

        time_field = f'{notify_type}_notify_time'
        enabled_field = f'{notify_type}_enabled'
        sent_field = f'last_{notify_type}_sent'

        cursor.execute(
            f'''SELECT user_id, city, latitude, longitude, advice_enabled, location_priority
                FROM users WHERE {time_field} = ? AND {enabled_field} = 1
                AND ({sent_field} IS NULL OR {sent_field} < DATE('now'))''',
            (current_time_utc,)
        )

        rows = cursor.fetchall()
        connection.close()

        result = []
        for row in rows:
            result.append({
                'user_id': row[0],
                'city': row[1],
                'latitude': row[2],
                'longitude': row[3],
                'advice_enabled': row[4],
                'location_priority': row[5]
            })

        return result

    def get_inactive_users(self, days=30):
        """Список неактивных пользователей 30 дней"""
        connection = sqlite3.connect(self.db)
        cursor = connection.cursor()

        cursor.execute('''SELECT user_id, username, last_active
                       FROM users WHERE last_active < datetime('now', ?)''',
                       (f'-{days} days',)
                       )
        rows = cursor.fetchall()
        connection.close()

        result = []
        for row in rows:
            result.append({
                'user_id': row[0],
                'username': row[1],
                'last_active': row[2],
            })

        return result

    def disable_inactive_notifications(self, days=30):
        """Отключение уведом. у неактивных юзеров"""
        connection = sqlite3.connect(self.db)
        cursor = connection.cursor()

        cursor.execute('''
            UPDATE users SET morning_enabled = 0, evening_enabled = 0, alert_enabled = 0, advice_enabled = 0
            WHERE DATE(last_active) < DATE('now', ?)''',
            (f'-{days}, days',)
        )
        completed = cursor.rowcount
        connection.commit()
        connection.close()

        return completed

    #НАПОМИНАНИЯ, таблица reminders

    def add_reminder(self, user_id, reminder_text, remind_at_utc):
        connection = sqlite3.connect(self.db)
        cursor = connection.cursor()

        cursor.execute('''
            INSERT INTO reminders (user_id, reminder_text, remind_at_utc) VALUES (?, ?, ?)''',
            (user_id, reminder_text, remind_at_utc)
        )

        connection.commit()
        connection.close()

    def get_overdue_reminders(self, current_time_utc):
        """Возв.просроченные напоминания"""
        connection = sqlite3.connect(self.db)
        cursor = connection.cursor()

        cursor.execute('''
            SELECT id, user_id, reminder_text FROM reminders
            WHERE remind_at_utc <= ?''',
            (current_time_utc,)
        )
        rows = cursor.fetchall()
        connection.close()

        result = []
        for row in rows:
            result.append({
                'id': row[0],
                'user_id': row[1],
                'reminder_text': row[2]
            })

        return result

    def delete_reminder(self, reminder_id):
        """Удаляет отправленное напоминание"""
        connection = sqlite3.connect(self.db)
        cursor = connection.cursor()

        cursor.execute('DELETE FROM reminders WHERE id = ?',
                       (reminder_id,))
        connection.commit()
        connection.close()

    def get_user_reminders(self, user_id):
        """Возв.все напоминания пользователя"""
        connection = sqlite3.connect(self.db)
        cursor = connection.cursor()

        cursor.execute('''
            SELECT id, reminder_text, remind_at_utc FROM reminders
            WHERE user_id = ? ORDER BY remind_at_utc ASC''',
            (user_id,)
        )

        rows = cursor.fetchall()
        connection.close()

        result = []
        for row in rows:
            result.append({
                'id': row[0],
                'reminder_text': row[1],
                'remind_at_utc': row[2]
            })

        return result

    def delete_user_reminder(self, user_id, reminder_id):
        """Удаление напоминания пользователем"""
        connection = sqlite3.connect(self.db)
        cursor = connection.cursor()

        cursor.execute('DELETE FROM reminders WHERE id = ? AND user_id = ?',
                       (reminder_id, user_id)
        )

        completed = cursor.rowcount > 0 #bool
        connection.commit()
        connection.close()

        return completed

    def update_morning_sent(self, user_id):
        """Обновляет дату последней отправки утреннего уведомления"""
        connection = sqlite3.connect(self.db)
        cursor = connection.cursor()
        cursor.execute('''
            UPDATE users SET last_morning_sent = DATE('now') WHERE user_id = ?
        ''', (user_id,))
        connection.commit()
        connection.close()

    def update_evening_sent(self, user_id):
        """Обновляет дату последней отправки вечернего уведомления"""
        connection = sqlite3.connect(self.db)
        cursor = connection.cursor()
        cursor.execute('''
            UPDATE users SET last_evening_sent = DATE('now') WHERE user_id = ?
        ''', (user_id,))
        connection.commit()
        connection.close()
