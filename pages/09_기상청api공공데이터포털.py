
import streamlit as st
import requests
import json
import math
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from urllib.parse import unquote

# ----------------------------------
# 기본 설정
# ----------------------------------
st.set_page_config(
    page_title="오늘의 날씨",
    page_icon="☀️",
    layout="wide"
)

KST = ZoneInfo("Asia/Seoul")
NOW = datetime.now(KST)

API_KEY = st.secrets.get("kma_api", "")

WEATHER_URL = (
    "https://apis.data.go.kr/1360000/"
    "VilageFcstInfoService_2.0"
)

REGION_URL = (
    "https://raw.githubusercontent.com/"
    "junjun3180/JSON-South-Korea-Administrative-District-JSON-Data/"
    "main/regions.json"
)

# ----------------------------------
# 디자인
# ----------------------------------
st.markdown("""
<style>
.stApp {
    background-color: #F5FAFF;
}
.main .block-container {
    max-width: 1100px;
    padding-top: 2rem;
}
.weather-title {
    color: #2477B9;
    font-size: 34px;
    font-weight: 800;
}
.weather-subtitle {
    color: #7895AA;
    font-size: 15px;
}
.current-weather {
    background: linear-gradient(135deg, #D9EEFF, #F0F8FF);
    padding: 30px;
    border-radius: 22px;
    text-align: center;
    margin: 15px 0;
}
.current-temp {
    font-size: 72px;
    font-weight: 800;
    color: #1769AA;
}
.current-label {
    font-size: 20px;
    color: #426985;
}
.weather-card {
    background: white;
    border: 1px solid #DCEAF5;
    border-radius: 17px;
    padding: 18px;
    text-align: center;
    min-height: 160px;
}
.weather-card h3 {
    color: #277BB9;
}
.weather-card p {
    color: #526D80;
    font-size: 14px;
}
.section-title {
    color: #246D9E;
    font-size: 23px;
    font-weight: 750;
    margin-top: 25px;
}
</style>
""", unsafe_allow_html=True)


# ----------------------------------
# 전국 행정구역 데이터
# ----------------------------------
@st.cache_data(ttl=86400)
def load_regions():
    response = requests.get(REGION_URL, timeout=20)
    response.raise_for_status()
    return response.json()


# ----------------------------------
# 지역 위도 경도 검색
# ----------------------------------
@st.cache_data(ttl=2592000)
def geocode_region(address):
    url = "https://nominatim.openstreetmap.org/search"

    params = {
        "q": address,
        "format": "jsonv2",
        "limit": 1,
        "countrycodes": "kr"
    }

    headers = {
        "User-Agent": "KoreaWeatherSchoolApp/1.0"
    }

    response = requests.get(
        url,
        params=params,
        headers=headers,
        timeout=15
    )
    response.raise_for_status()

    results = response.json()

    if not results:
        return None

    return (
        float(results[0]["lat"]),
        float(results[0]["lon"]),
        results[0].get("display_name", "")
    )


# ----------------------------------
# 위도 경도 -> 기상청 격자 좌표
# ----------------------------------
def convert_grid(lat, lon):
    RE = 6371.00877
    GRID = 5.0
    SLAT1 = 30.0
    SLAT2 = 60.0
    OLON = 126.0
    OLAT = 38.0
    XO = 43
    YO = 136

    DEGRAD = math.pi / 180.0

    re = RE / GRID
    slat1 = SLAT1 * DEGRAD
    slat2 = SLAT2 * DEGRAD
    olon = OLON * DEGRAD
    olat = OLAT * DEGRAD

    sn = (
        math.log(math.cos(slat1) / math.cos(slat2))
        / math.log(
            math.tan(math.pi / 4 + slat2 / 2)
            / math.tan(math.pi / 4 + slat1 / 2)
        )
    )

    sf = (
        math.tan(math.pi / 4 + slat1 / 2) ** sn
        * math.cos(slat1) / sn
    )

    ro = (
        re * sf /
        math.tan(math.pi / 4 + olat / 2) ** sn
    )

    ra = (
        re * sf /
        math.tan(math.pi / 4 + lat * DEGRAD / 2) ** sn
    )

    theta = lon * DEGRAD - olon

    if theta > math.pi:
        theta -= 2 * math.pi

    if theta < -math.pi:
        theta += 2 * math.pi

    theta *= sn

    x = ra * math.sin(theta) + XO
    y = ro - ra * math.cos(theta) + YO

    return int(x + 0.5), int(y + 0.5)


