"""Thời tiết thật ở thành phố trong Cài đặt (WEATHER_CITY), lấy từ Open-Meteo: miễn phí, không cần tài khoản / key.
Chỉ gửi tên thành phố (tìm toạ độ, nhớ lại sau lần đầu) rồi toạ độ đó; không gửi gì khác."""
import httpx

_places = {}  # tên thành phố -> (vĩ độ, kinh độ, tên đầy đủ)


def kind_of(code, temp, hot=33, cold=15, prev=None, margin=1):
    """Mã thời tiết WMO + nhiệt độ (°C) -> "rain" / "snow" / "hot" / "cold" / None (bình thường).
    prev: loại lần trước. Đã lạnh thì phải ấm hơn cold + margin mới thôi (đã nóng thì mát hơn hot - margin), kẻo nhiệt độ
    lên xuống quanh mốc làm nhân vật đổi dáng qua lại liên tục."""
    if code is None:
        return None
    if 51 <= code <= 67 or 80 <= code <= 82 or code >= 95:  # mưa phùn, mưa, mưa rào, dông
        return "rain"
    if 71 <= code <= 77 or code in (85, 86):
        return "snow"
    if temp is not None and temp >= hot - (margin if prev == "hot" else 0):
        return "hot"
    if temp is not None and temp <= cold + (margin if prev == "cold" else 0):
        return "cold"
    return None


def fetch(city, timeout=10):
    """-> (mã thời tiết, nhiệt độ °C, tên chỗ) lúc này, hoặc None nếu không tìm ra thành phố / mất mạng."""
    try:
        with httpx.Client(timeout=timeout) as http:
            if city not in _places:
                r = http.get("https://geocoding-api.open-meteo.com/v1/search",
                             params={"name": city, "count": 1, "language": "vi"}).json()
                hit = (r.get("results") or [None])[0]
                if not hit:
                    return None
                _places[city] = (hit["latitude"], hit["longitude"], hit["name"])
            lat, lon, name = _places[city]
            cur = http.get("https://api.open-meteo.com/v1/forecast", params={
                "latitude": lat, "longitude": lon, "current": "temperature_2m,weather_code"}).json()["current"]
            return cur["weather_code"], cur["temperature_2m"], name
    except (httpx.HTTPError, ValueError, KeyError):
        return None
