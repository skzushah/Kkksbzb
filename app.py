# bot.py - ПОЛНАЯ ВЕРСИЯ ДЛЯ RAILWAY

import telebot
from telebot import types
import requests
import sqlite3
import random
import string
import re
import urllib.parse
import os
import json
import logging
import time
from datetime import datetime
from typing import Dict, Any, Optional, List

# ================== КОНФИГ ==================
BOT_TOKEN = os.environ.get("BOT_TOKEN", "8834067575:AAH-ahthMi2jlBNM5EKmcdf7M1DanOGP_Wo")
OWNER_ID = int(os.environ.get("OWNER_ID", "8408746678"))
ADMIN_IDS = [int(x) for x in os.environ.get("ADMIN_IDS", "8408746678").split(",")]

# ВСЕ API КЛЮЧИ
SMSC_LOGIN = os.environ.get("SMSC_LOGIN", "kirahacker333")
SMSC_PSW = os.environ.get("SMSC_PSW", "Zangar5050!")
IPGEO_API_KEY = os.environ.get("IPGEO_API_KEY", "73d99145d2e948779263360bfeb67ecc")
SHODAN_KEY = os.environ.get("SHODAN_KEY", "i7S1TEgdEoz3aNPKn6tH7aHFKwqmPrPF")
HUNTER_API_KEY = os.environ.get("HUNTER_API_KEY", "c750a854258bf1a9c264f6166ca7e34f0a3c783d")
DEPSEARCH_TOKEN = os.environ.get("DEPSEARCH_TOKEN", "XV1rGjJyryowCyGMKqfJ72ozJtF0bhoF")
REASON_API_KEY = os.environ.get("REASON_API_KEY", "jupit-6369a9ee7ac97336c92a4297b2")

BANNER_PATH = os.environ.get("BANNER_PATH", "banner.jpg")
DB_PATH = os.environ.get("DB_PATH", "bot_data.db")

