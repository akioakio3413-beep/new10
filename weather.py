import requests
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from geopy.geocoders import Nominatim
import math

# 気象庁の観測所XMLデータURL
STATION_LIST_URL = "https://www.jma.go.jp/bosai/common/const/point/municipality.xml"

def haversine(lat1, lon1, lat2, lon2):
    # 緯度経度距離計算（km）
    R = 6371
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1))*math.cos(math.radians(lat2))*math.sin(dlon/2)**2
    c = 2*math.asin(math.sqrt(a))
    return R*c

def get_nearest_station(city_name):
    geolocator = Nominatim(user_agent="weather_bot")
    location = geolocator.geocode(city_name + ", Japan")
    if not location:
        return None, None
    lat, lon = location.latitude, location.longitude

    res = requests.get(STATION_LIST_URL)
    if res.status_code != 200:
        return None, None
    root = ET.fromstring(res.content)
    min_dist = 99999
    station_code = None
    for point in root.findall("point"):
        code = point.findtext("code")
        plat = float(point.findtext("lat"))
        plon = float(point.findtext("lon"))
        dist = haversine(lat, lon, plat, plon)
        if dist < min_dist:
            min_dist = dist
            station_code = code
    return station_code, location.address

def get_weather(city_name):
    station_code, address = get_nearest_station(city_name)
    if not station_code:
        return f"{city_name} の位置情報・観測所が見つかりませんでした。"

    url = f"https://www.jma.go.jp/bosai/forecast/data/forecast/{station_code}.xml"
    res = requests.get(url)
    if res.status_code != 200:
        return f"天気情報の取得に失敗しました。ステータスコード: {res.status_code}"

    root = ET.fromstring(res.content)

    # 今日と明日の1時間ごとの気温
    temps = {}
    pops = {}

    today = datetime.now()
    tomorrow = today + timedelta(days=1)
    for time in root.findall(".//time"):
        dt_str = time.findtext("datetime")
        dt = datetime.strptime(dt_str, "%Y-%m-%dT%H:%M:%S%z")
        dt_local = dt.astimezone()
        if dt_local.date() not in [today.date(), tomorrow.date()]:
            continue

        hour = dt_local.hour
        temp = time.findtext("temperature")
        pop = time.findtext("precipitation")  # 1時間降水確率
        if dt_local.date() not in temps:
            temps[dt_local.date()] = []
            pops[dt_local.date()] = []
        if temp:
            temps[dt_local.date()].append(float(temp))
        if pop:
            pops[dt_local.date()].append(float(pop))

    msg = f"{address} の天気情報:\n"
    for date in [today.date(), tomorrow.date()]:
        if date not in temps or not temps[date]:
            continue
        t_max = max(temps[date])
        t_min = min(temps[date])
        msg += f"{'今日' if date == today.date() else '明日'}の最高気温: {t_max}°C, 最低気温: {t_min}°C\n"
        msg += "3時間ごとの降水確率:\n"
        for i in range(0, len(pops[date]), 3):
            msg += f"{i}時: {pops[date][i]:.0f}%\n"
    return msg