# ----------------------------------
# 기상청 API 요청
# ----------------------------------
def call_kma(endpoint, params):
    if not API_KEY:
        raise ValueError(
            "API 키가 없습니다. Streamlit Secrets를 확인해주세요."
        )

    params["serviceKey"] = unquote(API_KEY)
    params["dataType"] = "JSON"
    params["pageNo"] = 1
    params["numOfRows"] = 1000

    response = requests.get(
        f"{WEATHER_URL}/{endpoint}",
        params=params,
        timeout=20
    )

    response.raise_for_status()

    data = response.json()

    header = data.get("response", {}).get("header", {})

    if header.get("resultCode") != "00":
        raise ValueError(
            f"기상청 API 오류: {header.get('resultMsg', '알 수 없는 오류')}"
        )

    return (
        data.get("response", {})
        .get("body", {})
        .get("items", {})
        .get("item", [])
    )


# ----------------------------------
# 단기예보 발표시간 계산
# ----------------------------------
def get_base_time():
    now = datetime.now(KST)

    available_hours = [2, 5, 8, 11, 14, 17, 20, 23]

    for hour in reversed(available_hours):
        candidate = now.replace(
            hour=hour,
            minute=0,
            second=0,
            microsecond=0
        )

        if candidate <= now:
            return candidate.strftime("%Y%m%d"), f"{hour:02d}00"

    yesterday = now - timedelta(days=1)

    return yesterday.strftime("%Y%m%d"), "2300"


# ----------------------------------
# 현재 기온 조회
# ----------------------------------
def get_current_weather(nx, ny):
    now = datetime.now(KST)

    base = now.replace(minute=0, second=0, microsecond=0)

    # 초단기실황은 정시 기준 발표 자료를 사용
    if now.minute < 10:
        base -= timedelta(hours=1)

    params = {
        "base_date": base.strftime("%Y%m%d"),
        "base_time": base.strftime("%H00"),
        "nx": nx,
        "ny": ny
    }

    items = call_kma("getUltraSrtNcst", params)

    result = {}

    for item in items:
        result[item["category"]] = item["obsrValue"]

    return result


# ----------------------------------
# 3일 단기예보 조회
# ----------------------------------
def get_forecast(nx, ny):
    base_date, base_time = get_base_time()

    params = {
        "base_date": base_date,
        "base_time": base_time,
        "nx": nx,
        "ny": ny
    }

    return call_kma("getVilageFcst", params)


# ----------------------------------
# 날씨 상태 변환
# ----------------------------------
def weather_description(sky, pty):
    pty = str(pty)
    sky = str(sky)

    if pty == "1":
        return "🌧️ 비"
    elif pty == "2":
        return "🌨️ 비/눈"
    elif pty == "3":
        return "❄️ 눈"
    elif pty == "4":
        return "🌦️ 소나기"
    elif pty == "5":
        return "🌧️ 빗방울"
    elif pty == "6":
        return "🌨️ 빗방울/눈날림"
    elif pty == "7":
        return "❄️ 눈날림"

    sky_names = {
        "1": "☀️ 맑음",
        "3": "⛅ 구름 많음",
        "4": "☁️ 흐림"
    }

    return sky_names.get(sky, "날씨 정보 없음")


