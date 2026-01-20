import asyncio
import os
from datetime import datetime, timedelta
from dotenv import load_dotenv
from gigachat import GigaChat
import requests
from telethon import TelegramClient
from telethon.errors import ChatIdInvalidError

# Загружаем настройки из файла .env
load_dotenv()
# нужно:
#
# # Ключ авторизации GigaChat
# GIGACHAT_CREDENTIALS=
# # Ключ OpenWeatherMap API
# OPENWEATHER_API_KEY=
# # Город для прогноза погоды (по умолчанию Москва)
# FORECAST_CITY=Москва
# # Отключение проверки SSL
# GIGACHAT_VERIFY_SSL_CERTS=false
# # Данные от Telegram API
# TELEGRAM_API_ID=
# TELEGRAM_API_HASH=
# TELEGRAM_CHAT_ID=
# TELEGRAM_THREAD=
# SEND_TIME=16:20
# 
# Примеры стиля для GigaChat
STYLE_EXAMPLES = """
Здравия! В пятницу условия погодные окажутся неоднородными – первую половину дня определит ложбина (вытянутая область низкого давления), потому будет дождливо и прохладно. А вот во второй половине она отойдет от нас на достаточное расстояние и к нам выбьется зона высокого давления, которая осушит сырое небо.
В начале суток температура воздуха составит четверик (+4°С), к полудню она достигнет четверика с парой целковым (+7°С). Максимальные значения придутся на 16-18 часов – осьмерик целковый (+9°С). В ночное время показания упадут на пару с целковым (+6°С). Как и вчера, ветер не создаст хлопот, потому условия создадутся очень комфортные. Всем хорошего дня!

Доброго времени суток! В четверг сохранятся условия циклонические, так что ожидается прохладная, пасмурная и дождливая погода. 
В 7-9 часов столбики будут в районе отметки пары с целковым (+3°С), в 12 часов температура достигнет пика – четверик с парой (+6°С) и будет оставаться на данном уровне да самого вечера, лишь после 20 часов опустившись до четверика с целковым (+5°С). Вновь пройдут дожди из слоистообразной облачности, насланной на нас ящерами, зато что хорошо, так это отсутствие серьезного потока воздуха.
В скором времени ситуация на погодном фронте нормализуется, так что не унывайте!

Здравия! В пятницу станет ещё теплее, вновь почувствуется присутствие весны. Пока Москва находится между вихрями, но скоро из Скандинавии придет очередной антициклон, вновь охладив пыл текущей весны, благо совсем ненадолго.
В начале дня температура воздуха составит пару (+2°С), в течения дня она будет планомерно расти, достигнув осьмерика (+8°С) в 17 часов. Однако с заходом солнца она быстро помчит вниз, упав до пары с целковым (+3°С) к полуночи. Скорость ветра останется на высоком уровне, на небе появится больше облачности. 
Учитывайте, что зима ещё может вернуться, но, тем не менее, продолжайте наслаждаться прекрасной весенней погодой!
"""

def get_raw_forecast(api_key: str, city: str = "Москва") -> str:
    """Получает сырые данные прогноза на завтра из OpenWeather."""
    geo_url = "https://api.openweathermap.org/geo/1.0/direct"
    geo_params = {'q': city, 'limit': 1, 'appid': api_key}
    
    try:
        geo_response = requests.get(geo_url, params=geo_params)
        geo_response.raise_for_status()
        geo_data = geo_response.json()
        
        if not geo_data:
            return f"Не могу найти город '{city}' в базе."
        
        lat, lon = geo_data[0]['lat'], geo_data[0]['lon']
    except Exception as e:
        return f"Не удалось получить координаты: {e}"

    forecast_url = "https://api.openweathermap.org/data/2.5/forecast"
    forecast_params = {
        'lat': lat, 
        'lon': lon, 
        'units': 'metric', 
        'lang': 'ru', 
        'appid': api_key
    }
    
    try:
        forecast_response = requests.get(forecast_url, params=forecast_params)
        forecast_response.raise_for_status()
        forecast_data = forecast_response.json()
    except Exception as e:
        return f"Не удалось получить прогноз: {e}"

    today = datetime.now().date()
    tomorrow = today + timedelta(days=1)
    
    tomorrow_data = [
        e for e in forecast_data.get('list', [])
        if datetime.fromtimestamp(e['dt']).date() == tomorrow
    ]

    if not tomorrow_data:
        return "Нет данных на завтра."

    result = [f"Прогноз для {city} на {tomorrow.strftime('%d.%m.%Y')}:\n"]
    
    for entry in tomorrow_data:
        time = datetime.fromtimestamp(entry['dt']).strftime('%H:%M')
        main_data = entry['main']
        weather = entry['weather'][0]
        
        result.append(f"Время: {time}")
        result.append(f"  Температура: {main_data['temp']}°C")
        result.append(f"  Ощущается как: {main_data['feels_like']}°C")
        result.append(f"  Погода: {weather['description'].capitalize()}")
        result.append(f"  Влажность: {main_data['humidity']}%")
        result.append(f"  Давление: {main_data['pressure']} гПа")
        result.append(f"  Скорость ветра: {entry['wind']['speed']} м/с")
        result.append("  ---")
    
    return "\n".join(result)