# ================== БАЗА ДАННЫХ ==================
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    conn.executescript('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            telegram_id INTEGER UNIQUE NOT NULL,
            username TEXT,
            first_name TEXT,
            last_name TEXT,
            registered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            requests_total INTEGER DEFAULT 0,
            requests_balance INTEGER DEFAULT 10,
            daily_requests INTEGER DEFAULT 0,
            last_request_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            is_admin INTEGER DEFAULT 0,
            is_owner INTEGER DEFAULT 0,
            is_banned INTEGER DEFAULT 0,
            referred_by INTEGER,
            referral_count INTEGER DEFAULT 0,
            referral_code TEXT UNIQUE
        );
        CREATE TABLE IF NOT EXISTS promocodes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT UNIQUE NOT NULL,
            requests_amount INTEGER NOT NULL,
            created_by INTEGER,
            used_count INTEGER DEFAULT 0,
            max_uses INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            is_active INTEGER DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS promo_usage (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            promo_id INTEGER,
            used_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS search_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            query TEXT,
            search_type TEXT,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    ''')
    conn.commit()
    conn.close()

def get_or_create_user(telegram_id, username=None, first_name=None, last_name=None):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE telegram_id = ?", (telegram_id,))
    user = cursor.fetchone()
    if not user:
        ref_code = ''.join(random.choices(string.ascii_letters + string.digits, k=8))
        is_owner = 1 if telegram_id == OWNER_ID else 0
        is_admin = 1 if telegram_id in ADMIN_IDS else 0
        cursor.execute('INSERT INTO users (telegram_id, username, first_name, last_name, referral_code, is_owner, is_admin, requests_balance) VALUES (?, ?, ?, ?, ?, ?, ?, 10)',
                      (telegram_id, username, first_name, last_name, ref_code, is_owner, is_admin))
        conn.commit()
        cursor.execute("SELECT * FROM users WHERE telegram_id = ?", (telegram_id,))
        user = cursor.fetchone()
    else:
        if telegram_id == OWNER_ID:
            cursor.execute("UPDATE users SET is_owner = 1 WHERE telegram_id = ?", (telegram_id,))
            conn.commit()
        if telegram_id in ADMIN_IDS:
            cursor.execute("UPDATE users SET is_admin = 1 WHERE telegram_id = ?", (telegram_id,))
            conn.commit()
        if username:
            cursor.execute("UPDATE users SET username = ? WHERE telegram_id = ?", (username, telegram_id))
        if first_name:
            cursor.execute("UPDATE users SET first_name = ? WHERE telegram_id = ?", (first_name, telegram_id))
        conn.commit()
    conn.close()
    return dict(user)

def get_user_by_telegram_id(telegram_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE telegram_id = ?", (telegram_id,))
    user = cursor.fetchone()
    conn.close()
    if user:
        user = dict(user)
        if user.get('last_request_date') and isinstance(user['last_request_date'], str):
            try:
                datetime.strptime(user['last_request_date'], '%Y-%m-%d %H:%M:%S.%f')
            except ValueError:
                try:
                    dt = datetime.strptime(user['last_request_date'], '%Y-%m-%d %H:%M:%S')
                    user['last_request_date'] = dt.strftime('%Y-%m-%d %H:%M:%S.%f')
                except:
                    pass
    return user

def deduct_request(telegram_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE telegram_id = ?", (telegram_id,))
    user = cursor.fetchone()
    if not user:
        conn.close()
        return False
    user = dict(user)
    if user['is_banned']:
        conn.close()
        return False
    
    today = datetime.now().date()
    last_date_str = user['last_request_date']
    if last_date_str:
        try:
            last_date = datetime.strptime(last_date_str, '%Y-%m-%d %H:%M:%S.%f').date()
        except ValueError:
            try:
                last_date = datetime.strptime(last_date_str, '%Y-%m-%d %H:%M:%S').date()
            except:
                last_date = today
    else:
        last_date = today
    
    if last_date != today:
        cursor.execute("UPDATE users SET daily_requests = 0, last_request_date = CURRENT_TIMESTAMP WHERE telegram_id = ?", (telegram_id,))
        conn.commit()
    
    cursor.execute("SELECT * FROM users WHERE telegram_id = ?", (telegram_id,))
    user = dict(cursor.fetchone())
    
    if user['daily_requests'] >= 10:
        conn.close()
        return False
    if user['requests_balance'] <= 0:
        conn.close()
        return False
    
    cursor.execute('UPDATE users SET requests_balance = requests_balance - 1, daily_requests = daily_requests + 1, requests_total = requests_total + 1 WHERE telegram_id = ?', (telegram_id,))
    conn.commit()
    conn.close()
    return True

# ================== КЛАВИАТУРЫ ==================
def main_keyboard(is_admin=False):
    markup = types.ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
    buttons = [
        types.KeyboardButton("🔍 Поиск"),
        types.KeyboardButton("👤 Профиль"),
        types.KeyboardButton("💰 Прайс"),
        types.KeyboardButton("🎁 Рефералы"),
        types.KeyboardButton("🎟 Промокод")
    ]
    if is_admin:
        buttons.append(types.KeyboardButton("⚙️ Админ панель"))
    markup.add(*buttons)
    return markup

def search_keyboard():
    markup = types.ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
    buttons = [
        types.KeyboardButton("📱 Телефон"),
        types.KeyboardButton("👤 ФИО"),
        types.KeyboardButton("👤 ФИО + Дата"),
        types.KeyboardButton("👤 ФИО + Город"),
        types.KeyboardButton("👤 Фамилия Имя"),
        types.KeyboardButton("👤 Фамилия Имя + Город"),
        types.KeyboardButton("✉️ Email"),
        types.KeyboardButton("🔢 ИНН"),
        types.KeyboardButton("🌐 IP"),
        types.KeyboardButton("👤 Никнейм"),
        types.KeyboardButton("🆔 Паспорт"),
        types.KeyboardButton("🚗 VIN"),
        types.KeyboardButton("🔗 VK"),
        types.KeyboardButton("🔍 Поиск (авто)"),
        types.KeyboardButton("🔙 Назад в меню")
    ]
    markup.add(*buttons)
    return markup

def admin_keyboard():
    markup = types.ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
    buttons = [
        types.KeyboardButton("📥 Выдать запросы"),
        types.KeyboardButton("📤 Забрать запросы"),
        types.KeyboardButton("👑 Выдать админа"),
        types.KeyboardButton("🎟 Создать промокод"),
        types.KeyboardButton("🚫 Забанить"),
        types.KeyboardButton("📢 Рассылка"),
        types.KeyboardButton("📋 Все пользователи"),
        types.KeyboardButton("🔍 Запросы пользователя"),
        types.KeyboardButton("👤 Профиль пользователя"),
        types.KeyboardButton("📊 Статистика"),
        types.KeyboardButton("🔙 Назад в меню")
    ]
    markup.add(*buttons)
    return markup

def back_keyboard():
    markup = types.ReplyKeyboardMarkup(row_width=1, resize_keyboard=True)
    markup.add(types.KeyboardButton("🔙 Назад в меню"))
    return markup

# ================== КЕШ ДЛЯ РЕЗУЛЬТАТОВ ==================
search_cache = {}

# ================== API АДАПТЕРЫ ==================

class ReasonAdapter:
    BASE_URL = "https://graph.maybebot.icu/japi/v1/search"
    TYPES = ["phone", "fio", "email", "inn", "ip", "nick", "passport", "vin", "vk"]
    
    def search(self, search_type: str, query: str) -> Dict[str, Any]:
        headers = {
            "access_token": REASON_API_KEY,
            "Content-Type": "application/json"
        }
        payload = {"search_type": search_type, "query": query.strip()}
        
        print(f"[Reason] Запрос: {search_type} -> {query}")
        
        try:
            response = requests.post(
                self.BASE_URL,
                headers=headers,
                json=payload,
                timeout=60
            )
            print(f"[Reason] Статус: {response.status_code}")
            
            if response.status_code == 200:
                return response.json()
            else:
                return {"error": f"HTTP {response.status_code}", "text": response.text[:200]}
        except requests.exceptions.Timeout:
            return {"error": "Timeout (60s)"}
        except requests.exceptions.ConnectionError:
            return {"error": "Connection error"}
        except Exception as e:
            return {"error": str(e)}


class IPGeoAdapter:
    BASE_URL = "https://api.ipgeo.ru/v1"
    
    def get_ip_info(self, ip: str) -> Dict[str, Any]:
        url = f"{self.BASE_URL}?api_key={IPGEO_API_KEY}&ip={ip}"
        
        print(f"[IPGeo] Запрос: {ip}")
        
        try:
            response = requests.get(url, timeout=30)
            print(f"[IPGeo] Статус: {response.status_code}")
            
            if response.status_code == 200:
                return response.json()
            else:
                return {"error": f"HTTP {response.status_code}"}
        except requests.exceptions.Timeout:
            return {"error": "Timeout (30s)"}
        except Exception as e:
            return {"error": str(e)}


class ShodanAdapter:
    BASE_URL = "https://api.shodan.io"
    
    def search_ip(self, ip: str) -> Dict[str, Any]:
        url = f"{self.BASE_URL}/shodan/host/{ip}?key={SHODAN_KEY}"
        
        print(f"[Shodan] Запрос: {ip}")
        
        try:
            response = requests.get(url, timeout=45)
            print(f"[Shodan] Статус: {response.status_code}")
            
            if response.status_code == 200:
                return response.json()
            else:
                return {"error": f"HTTP {response.status_code}"}
        except requests.exceptions.Timeout:
            return {"error": "Timeout (45s)"}
        except Exception as e:
            return {"error": str(e)}


class HunterAdapter:
    BASE_URL = "https://api.hunter.io/v2"
    
    def search_email(self, email: str) -> Dict[str, Any]:
        url = f"{self.BASE_URL}/email-verifier?api_key={HUNTER_API_KEY}&email={email}"
        
        print(f"[Hunter] Запрос: {email}")
        
        try:
            response = requests.get(url, timeout=30)
            print(f"[Hunter] Статус: {response.status_code}")
            
            if response.status_code == 200:
                return response.json()
            else:
                return {"error": f"HTTP {response.status_code}"}
        except requests.exceptions.Timeout:
            return {"error": "Timeout (30s)"}
        except Exception as e:
            return {"error": str(e)}


class SMSCAdapter:
    BASE_URL = "https://smsc.ru/sys/balance.php"
    
    def check_phone(self, phone: str) -> Dict[str, Any]:
        url = f"{self.BASE_URL}?login={SMSC_LOGIN}&psw={SMSC_PSW}&phone={phone}&fmt=json"
        
        print(f"[SMSC] Запрос: {phone}")
        
        try:
            response = requests.get(url, timeout=20)
            print(f"[SMSC] Статус: {response.status_code}")
            
            if response.status_code == 200:
                try:
                    return response.json()
                except:
                    return {"status": "ok", "phone": phone, "data": response.text}
            else:
                return {"error": f"HTTP {response.status_code}"}
        except requests.exceptions.Timeout:
            return {"error": "Timeout (20s)"}
        except Exception as e:
            return {"error": str(e)}


class Aggregator:
    def __init__(self):
        self.reason = ReasonAdapter()
        self.ipgeo = IPGeoAdapter()
        self.shodan = ShodanAdapter()
        self.hunter = HunterAdapter()
        self.smsc = SMSCAdapter()
    
    def search_all(self, query: str, search_type: str = None) -> Dict[str, Any]:
        result = {
            "query": query,
            "search_type": search_type or "auto",
            "timestamp": datetime.now().isoformat()
        }
        
        print(f"\n[Аггрегатор] Поиск: {query} (тип: {search_type or 'auto'})")
        print("="*50)
        
        detected = search_type
        if not detected:
            detected = self._detect_type(query)
        
        if detected in ReasonAdapter.TYPES:
            r_type = "nick" if detected == "nickname" else detected
            result["reason"] = self.reason.search(r_type, query)
            print(f"[Reason] Тип: {r_type}")
        else:
            result["reason"] = self.search_all_types(query)
            print(f"[Reason] Поиск по всем типам")
        
        if detected == "ip" or re.match(r'^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$', query):
            result["ipgeo"] = self.ipgeo.get_ip_info(query)
            result["shodan"] = self.shodan.search_ip(query)
            print(f"[IP/Shodan] IP: {query}")
        
        if detected == "email" and "@" in query:
            result["hunter"] = self.hunter.search_email(query)
            print(f"[Hunter] Email: {query}")
        
        if detected == "phone":
            phone = re.sub(r'[\s\-\(\)\+]', '', query)
            result["smsc"] = self.smsc.check_phone(phone)
            print(f"[SMSC] Телефон: {phone}")
        
        print("="*50)
        return result
    
    def search_all_types(self, query: str) -> Dict[str, Any]:
        all_results = []
        for st in ReasonAdapter.TYPES:
            r_type = "nick" if st == "nickname" else st
            try:
                response = self.reason.search(r_type, query)
                if "results" in response and response["results"]:
                    all_results.extend(response["results"])
            except:
                continue
        
        seen = set()
        unique_results = []
        for item in all_results:
            item_key = json.dumps(item, sort_keys=True, ensure_ascii=False)
            if item_key not in seen:
                seen.add(item_key)
                unique_results.append(item)
        
        return {"results": unique_results, "total": len(unique_results)}
    
    def _detect_type(self, query: str) -> str:
        if re.match(r'^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$', query):
            return "ip"
        if "@" in query:
            return "email"
        phone = re.sub(r'[\s\-\(\)\+]', '', query)
        if phone.isdigit() and len(phone) >= 10:
            return "phone"
        vin = re.sub(r'[\s\-]', '', query)
        if len(vin) == 17 and re.search(r'[A-Z0-9]', vin):
            return "vin"
        if query.startswith("vk.com/") or query.startswith("id"):
            return "vk"
        return "fio"

# ================== ФУНКЦИЯ КОНВЕРТАЦИИ ДАТЫ ==================
def convert_date_format(date_str: str) -> str:
    if not date_str:
        return date_str
    date_str = str(date_str).strip()
    if re.match(r'^\d{2}\.\d{2}\.\d{4}$', date_str):
        return date_str
    if re.match(r'^\d{4}-\d{2}-\d{2}$', date_str):
        parts = date_str.split('-')
        return f"{parts[2]}.{parts[1]}.{parts[0]}"
    if re.match(r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}', date_str):
        parts = date_str.split(' ')[0].split('-')
        return f"{parts[2]}.{parts[1]}.{parts[0]}"
    if re.match(r'^\d{4}$', date_str):
        return date_str
    return date_str

# ================== ФУНКЦИЯ ДЛЯ СОЗДАНИЯ ДОСЬЕ ==================
def create_dossier(results: list) -> str:
    dossier = {
        "📞 Телефоны": set(),
        "📧 Email": set(),
        "👤 ФИО": set(),
        "🎂 Дата рождения": set(),
        "📍 Адрес": set(),
        "🆔 СНИЛС": set(),
        "🔢 ИНН": set(),
        "📄 Паспорт": set(),
        "🚗 Номер машины": set(),
        "🚗 VIN": set(),
        "📍 Место рождения": set(),
        "👤 Никнейм": set()
    }
    
    for item in results:
        for key in ["phone", "phone_number", "Телефон", "phones"]:
            if key in item and item[key]:
                if isinstance(item[key], list):
                    for val in item[key]:
                        if val:
                            dossier["📞 Телефоны"].add(str(val).strip())
                else:
                    dossier["📞 Телефоны"].add(str(item[key]).strip())
        
        for key in ["email", "Email", "mail", "emails"]:
            if key in item and item[key]:
                if isinstance(item[key], list):
                    for val in item[key]:
                        if val:
                            dossier["📧 Email"].add(str(val).strip())
                else:
                    dossier["📧 Email"].add(str(item[key]).strip())
        
        for key in ["fio", "name", "full_name", "ФИО", "names"]:
            if key in item and item[key]:
                value = str(item[key]).strip()
                words = value.split()
                if len(words) > 3:
                    value = " ".join(words[:3])
                dossier["👤 ФИО"].add(value)
        
        for key in ["birth_date", "dob", "date_of_birth", "birthday", "Дата рождения"]:
            if key in item and item[key]:
                value = convert_date_format(str(item[key]).strip())
                dossier["🎂 Дата рождения"].add(value)
        
        for key in ["address", "Адрес", "addresses"]:
            if key in item and item[key]:
                if isinstance(item[key], list):
                    for val in item[key]:
                        if val:
                            dossier["📍 Адрес"].add(str(val).strip())
                else:
                    dossier["📍 Адрес"].add(str(item[key]).strip())
        
        for key in ["snils", "СНИЛС"]:
            if key in item and item[key]:
                dossier["🆔 СНИЛС"].add(str(item[key]).strip())
        
        for key in ["inn", "ИНН"]:
            if key in item and item[key]:
                dossier["🔢 ИНН"].add(str(item[key]).strip())
        
        for key in ["passport", "passport_number", "Паспорт"]:
            if key in item and item[key]:
                dossier["📄 Паспорт"].add(str(item[key]).strip())
        
        for key in ["car_number", "plate", "Номер машины"]:
            if key in item and item[key]:
                dossier["🚗 Номер машины"].add(str(item[key]).strip())
        
        for key in ["vin", "VIN"]:
            if key in item and item[key]:
                dossier["🚗 VIN"].add(str(item[key]).strip())
        
        for key in ["birth_place", "place_of_birth", "Место рождения"]:
            if key in item and item[key]:
                dossier["📍 Место рождения"].add(str(item[key]).strip())
        
        for key in ["nickname", "nick", "username", "login"]:
            if key in item and item[key]:
                dossier["👤 Никнейм"].add(str(item[key]).strip())
    
    lines = []
    lines.append("📋 **ДОСЬЕ**")
    lines.append("═" * 30)
    lines.append("")
    
    has_data = False
    for category, values in dossier.items():
        if values:
            sorted_values = sorted(list(values))[:3]
            if len(sorted_values) == 1:
                lines.append(f"{category}: {sorted_values[0]}")
            else:
                lines.append(f"{category}:")
                for i, val in enumerate(sorted_values, 1):
                    lines.append(f"  {i}. {val}")
                if len(values) > 3:
                    lines.append(f"  ... и еще {len(values) - 3}")
            lines.append("")
            has_data = True
    
    if not has_data:
        lines.append("ℹ️ Нет данных для отображения")
    
    return "\n".join(lines)

# ================== ФУНКЦИЯ ПОДСЧЕТА ИНФОРМАЦИИ ==================
def count_info_fields(item: dict) -> int:
    important_fields = [
        "fio", "name", "full_name", "ФИО",
        "birth_date", "dob", "date_of_birth", "birthday", "Дата рождения",
        "birth_place", "place_of_birth", "Место рождения",
        "phone", "phone_number", "Телефон",
        "passport", "passport_number", "Паспорт",
        "passport_issued_by", "issued_by", "Кем выдан",
        "address", "Адрес",
        "car_number", "plate", "Номер машины",
        "vin", "VIN",
        "source", "Источник",
        "email", "Email",
        "inn", "ИНН",
        "snils", "СНИЛС"
    ]
    
    count = 0
    for field in important_fields:
        if field in item and item[field] and str(item[field]).strip():
            count += 1
    return count

def sort_results_by_info(results: list) -> list:
    return sorted(results, key=lambda x: count_info_fields(x), reverse=True)

# ================== ФОРМАТИРОВАНИЕ РЕЗУЛЬТАТА ==================
def format_result_item(item: dict, index: int) -> str:
    lines = []
    lines.append(f"🔹 #{index}")
    lines.append("═" * 30)
    
    fields = {
        "👤 ФИО": ["fio", "name", "full_name", "ФИО"],
        "🎂 Дата рождения": ["birth_date", "dob", "date_of_birth", "birthday", "Дата рождения"],
        "📍 Место рождения": ["birth_place", "place_of_birth", "Место рождения"],
        "📞 Телефон": ["phone", "phone_number", "Телефон"],
        "📧 Email": ["email", "Email", "mail"],
        "📄 Паспорт": ["passport", "passport_number", "Паспорт"],
        "📍 Адрес": ["address", "Адрес"],
        "🚗 Номер машины": ["car_number", "plate", "Номер машины"],
        "🚗 VIN": ["vin", "VIN"],
        "🔢 ИНН": ["inn", "ИНН"],
        "🆔 СНИЛС": ["snils", "СНИЛС"],
        "🏫 Источник": ["source", "Источник"]
    }
    
    found = False
    for label, keys in fields.items():
        for key in keys:
            if key in item and item[key] and str(item[key]).strip():
                value = str(item[key])
                if len(value) > 200:
                    value = value[:200] + "..."
                lines.append(f"{label}: {value}")
                found = True
                break
    
    if not found:
        lines.append("ℹ️ Нет данных")
    
    return "\n".join(lines)

# ================== БОТ ==================
bot = telebot.TeleBot(BOT_TOKEN)

# ================== КОЛБЭКИ ДЛЯ ПАГИНАЦИИ ==================
@bot.callback_query_handler(func=lambda call: call.data.startswith("page_"))
def handle_pagination(call):
    try:
        parts = call.data.split("_")
        if len(parts) < 3:
            bot.answer_callback_query(call.id, "❌ Ошибка")
            return
        
        direction = parts[1]
        page = int(parts[2])
        
        cache_key = f"results_{call.message.chat.id}_{call.message.message_id}"
        cached_data = search_cache.get(cache_key)
        
        if not cached_data:
            bot.answer_callback_query(call.id, "❌ Результаты не найдены")
            return
        
        results = cached_data.get("results", [])
        total = len(results)
        
        if direction == "prev":
            page -= 1
        elif direction == "next":
            page += 1
        
        if page < 0 or page >= total:
            bot.answer_callback_query(call.id, "❌ Нет больше результатов")
            return
        
        item = results[page]
        text = f"🔍 Результаты поиска ({page + 1}/{total})\n\n"
        text += format_result_item(item, page + 1)
        
        keyboard = types.InlineKeyboardMarkup(row_width=3)
        buttons = []
        
        if page > 0:
            buttons.append(types.InlineKeyboardButton("⬅️", callback_data=f"page_prev_{page-1}"))
        else:
            buttons.append(types.InlineKeyboardButton("⬅️", callback_data="empty"))
        
        buttons.append(types.InlineKeyboardButton(f"{page+1}/{total}", callback_data="empty"))
        
        if page < total - 1:
            buttons.append(types.InlineKeyboardButton("➡️", callback_data=f"page_next_{page+1}"))
        else:
            buttons.append(types.InlineKeyboardButton("➡️", callback_data="empty"))
        
        keyboard.add(*buttons)
        
        dossier_btn = types.InlineKeyboardButton("📋 Показать досье", callback_data=f"dossier_{cache_key}")
        keyboard.add(dossier_btn)
        
        download_btn = types.InlineKeyboardButton("📥 Скачать все результаты", callback_data=f"download_{cache_key}")
        keyboard.add(download_btn)
        
        bot.edit_message_text(
            text,
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            reply_markup=keyboard,
            parse_mode="HTML"
        )
        
        bot.answer_callback_query(call.id)
        
    except Exception as e:
        print(f"Pagination error: {e}")
        bot.answer_callback_query(call.id, f"❌ Ошибка: {str(e)[:50]}")

@bot.callback_query_handler(func=lambda call: call.data == "empty")
def empty_callback(call):
    bot.answer_callback_query(call.id)

@bot.callback_query_handler(func=lambda call: call.data.startswith("dossier_"))
def show_dossier(call):
    try:
        cache_key = call.data.replace("dossier_", "")
        cached_data = search_cache.get(cache_key)
        
        if not cached_data:
            bot.answer_callback_query(call.id, "❌ Результаты не найдены")
            return
        
        results = cached_data.get("results", [])
        query = cached_data.get("query", "unknown")
        
        if not results:
            bot.answer_callback_query(call.id, "❌ Нет результатов")
            return
        
        dossier_text = create_dossier(results)
        dossier_text = f"📋 **Досье по запросу:** {query}\n\n" + dossier_text
        
        if len(dossier_text) > 4000:
            dossier_text = dossier_text[:4000] + "\n\n...(обрезано)"
        
        keyboard = types.InlineKeyboardMarkup(row_width=1)
        back_btn = types.InlineKeyboardButton("🔙 Назад к результатам", callback_data=f"back_{cache_key}")
        keyboard.add(back_btn)
        
        bot.edit_message_text(
            dossier_text,
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            reply_markup=keyboard,
            parse_mode="Markdown"
        )
        
        bot.answer_callback_query(call.id)
        
    except Exception as e:
        print(f"Dossier error: {e}")
        bot.answer_callback_query(call.id, f"❌ Ошибка: {str(e)[:50]}")

@bot.callback_query_handler(func=lambda call: call.data.startswith("back_"))
def back_to_results(call):
    try:
        cache_key = call.data.replace("back_", "")
        cached_data = search_cache.get(cache_key)
        
        if not cached_data:
            bot.answer_callback_query(call.id, "❌ Результаты не найдены")
            return
        
        results = cached_data.get("results", [])
        total = len(results)
        
        if not results:
            bot.answer_callback_query(call.id, "❌ Нет результатов")
            return
        
        page = 0
        item = results[page]
        text = f"🔍 Результаты поиска ({page + 1}/{total})\n\n"
        text += format_result_item(item, page + 1)
        
        keyboard = types.InlineKeyboardMarkup(row_width=3)
        buttons = []
        
        buttons.append(types.InlineKeyboardButton("⬅️", callback_data="empty"))
        buttons.append(types.InlineKeyboardButton(f"1/{total}", callback_data="empty"))
        
        if total > 1:
            buttons.append(types.InlineKeyboardButton("➡️", callback_data=f"page_next_1"))
        else:
            buttons.append(types.InlineKeyboardButton("➡️", callback_data="empty"))
        
        keyboard.add(*buttons)
        
        dossier_btn = types.InlineKeyboardButton("📋 Показать досье", callback_data=f"dossier_{cache_key}")
        keyboard.add(dossier_btn)
        
        download_btn = types.InlineKeyboardButton("📥 Скачать все результаты", callback_data=f"download_{cache_key}")
        keyboard.add(download_btn)
        
        bot.edit_message_text(
            text,
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            reply_markup=keyboard,
            parse_mode="HTML"
        )
        
        bot.answer_callback_query(call.id)
        
    except Exception as e:
        print(f"Back error: {e}")
        bot.answer_callback_query(call.id, f"❌ Ошибка: {str(e)[:50]}")

@bot.callback_query_handler(func=lambda call: call.data.startswith("download_"))
def download_results(call):
    try:
        cache_key = call.data.replace("download_", "")
        cached_data = search_cache.get(cache_key)
        
        if not cached_data:
            bot.answer_callback_query(call.id, "❌ Результаты не найдены")
            return
        
        results = cached_data.get("results", [])
        query = cached_data.get("query", "unknown")
        
        if not results:
            bot.answer_callback_query(call.id, "❌ Нет результатов")
            return
        
        import io
        file_content = json.dumps({
            "query": query,
            "total": len(results),
            "results": results
        }, ensure_ascii=False, indent=2)
        
        file_bytes = io.BytesIO(file_content.encode('utf-8'))
        file_bytes.name = f"search_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
        bot.send_document(
            call.message.chat.id,
            file_bytes,
            caption=f"📥 Результаты поиска: {query}\nВсего: {len(results)} записей"
        )
        bot.answer_callback_query(call.id, "✅ Файл отправлен!")
        
    except Exception as e:
        print(f"Download error: {e}")
        bot.answer_callback_query(call.id, f"❌ Ошибка: {str(e)[:50]}")

# ================== КОЛБЭК ДЛЯ КОПИРОВАНИЯ ПРОМОКОДА ==================
@bot.callback_query_handler(func=lambda call: call.data.startswith("copy_promo_"))
def copy_promo(call):
    try:
        promo_code = call.data.replace("copy_promo_", "")
        bot.answer_callback_query(call.id, f"✅ Промокод скопирован: {promo_code}")
        bot.send_message(
            call.message.chat.id,
            f"📋 Промокод для копирования:\n`{promo_code}`",
            parse_mode="Markdown"
        )
    except Exception as e:
        bot.answer_callback_query(call.id, f"❌ Ошибка: {str(e)[:50]}")

# ================== ПОИСК ==================
@bot.message_handler(func=lambda message: message.text == "🔍 Поиск")
def search(message):
    user = get_user_by_telegram_id(message.from_user.id)
    if not user or user.get('is_banned'):
        bot.send_message(message.chat.id, "❌ Доступ запрещен.")
        return
    bot.send_message(message.chat.id, "🔍 Выбери тип поиска:", reply_markup=search_keyboard())

@bot.message_handler(func=lambda message: message.text in ["📱 Телефон", "👤 ФИО", "👤 ФИО + Дата", "👤 ФИО + Город", "👤 Фамилия Имя", "👤 Фамилия Имя + Город", "✉️ Email", "🔢 ИНН", "🌐 IP", "👤 Никнейм", "🆔 Паспорт", "🚗 VIN", "🔗 VK", "🔍 Поиск (авто)"])
def search_type(message):
    text = message.text
    if text == "🔙 Назад в меню":
        menu(message)
        return
    
    types = {
        "📱 Телефон": "phone", "👤 ФИО": "fio",
        "👤 ФИО + Дата": "fio", "👤 ФИО + Город": "fio",
        "👤 Фамилия Имя": "fio", "👤 Фамилия Имя + Город": "fio",
        "✉️ Email": "email", "🔢 ИНН": "inn",
        "🌐 IP": "ip", "👤 Никнейм": "nick",
        "🆔 Паспорт": "passport", "🚗 VIN": "vin",
        "🔗 VK": "vk", "🔍 Поиск (авто)": "auto"
    }
    
    msg = bot.send_message(message.chat.id, "Введи запрос:", reply_markup=back_keyboard())
    bot.register_next_step_handler(msg, search_query, types[text])

def search_query(message, search_type):
    text = message.text
    if text == "🔙 Назад в меню":
        menu(message)
        return
    
    user = get_user_by_telegram_id(message.from_user.id)
    if not user or user.get('is_banned'):
        bot.send_message(message.chat.id, "❌ Доступ запрещен.")
        return
    
    if not deduct_request(message.from_user.id):
        bot.send_message(message.chat.id, "❌ Нет запросов или дневной лимит (10/день).")
        return
    
    query = text.strip()
    if not query:
        bot.send_message(message.chat.id, "❌ Введи запрос.")
        return
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO search_history (user_id, query, search_type) VALUES (?, ?, ?)",
                  (message.from_user.id, query, search_type))
    conn.commit()
    conn.close()
    
    bot.send_message(message.chat.id, "⏳ Поиск...")
    
    try:
        agg = Aggregator()
        result = agg.search_all(query, search_type)
        
        results = []
        if "reason" in result:
            if "results" in result["reason"]:
                results = result["reason"]["results"]
            elif "result" in result["reason"]:
                results = result["reason"]["result"]
        
        if not results:
            bot.send_message(message.chat.id, "❌ Ничего не найдено")
            return
        
        results = sort_results_by_info(results)
        total = len(results)
        
        cache_key = f"results_{message.chat.id}_{int(time.time())}"
        search_cache[cache_key] = {
            "results": results,
            "query": query,
            "timestamp": time.time()
        }
        
        for key in list(search_cache.keys()):
            if time.time() - search_cache[key].get("timestamp", 0) > 600:
                del search_cache[key]
        
        dossier_text = create_dossier(results)
        dossier_text = f"📋 **ДОСЬЕ**\n\n" + dossier_text
        
        if len(dossier_text) > 4000:
            dossier_text = dossier_text[:4000] + "\n\n...(обрезано)"
        
        keyboard = types.InlineKeyboardMarkup(row_width=2)
        results_btn = types.InlineKeyboardButton("🔍 Показать все результаты", callback_data=f"back_{cache_key}")
        download_btn = types.InlineKeyboardButton("📥 Скачать все результаты", callback_data=f"download_{cache_key}")
        keyboard.add(results_btn)
        keyboard.add(download_btn)
        
        bot.send_message(
            message.chat.id,
            dossier_text,
            reply_markup=keyboard,
            parse_mode="Markdown"
        )
        
        page = 0
        item = results[page]
        text_result = f"🔍 Результаты поиска ({page + 1}/{total})\n\n"
        text_result += format_result_item(item, page + 1)
        
        keyboard_result = types.InlineKeyboardMarkup(row_width=3)
        buttons = []
        
        buttons.append(types.InlineKeyboardButton("⬅️", callback_data="empty"))
        buttons.append(types.InlineKeyboardButton(f"1/{total}", callback_data="empty"))
        
        if total > 1:
            buttons.append(types.InlineKeyboardButton("➡️", callback_data=f"page_next_1"))
        else:
            buttons.append(types.InlineKeyboardButton("➡️", callback_data="empty"))
        
        keyboard_result.add(*buttons)
        
        dossier_btn = types.InlineKeyboardButton("📋 Показать досье", callback_data=f"dossier_{cache_key}")
        keyboard_result.add(dossier_btn)
        
        download_btn2 = types.InlineKeyboardButton("📥 Скачать все результаты", callback_data=f"download_{cache_key}")
        keyboard_result.add(download_btn2)
        
        sent_msg = bot.send_message(
            message.chat.id,
            text_result,
            reply_markup=keyboard_result,
            parse_mode="HTML"
        )
        
        msg_cache_key = f"results_{message.chat.id}_{sent_msg.message_id}"
        search_cache[msg_cache_key] = {
            "results": results,
            "query": query,
            "timestamp": time.time()
        }
        
        if cache_key != msg_cache_key and cache_key in search_cache:
            del search_cache[cache_key]
        
        user = get_user_by_telegram_id(message.from_user.id)
        if user:
            bot.send_message(
                message.chat.id,
                f"📊 Осталось запросов: {user.get('requests_balance', 0)}",
                reply_markup=back_keyboard()
            )
        
    except Exception as e:
        bot.send_message(message.chat.id, f"❌ Ошибка: {str(e)}")
        print(f"Search error: {e}")

# ================== АДМИН: СОЗДАНИЕ ПРОМОКОДА ==================
@bot.message_handler(func=lambda message: message.text == "🎟 Создать промокод")
def admin_create_promo(message):
    user = get_user_by_telegram_id(message.from_user.id)
    if not (user and (user.get('is_admin') or user.get('is_owner'))):
        return
    msg = bot.send_message(message.chat.id, "🎟 Введите название промокода:", reply_markup=back_keyboard())
    bot.register_next_step_handler(msg, admin_promo_code)

def admin_promo_code(message):
    text = message.text
    if text == "🔙 Назад в меню":
        menu(message)
        return
    if not text or len(text) > 20:
        bot.send_message(message.chat.id, "❌ 1-20 символов")
        return
    promo_code = text.strip().upper()
    msg = bot.send_message(message.chat.id, "🎟 Введите количество запросов:")
    bot.register_next_step_handler(msg, admin_promo_amount, promo_code)

def admin_promo_amount(message, promo_code):
    text = message.text
    if text == "🔙 Назад в меню":
        menu(message)
        return
    try:
        amount = int(text)
        if amount <= 0:
            bot.send_message(message.chat.id, "❌ >0")
            return
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO promocodes (code, requests_amount, created_by) VALUES (?, ?, ?)",
                      (promo_code, amount, message.from_user.id))
        conn.commit()
        conn.close()
        
        keyboard = types.InlineKeyboardMarkup(row_width=1)
        copy_btn = types.InlineKeyboardButton("📋 Копировать промокод", callback_data=f"copy_promo_{promo_code}")
        keyboard.add(copy_btn)
        
        bot.send_message(
            message.chat.id,
            f"✅ Промокод создан!\n\n"
            f"🎟 Код: `{promo_code}`\n"
            f"➕ {amount} запросов\n\n"
            f"Нажми кнопку ниже, чтобы скопировать код:",
            reply_markup=keyboard,
            parse_mode="Markdown"
        )
    except:
        bot.send_message(message.chat.id, "❌ Ошибка")

# ================== ОСТАЛЬНЫЕ ХЕНДЛЕРЫ ==================
@bot.message_handler(commands=['start'])
def start(message):
    user = message.from_user
    db_user = get_or_create_user(user.id, user.username, user.first_name, user.last_name)
    
    if message.text and "ref_" in message.text:
        ref_code = message.text.split("ref_")[1]
        conn = get_db()
        cursor = conn.cursor()
        referrer = cursor.execute("SELECT * FROM users WHERE referral_code = ?", (ref_code,)).fetchone()
        if referrer and referrer['telegram_id'] != user.id:
            if not db_user.get('referred_by'):
                cursor.execute("UPDATE users SET referred_by = ?, requests_balance = requests_balance + 1 WHERE telegram_id = ?",
                              (referrer['telegram_id'], user.id))
                cursor.execute("UPDATE users SET referral_count = referral_count + 1, requests_balance = requests_balance + 1 WHERE telegram_id = ?",
                              (referrer['telegram_id'],))
                conn.commit()
                bot.send_message(message.chat.id, "✅ +1 запрос вам и рефереру!")
        conn.close()
    
    if os.path.exists(BANNER_PATH):
        with open(BANNER_PATH, 'rb') as f:
            markup = types.ReplyKeyboardMarkup(row_width=1, resize_keyboard=True)
            markup.add(types.KeyboardButton("📋 Меню"))
            bot.send_photo(message.chat.id, f, 
                caption="👋 Добро пожаловать!\nНажми '📋 Меню'",
                reply_markup=markup)
    else:
        markup = types.ReplyKeyboardMarkup(row_width=1, resize_keyboard=True)
        markup.add(types.KeyboardButton("📋 Меню"))
        bot.send_message(message.chat.id, "👋 Добро пожаловать!\nНажми '📋 Меню'",
            reply_markup=markup)

@bot.message_handler(func=lambda message: message.text == "📋 Меню")
def menu(message):
    user = get_user_by_telegram_id(message.from_user.id)
    if not user:
        bot.send_message(message.chat.id, "❌ Ошибка")
        return
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE telegram_id = ?", (message.from_user.id,))
    db_user = cursor.fetchone()
    if db_user:
        db_user = dict(db_user)
        last_date_str = db_user.get('last_request_date')
        if last_date_str:
            try:
                last_date = datetime.strptime(last_date_str, '%Y-%m-%d %H:%M:%S.%f').date()
            except ValueError:
                try:
                    last_date = datetime.strptime(last_date_str, '%Y-%m-%d %H:%M:%S').date()
                except:
                    last_date = datetime.now().date()
        else:
            last_date = datetime.now().date()
        
        if last_date != datetime.now().date():
            cursor.execute("UPDATE users SET requests_balance = 10, daily_requests = 0, last_request_date = CURRENT_TIMESTAMP WHERE telegram_id = ?",
                          (message.from_user.id,))
            conn.commit()
            user = get_user_by_telegram_id(message.from_user.id)
    conn.close()
    
    is_admin = user.get('is_admin', 0) or user.get('is_owner', 0)
    bot.send_message(message.chat.id,
        f"📋 Главное меню\n\n"
        f"👤 {user.get('first_name', 'Пользователь')}\n"
        f"📊 Запросов: {user.get('requests_balance', 0)}\n"
        f"📈 Всего: {user.get('requests_total', 0)}",
        reply_markup=main_keyboard(is_admin))

@bot.message_handler(func=lambda message: message.text == "👤 Профиль")
def profile(message):
    user = get_user_by_telegram_id(message.from_user.id)
    if not user:
        bot.send_message(message.chat.id, "❌ Ошибка")
        return
    role = "👑 Владелец" if user.get('is_owner') else "⚙️ Админ" if user.get('is_admin') else "👤 Пользователь"
    bot.send_message(message.chat.id,
        f"📊 Профиль\n"
        f"🆔 ID: {user.get('telegram_id')}\n"
        f"👤 Имя: {user.get('first_name', 'N/A')}\n"
        f"👑 Статус: {role}\n"
        f"📊 Запросов всего: {user.get('requests_total', 0)}\n"
        f"📈 Осталось: {user.get('requests_balance', 0)}\n"
        f"🎁 Рефералов: {user.get('referral_count', 0)}")

@bot.message_handler(func=lambda message: message.text == "🎁 Рефералы")
def referrals(message):
    user = get_user_by_telegram_id(message.from_user.id)
    if not user:
        return
    bot_username = bot.get_me().username
    bot.send_message(message.chat.id,
        f"🎁 Рефералы\n"
        f"Твоих: {user.get('referral_count', 0)}\n"
        f"Ссылка: t.me/{bot_username}?start=ref_{user.get('referral_code', '')}")

@bot.message_handler(func=lambda message: message.text == "🎟 Промокод")
def promo(message):
    msg = bot.send_message(message.chat.id, "🎟 Введите промокод:", reply_markup=back_keyboard())
    bot.register_next_step_handler(msg, promo_process)

def promo_process(message):
    text = message.text
    if text == "🔙 Назад в меню":
        menu(message)
        return
    
    code = text.strip().upper()
    conn = get_db()
    cursor = conn.cursor()
    promo = cursor.execute("SELECT * FROM promocodes WHERE code = ? AND is_active = 1", (code,)).fetchone()
    if not promo:
        bot.send_message(message.chat.id, "❌ Не найден")
        conn.close()
        return
    used = cursor.execute("SELECT * FROM promo_usage WHERE user_id = ? AND promo_id = ?", (message.from_user.id, promo['id'])).fetchone()
    if used:
        bot.send_message(message.chat.id, "❌ Уже использован")
        conn.close()
        return
    if promo['used_count'] >= promo['max_uses']:
        bot.send_message(message.chat.id, "❌ Исчерпан")
        conn.close()
        return
    cursor.execute("INSERT INTO promo_usage (user_id, promo_id) VALUES (?, ?)", (message.from_user.id, promo['id']))
    cursor.execute("UPDATE users SET requests_balance = requests_balance + ? WHERE telegram_id = ?", (promo['requests_amount'], message.from_user.id))
    cursor.execute("UPDATE promocodes SET used_count = used_count + 1 WHERE id = ?", (promo['id'],))
    conn.commit()
    conn.close()
    bot.send_message(message.chat.id, f"✅ +{promo['requests_amount']} запросов")

@bot.message_handler(func=lambda message: message.text == "💰 Прайс")
def prices(message):
    bot.send_message(message.chat.id,
        "💎 Цены:\n"
        "20 → 15★\n50 → 30★\n65 → 40★\n80 → 50★\n"
        "120 → 85★\n250 → 150★\n∞ → 350★\n"
        "📌 Для покупки: @kira_hacker333")

@bot.message_handler(func=lambda message: message.text == "⚙️ Админ панель")
def admin_panel(message):
    user = get_user_by_telegram_id(message.from_user.id)
    if not (user and (user.get('is_admin') or user.get('is_owner'))):
        bot.send_message(message.chat.id, "❌ Нет прав")
        return
    bot.send_message(message.chat.id, "⚙️ Админ панель:", reply_markup=admin_keyboard())

@bot.message_handler(func=lambda message: message.text == "📥 Выдать запросы")
def admin_give(message):
    user = get_user_by_telegram_id(message.from_user.id)
    if not (user and (user.get('is_admin') or user.get('is_owner'))):
        return
    msg = bot.send_message(message.chat.id, "📥 Введите ID пользователя:", reply_markup=back_keyboard())
    bot.register_next_step_handler(msg, admin_user_id, "give")

@bot.message_handler(func=lambda message: message.text == "📤 Забрать запросы")
def admin_take(message):
    user = get_user_by_telegram_id(message.from_user.id)
    if not (user and (user.get('is_admin') or user.get('is_owner'))):
        return
    msg = bot.send_message(message.chat.id, "📤 Введите ID пользователя:", reply_markup=back_keyboard())
    bot.register_next_step_handler(msg, admin_user_id, "take")

def admin_user_id(message, action):
    text = message.text
    if text == "🔙 Назад в меню":
        menu(message)
        return
    try:
        user_id = int(text)
        target = get_user_by_telegram_id(user_id)
        if not target:
            bot.send_message(message.chat.id, "❌ Не найден")
            return
        msg = bot.send_message(message.chat.id, "Введите количество:")
        bot.register_next_step_handler(msg, admin_amount, user_id, action)
    except:
        bot.send_message(message.chat.id, "❌ Введите ID")

def admin_amount(message, target_id, action):
    text = message.text
    if text == "🔙 Назад в меню":
        menu(message)
        return
    try:
        amount = int(text)
        if amount <= 0:
            bot.send_message(message.chat.id, "❌ >0")
            return
        conn = get_db()
        cursor = conn.cursor()
        if action == "give":
            cursor.execute("UPDATE users SET requests_balance = requests_balance + ? WHERE telegram_id = ?", (amount, target_id))
            conn.commit()
            bot.send_message(message.chat.id, f"✅ +{amount} запросов пользователю {target_id}")
        else:
            cursor.execute("SELECT requests_balance FROM users WHERE telegram_id = ?", (target_id,))
            balance = cursor.fetchone()
            if balance and balance['requests_balance'] >= amount:
                cursor.execute("UPDATE users SET requests_balance = requests_balance - ? WHERE telegram_id = ?", (amount, target_id))
                conn.commit()
                bot.send_message(message.chat.id, f"✅ -{amount} запросов у {target_id}")
            else:
                bot.send_message(message.chat.id, "❌ Недостаточно запросов")
        conn.close()
    except:
        bot.send_message(message.chat.id, "❌ Введите число")

@bot.message_handler(func=lambda message: message.text == "👑 Выдать админа")
def admin_give_admin(message):
    user = get_user_by_telegram_id(message.from_user.id)
    if not (user and user.get('is_owner')):
        bot.send_message(message.chat.id, "❌ Только владелец может выдавать админа")
        return
    msg = bot.send_message(message.chat.id, "👑 Введите ID пользователя:", reply_markup=back_keyboard())
    bot.register_next_step_handler(msg, admin_give_admin_process)

def admin_give_admin_process(message):
    text = message.text
    if text == "🔙 Назад в меню":
        menu(message)
        return
    try:
        user_id = int(text)
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET is_admin = 1 WHERE telegram_id = ?", (user_id,))
        conn.commit()
        conn.close()
        bot.send_message(message.chat.id, f"✅ Админ выдан {user_id}")
    except:
        bot.send_message(message.chat.id, "❌ Ошибка")

@bot.message_handler(func=lambda message: message.text == "🚫 Забанить")
def admin_ban(message):
    user = get_user_by_telegram_id(message.from_user.id)
    if not (user and (user.get('is_admin') or user.get('is_owner'))):
        return
    msg = bot.send_message(message.chat.id, "🚫 Введите ID пользователя:", reply_markup=back_keyboard())
    bot.register_next_step_handler(msg, admin_ban_process)

def admin_ban_process(message):
    text = message.text
    if text == "🔙 Назад в меню":
        menu(message)
        return
    try:
        user_id = int(text)
        conn = get_db()
        cursor = conn.cursor()
        target = cursor.execute("SELECT * FROM users WHERE telegram_id = ?", (user_id,)).fetchone()
        if not target:
            bot.send_message(message.chat.id, "❌ Не найден")
            conn.close()
            return
        if target['is_owner']:
            bot.send_message(message.chat.id, "❌ Нельзя забанить владельца")
            conn.close()
            return
        new_status = 0 if target['is_banned'] else 1
        cursor.execute("UPDATE users SET is_banned = ? WHERE telegram_id = ?", (new_status, user_id))
        conn.commit()
        conn.close()
        bot.send_message(message.chat.id, f"✅ {'Забанен' if new_status else 'Разбанен'}")
    except:
        bot.send_message(message.chat.id, "❌ Ошибка")

@bot.message_handler(func=lambda message: message.text == "📢 Рассылка")
def admin_mail(message):
    user = get_user_by_telegram_id(message.from_user.id)
    if not (user and (user.get('is_admin') or user.get('is_owner'))):
        return
    msg = bot.send_message(message.chat.id, "📢 Введите текст рассылки:", reply_markup=back_keyboard())
    bot.register_next_step_handler(msg, admin_mail_process)

def admin_mail_process(message):
    text = message.text
    if text == "🔙 Назад в меню":
        menu(message)
        return
    conn = get_db()
    cursor = conn.cursor()
    users = cursor.execute("SELECT telegram_id FROM users WHERE is_banned = 0").fetchall()
    conn.close()
    
    if not users:
        bot.send_message(message.chat.id, "❌ Нет активных пользователей")
        return
    
    bot.send_message(message.chat.id, f"📢 Рассылка {len(users)} пользователям...")
    sent = 0
    failed = 0
    
    for user in users:
        try:
            bot.send_message(user['telegram_id'], f"📢 Рассылка:\n\n{text}")
            sent += 1
            time.sleep(0.05)
        except:
            failed += 1
    
    bot.send_message(message.chat.id, f"✅ Отправлено: {sent}\n❌ Не доставлено: {failed}")

@bot.message_handler(func=lambda message: message.text == "📋 Все пользователи")
def admin_all_users(message):
    user = get_user_by_telegram_id(message.from_user.id)
    if not (user and (user.get('is_admin') or user.get('is_owner'))):
        return
    conn = get_db()
    cursor = conn.cursor()
    total = cursor.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    banned = cursor.execute("SELECT COUNT(*) FROM users WHERE is_banned = 1").fetchone()[0]
    admins = cursor.execute("SELECT COUNT(*) FROM users WHERE is_admin = 1").fetchone()[0]
    owners = cursor.execute("SELECT COUNT(*) FROM users WHERE is_owner = 1").fetchone()[0]
    conn.close()
    bot.send_message(message.chat.id, 
        f"📊 Статистика пользователей:\n\n"
        f"👤 Всего: {total}\n"
        f"🚫 Забанено: {banned}\n"
        f"⚙️ Админов: {admins}\n"
        f"👑 Владельцев: {owners}\n"
        f"✅ Активных: {total - banned}")

@bot.message_handler(func=lambda message: message.text == "🔍 Запросы пользователя")
def admin_user_requests(message):
    user = get_user_by_telegram_id(message.from_user.id)
    if not (user and (user.get('is_admin') or user.get('is_owner'))):
        return
    msg = bot.send_message(message.chat.id, "🔍 Введите ID пользователя:", reply_markup=back_keyboard())
    bot.register_next_step_handler(msg, admin_user_requests_process)

def admin_user_requests_process(message):
    text = message.text
    if text == "🔙 Назад в меню":
        menu(message)
        return
    try:
        user_id = int(text)
        conn = get_db()
        cursor = conn.cursor()
        history = cursor.execute("SELECT * FROM search_history WHERE user_id = ? ORDER BY timestamp DESC LIMIT 10", (user_id,)).fetchall()
        conn.close()
        if not history:
            bot.send_message(message.chat.id, f"📋 У пользователя {user_id} нет запросов")
        else:
            response = f"📋 Последние запросы {user_id}:\n\n"
            for h in history:
                response += f"🔹 {h['query']} [{h['search_type']}] — {h['timestamp']}\n"
            bot.send_message(message.chat.id, response[:4000])
    except:
        bot.send_message(message.chat.id, "❌ Введите корректный ID")

@bot.message_handler(func=lambda message: message.text == "👤 Профиль пользователя")
def admin_user_profile(message):
    user = get_user_by_telegram_id(message.from_user.id)
    if not (user and (user.get('is_admin') or user.get('is_owner'))):
        return
    msg = bot.send_message(message.chat.id, "👤 Введите ID пользователя:", reply_markup=back_keyboard())
    bot.register_next_step_handler(msg, admin_user_profile_process)

def admin_user_profile_process(message):
    text = message.text
    if text == "🔙 Назад в меню":
        menu(message)
        return
    try:
        user_id = int(text)
        target = get_user_by_telegram_id(user_id)
        if not target:
            bot.send_message(message.chat.id, "❌ Пользователь не найден")
            return
        role = "👑 Владелец" if target.get('is_owner') else "⚙️ Админ" if target.get('is_admin') else "👤 Пользователь"
        bot.send_message(message.chat.id,
            f"👤 Профиль пользователя {user_id}\n\n"
            f"🆔 ID: {target.get('telegram_id')}\n"
            f"👤 Имя: {target.get('first_name', 'N/A')}\n"
            f"🔗 Username: @{target.get('username', 'N/A')}\n"
            f"👑 Статус: {role}\n"
            f"🚫 Бан: {'Да' if target.get('is_banned') else 'Нет'}\n"
            f"📊 Запросов всего: {target.get('requests_total', 0)}\n"
            f"📈 Осталось: {target.get('requests_balance', 0)}\n"
            f"🎁 Рефералов: {target.get('referral_count', 0)}\n"
            f"📅 Регистрация: {target.get('registered_at', 'N/A')}")
    except:
        bot.send_message(message.chat.id, "❌ Введите корректный ID")

@bot.message_handler(func=lambda message: message.text == "📊 Статистика")
def admin_stats(message):
    user = get_user_by_telegram_id(message.from_user.id)
    if not (user and (user.get('is_admin') or user.get('is_owner'))):
        return
    conn = get_db()
    cursor = conn.cursor()
    total_users = cursor.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    total_searches = cursor.execute("SELECT COUNT(*) FROM search_history").fetchone()[0]
    total_requests = cursor.execute("SELECT SUM(requests_total) FROM users").fetchone()[0] or 0
    top_users = cursor.execute("SELECT * FROM users ORDER BY requests_total DESC LIMIT 5").fetchall()
    conn.close()
    
    response = f"📊 Статистика бота:\n\n"
    response += f"👤 Пользователей: {total_users}\n"
    response += f"🔍 Всего поисков: {total_searches}\n"
    response += f"📈 Всего запросов: {total_requests}\n\n"
    response += f"🏆 Топ пользователей:\n"
    
    for i, u in enumerate(top_users, 1):
        name = f"@{u['username']}" if u['username'] else f"ID:{u['telegram_id']}"
        response += f"{i}. {name} — {u['requests_total']} запросов\n"
    
    bot.send_message(message.chat.id, response[:4000])

@bot.message_handler(func=lambda message: message.text == "🔙 Назад в меню")
def back_to_menu(message):
    menu(message)

@bot.message_handler(func=lambda message: True)
def unknown(message):
    if message.text and message.text.startswith('/'):
        return
    bot.send_message(message.chat.id, "❌ Используй кнопки меню")

# ================== ЗАПУСК ==================
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    init_db()
    
    print("🔄 Останавливаем старые экземпляры бота...")
    try:
        bot.remove_webhook()
        time.sleep(1)
    except:
        pass
    
    print("✅ Бот запущен!")
    print(f"👑 Владелец: {OWNER_ID}")
    print(f"👥 Админы: {ADMIN_IDS}")
    print("📌 API:")
    print("  - Reason: https://docs.maybebot.icu/v1/search")
    print("  - IPGeo: https://ipgeo.ru/api")
    print("  - Shodan: https://developer.shodan.io/api")
    print("  - Hunter: https://hunter.io/api")
    print("  - SMSC: https://smsc.ru/api")
    
    try:
        bot.infinity_polling(timeout=60, long_polling_timeout=60)
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        print("🔄 Перезапуск через 5 секунд...")
        time.sleep(5)
        bot.infinity_polling(timeout=60, long_polling_timeout=60)