# ----------------------------------
# 예보 데이터 정리
# ----------------------------------
def organize_forecast(items):
    forecast = {}

    for item in items:
        key = (
            item["fcstDate"],
            item["fcstTime"]
        )

        if key not in forecast:
            forecast[key] = {}

        forecast[key][item["category"]] = item["fcstValue"]

    return forecast


def get_nearest_time(forecast, target_date, target_hour):
    candidates = []

    for (date, time), values in forecast.items():
        if date != target_date:
            continue

        if "TMP" not in values:
            continue

        hour = int(time[:2])
        difference = abs(hour - target_hour)

        candidates.append((difference, time, values))

    if not candidates:
        return None

    candidates.sort(key=lambda x: (x[0], x[1]))

    return candidates[0][2]


# ----------------------------------
# 날짜별 최고 / 최저 기온
# ----------------------------------
def get_daily_min_max(forecast, target_date):
    min_values = []
    max_values = []

    for (date, time), values in forecast.items():
        if date != target_date:
            continue

        if values.get("TMN") not in (None, "-"):
            min_values.append(float(values["TMN"]))

        if values.get("TMX") not in (None, "-"):
            max_values.append(float(values["TMX"]))

    return (
        min(min_values) if min_values else None,
        max(max_values) if max_values else None
    )


# ----------------------------------
# 화면 제목
# ----------------------------------
st.markdown(
    '<div class="weather-title">☀️ 오늘의 날씨</div>',
    unsafe_allow_html=True
)

st.markdown(
    '<div class="weather-subtitle">'
    '대한민국 전국 날씨를 한눈에 확인해보세요.'
    '</div>',
    unsafe_allow_html=True
)

st.write("")

# ----------------------------------
# 지역 선택
# ----------------------------------
st.markdown("### 📍 지역 선택")

try:
    regions = load_regions()

    province_names = [
        region["adm_nm"] for region in regions
    ]

    selected_province = st.selectbox(
        "시·도",
        province_names
    )

    province = next(
        region for region in regions
        if region["adm_nm"] == selected_province
    )

    districts = province.get("districts", [])

    if districts:
        district_names = [
            district["adm_nm"] for district in districts
        ]

        selected_district = st.selectbox(
            "시·군·구",
            district_names
        )

        district = next(
            d for d in districts
            if d["adm_nm"] == selected_district
        )

        towns = district.get("towns", [])

        if towns:
            town_names = [
                town["adm_nm"] for town in towns
            ]

            selected_town = st.selectbox(
                "읍·면·동",
                town_names
            )

        else:
            selected_town = None

    else:
        selected_district = None
        selected_town = None

except Exception as e:
    st.error(f"전국 지역 정보를 불러오지 못했습니다: {e}")
    st.stop()


# ----------------------------------
# 날씨 조회 버튼
# ----------------------------------
if st.button("🔍 날씨 확인하기", type="primary", use_container_width=True):

    address_parts = [
        selected_town,
        selected_district,
        selected_province,
        "대한민국"
    ]

    address = " ".join(
        part for part in address_parts if part
    )

    with st.spinner("지역의 날씨를 확인하고 있습니다..."):

        try:
            location = geocode_region(address)

            # 세부 지역 검색 실패 시 상위 행정구역으로 재검색
            if location is None and selected_district:
                fallback = (
                    f"{selected_district} "
                    f"{selected_province} 대한민국"
                )
                location = geocode_region(fallback)

                if location:
                    st.warning(
                        "선택한 읍·면·동의 위치를 찾지 못해 "
                        "시·군·구 중심 좌표로 예보를 조회합니다."
                    )

            if location is None:
                raise ValueError(
                    "선택한 지역의 좌표를 찾지 못했습니다."
                )

            lat, lon, display_name = location

            nx, ny = convert_grid(lat, lon)

            # 예보 요청
            forecast_items = get_forecast(nx, ny)
            forecast = organize_forecast(forecast_items)

            # 현재 기온 요청
            try:
                current = get_current_weather(nx, ny)
                current_temp = current.get("T1H")
            except Exception:
                current_temp = None

            # 현재 기온이 없으면 가장 가까운 예보 기온 사용
            if current_temp is None:
                today_key = datetime.now(KST).strftime("%Y%m%d")
                nearest = get_nearest_time(
                    forecast,
                    today_key,
                    datetime.now(KST).hour
                )

                if nearest:
                    current_temp = nearest.get("TMP")

            if current_temp is None:
                raise ValueError(
                    "현재 기온 정보를 가져오지 못했습니다."
                )

            st.session_state["weather_result"] = {
                "address": address,
                "display_name": display_name,
                "current_temp": current_temp,
                "forecast": forecast,
                "nx": nx,
                "ny": ny
            }

        except Exception as e:
            st.error(f"날씨 정보를 가져오지 못했습니다: {e}")