def generate_styled_forecast(weather_data: str, style_examples: str) -> str:
    """Превращает скучные данные в интересный прогноз в древнерусском стиле."""
    prompt = f"""Ты — автор ярких, образных прогнозов погоды в стиле метеоролога-древнего руса.
    Используй древнюю систему руссов с её особыми терминами.
    
    Примеры стиля, на которые нужно ориентироваться:
    {style_examples}

    Исходные данные прогноза на завтра:
    {weather_data}

    Твоя задача:
    1. Сохрани все фактические данные (температуры утром, днём и вечером, осадки, ветер, влажность)
    2. Перескажи их в художественном стиле, используя метафоры и образы из примеров выше
    3. Обязательно укажи конкретные температуры в древнерусской системе счисления
    4. Длина: 5-7 предложений
    5. Начни с упоминания, что это прогноз на завтра
    6. Закончи кратким выводом или пожеланием

    Стилизованный прогноз:"""
    
    try:
        with GigaChat(
            credentials=os.getenv("GIGACHAT_CREDENTIALS"),
            verify_ssl_certs=os.getenv("GIGACHAT_VERIFY_SSL_CERTS", "false").lower() == "true",
            model="GigaChat",
            temperature=0.8,
            max_tokens=500
        ) as giga:
            response = giga.chat(prompt)
            return response.choices[0].message.content
    except Exception as e:
        return f"Ошибка генерации: {str(e)}"

# ========== НАСТРОЙКИ ТЕЛЕГРАМ ==========
API_ID = int(os.getenv("TELEGRAM_API_ID", 0))
API_HASH = os.getenv("TELEGRAM_API_HASH", "")
CHAT_ID = int(os.getenv("TELEGRAM_CHAT_ID", "me"))
SEND_TIME = os.getenv("SEND_TIME", "14:00")

# Подключаемся к Telegram
client = TelegramClient('weather_session', API_ID, API_HASH)

async def send_forecast():
    """Основная функция: получает, стилизует и отправляет прогноз."""
    print(f"[{datetime.now().strftime('%H:%M:%S')}] Запуск задачи отправки прогноза...")
    
    # 1. Получаем данные о погоде
    openweather_key = os.getenv("OPENWEATHER_API_KEY")
    if not openweather_key:
        error_msg = "Ошибка: OPENWEATHER_API_KEY не найден в .env"
        print(error_msg)
        await client.send_message(CHAT_ID, error_msg)
        return
    
    city = os.getenv("FORECAST_CITY", "Москва")
    
    # Используем asyncio.to_thread для работы с синхронными функциями
    weather_data = await asyncio.to_thread(get_raw_forecast, openweather_key, city)
    
    if weather_data.startswith("Не могу") or "Нет данных" in weather_data:
        error_msg = f"Не удалось получить прогноз: {weather_data}"
        print(error_msg)
        await client.send_message(CHAT_ID, error_msg)
        return

    # 2. Стилизуем прогноз
    styled_forecast = await asyncio.to_thread(generate_styled_forecast, weather_data, STYLE_EXAMPLES)
    
    print(styled_forecast)
    
    if styled_forecast.startswith("Ошибка"):
        error_msg = f"Не удалось стилизовать прогноз: {styled_forecast}"
        print(error_msg)
        await client.send_message(CHAT_ID, error_msg)
        return

    # 3. Отправляем сообщение
    try:
        thread_id = int(os.getenv("TELEGRAM_THREAD", 1))
        await client.send_message(entity=CHAT_ID, message=styled_forecast, reply_to=thread_id)
        print(f"[{datetime.now().strftime('%H:%M:%S')}] Прогноз успешно отправлен в чат {CHAT_ID}.")
    except ChatIdInvalidError:
        print(f"Ошибка: Неверный CHAT_ID. Убедитесь, что чат существует.")
    except Exception as e:
        print(f"Ошибка при отправке: {e}")

async def check_and_send_forecast():
    """
    Проверяет, наступило ли время отправки.
    """
    current_time = datetime.now().strftime("%H:%M")
    target_time = SEND_TIME

    if current_time == target_time:
        print(f"[{current_time}] Время отправки! Формирую прогноз...")
        await send_forecast()
        # Ждём 61 секунду, чтобы не отправить дважды в ту же минуту
        await asyncio.sleep(61)
    else:
        # Проверяем каждые 40 секунд
        await asyncio.sleep(40)

async def main():
    """Главная функция, которая запускает весь процесс."""
    await client.start()
    print(f"Клиент запущен. Ожидание отправки прогноза ежедневно в {SEND_TIME}...")
    print("Для выхода нажмите Ctrl+C\n")

    # Бесконечный цикл проверки времени
    try:
        while True:
            await check_and_send_forecast()
    except KeyboardInterrupt:
        print("\nРабота бота остановлена пользователем.")
    except asyncio.CancelledError:
        print("\nРабота планировщика остановлена.")
    finally:
        await client.disconnect()

if __name__ == "__main__":
    # Запускаем бота
    with client:
        client.loop.run_until_complete(main())