# ----------------------------------
# 날씨 결과 출력
# ----------------------------------
if "weather_result" in st.session_state:

    result = st.session_state["weather_result"]
    forecast = result["forecast"]

    now = datetime.now(KST)
    today = now.date()

    st.write("")

    st.markdown(
        f"### 📍 {result['address']}"
    )

    st.caption(
        f"조회 시각: {now.strftime('%Y년 %m월 %d일 %H:%M')}"
    )

    # 오늘의 최고 / 최저
    today_key = today.strftime("%Y%m%d")

    min_temp, max_temp = get_daily_min_max(
        forecast,
        today_key
    )

    st.markdown(
        f"""
        <div class="current-weather">
            <div class="current-label">현재 기온</div>
            <div class="current-temp">
                {float(result['current_temp']):.1f}℃
            </div>
            <div class="current-label">
                오늘 최고 {f'{max_temp:.1f}℃' if max_temp is not None else '정보 없음'}
                &nbsp; | &nbsp;
                오늘 최저 {f'{min_temp:.1f}℃' if min_temp is not None else '정보 없음'}
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

    st.markdown(
        '<div class="section-title">📅 3일간의 날씨 예보</div>',
        unsafe_allow_html=True
    )

    time_slots = [
        ("🌅 아침", 8),
        ("☀️ 정오", 13),
        ("🌙 저녁", 19)
    ]

    for day_offset in range(3):

        target_date = today + timedelta(days=day_offset)
        date_key = target_date.strftime("%Y%m%d")

        st.markdown(
            f"### {target_date.strftime('%m월 %d일')} "
            f"({['월', '화', '수', '목', '금', '토', '일'][target_date.weekday()]})"
        )

        columns = st.columns(3)

        for col, (slot_name, target_hour) in zip(
            columns, time_slots
        ):

            with col:

                values = get_nearest_time(
                    forecast,
                    date_key,
                    target_hour
                )

                if values is None:
                    st.warning(
                        f"{slot_name}\n\n예보 정보 없음"
                    )
                    continue

                temp = values.get("TMP", "-")
                sky = values.get("SKY", "0")
                pty = values.get("PTY", "0")
                pop = values.get("POP", "-")

                weather = weather_description(sky, pty)

                st.markdown(
                    f"""
                    <div class="weather-card">
                        <h3>{slot_name}</h3>
                        <div style="
                            font-size:30px;
                            font-weight:800;
                            color:#2477B9;
                            margin:12px 0;">
                            {temp}℃
                        </div>
                        <p>{weather}</p>
                        <p>강수확률 {pop}%</p>
                    </div>
                    """,
                    unsafe_allow_html=True
                )

        st.write("")

    st.caption(
        "※ 기상청 예보 발표 시각 및 지역에 따라 "
        "일부 시간대의 예보가 제공되지 않을 수 있습니다."
    )

    st.divider()

    st.caption(
        "자료 출처: 기상청 단기예보 조회서비스"
    )

else:
    st.info(
        "위에서 원하는 지역을 선택한 후 "
        "'날씨 확인하기' 버튼을 눌러주세요! ☁️"
    )
