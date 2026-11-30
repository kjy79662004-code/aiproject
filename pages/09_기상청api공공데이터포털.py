
import streamlit as st
import requests
import math
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from urllib.parse import unquote

# ==========================================
# 1. 기본 설정
# ==========================================

st.set_page_config(
    page_title="오늘의 날씨",
    page_icon="☀️",
    layout="wide"
)

KST = ZoneInfo("Asia/Seoul")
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

# ==========================================
# 2. 화면 디자인
# ==========================================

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
    padding: 18px 8px;
    text-align: center;
    min-height: 175px;
}

.weather-card h3 {
    color: #277BB9;
    font-size: 18px;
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

.stButton button {
    border-radius: 12px;
    background-color: #348ACB;
    color: white;
    font-weight: bold;
    border: none;
}
</style>
""", unsafe_allow_html=True)


# ==========================================
# 3. 전국 행정구역 데이터 가져오기
# ==========================================

@st.cache_data(ttl=86400)
def load_regions():

    response = requests.get(
        REGION_URL,
        timeout=20
    )

    response.raise_for_status()

    data = response.json()

    # 실제 JSON 구조에 맞게 정규화
    if isinstance(data, list):
        regions = data

    elif isinstance(data, dict):

        if "adm_nm" in data:
            regions = [data]

        elif isinstance(data.get("regions"), list):
            regions = data["regions"]

        elif isinstance(data.get("data"), list):
            regions = data["data"]

        else:
            raise ValueError(
                "지역 데이터의 구조를 확인할 수 없습니다."
            )

    else:
        raise ValueError(
            "지역 데이터 형식이 올바르지 않습니다."
        )

    # 문자열이나 잘못된 항목 제외
    regions = [
        r for r in regions
        if isinstance(r, dict) and r.get("adm_nm")
    ]

    if not regions:
        raise ValueError(
            "지역 목록이 비어 있습니다."
        )

    return regions


# ==========================================
# 4. 지역 좌표 검색
# ==========================================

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
        timeout=20
    )

    response.raise_for_status()

    results = response.json()

    if not results:
        return None

    return (
        float(results[0]["lat"]),
        float(results[0]["lon"])
    )


# ==========================================
# 5. 위도 경도를 기상청 격자로 변환
# ==========================================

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


# ==========================================
# 6. 기상청 API 공통 요청 함수
# ==========================================

def call_kma(endpoint, params):

    if not API_KEY:
        raise ValueError(
            "API 키가 없습니다. Streamlit Secrets를 확인해주세요."
        )

    request_params = params.copy()

    request_params.update({
        "serviceKey": unquote(API_KEY.strip()),
        "dataType": "JSON",
        "pageNo": 1,
        "numOfRows": 1000
    })

    response = requests.get(
        f"{WEATHER_URL}/{endpoint}",
        params=request_params,
        timeout=20
    )

    response.raise_for_status()

    try:
        data = response.json()
    except ValueError:
        raise ValueError(
            "기상청 응답을 JSON으로 읽을 수 없습니다. "
            "인증키와 API 응답 형식을 확인해주세요."
        )

    result = data.get("response", {})
    header = result.get("header", {})

    if header.get("resultCode") != "00":
        raise ValueError(
            "기상청 API 오류: "
            + str(header.get("resultMsg", "알 수 없는 오류"))
        )

    items = (
        result.get("body", {})
        .get("items", {})
        .get("item", [])
    )

    return items if isinstance(items, list) else []


# ==========================================
# 7. 단기예보 발표시간 계산
# ==========================================

def get_base_time():

    now = datetime.now(KST)

    # 발표 후 약 10분의 자료 처리 시간을 고려
    available = now - timedelta(minutes=10)

    hours = [2, 5, 8, 11, 14, 17, 20, 23]

    for hour in reversed(hours):

        candidate = available.replace(
            hour=hour,
            minute=0,
            second=0,
            microsecond=0
        )

        if candidate <= available:
            return (
                candidate.strftime("%Y%m%d"),
                f"{hour:02d}00"
            )

    yesterday = available - timedelta(days=1)

    return yesterday.strftime("%Y%m%d"), "2300"


# ==========================================
# 8. 현재 기온 조회
# ==========================================

def get_current_weather(nx, ny):

    now = datetime.now(KST)

    # 초단기실황은 매시 정각 기준
    base = now.replace(
        minute=0,
        second=0,
        microsecond=0
    )

    # 실황 자료 발표 시간 고려
    if now.minute < 10:
        base -= timedelta(hours=1)

    params = {
        "base_date": base.strftime("%Y%m%d"),
        "base_time": base.strftime("%H00"),
        "nx": nx,
        "ny": ny
    }

    items = call_kma(
        "getUltraSrtNcst",
        params
    )

    result = {}

    for item in items:
        result[item["category"]] = item["obsrValue"]

    return result


# ==========================================
# 9. 3일 예보 조회
# ==========================================

def get_forecast(nx, ny):

    base_date, base_time = get_base_time()

    params = {
        "base_date": base_date,
        "base_time": base_time,
        "nx": nx,
        "ny": ny
    }

    return call_kma(
        "getVilageFcst",
        params
    )


# ==========================================
# 10. 날씨 상태 변환
# ==========================================

def weather_description(sky, pty):

    pty = str(pty)
    sky = str(sky)

    precipitation = {
        "1": "🌧️ 비",
        "2": "🌨️ 비/눈",
        "3": "❄️ 눈",
        "4": "🌦️ 소나기",
        "5": "🌧️ 빗방울",
        "6": "🌨️ 빗방울/눈날림",
        "7": "❄️ 눈날림"
    }

    if pty in precipitation:
        return precipitation[pty]

    sky_names = {
        "1": "☀️ 맑음",
        "3": "⛅ 구름 많음",
        "4": "☁️ 흐림"
    }

    return sky_names.get(
        sky,
        "날씨 정보 없음"
    )


# ==========================================
# 11. 예보 데이터 정리
# ==========================================

def organize_forecast(items):

    forecast = {}

    for item in items:

        key = (
            item["fcstDate"],
            item["fcstTime"]
        )

        if key not in forecast:
            forecast[key] = {}

        forecast[key][item["category"]] = (
            item["fcstValue"]
        )

    return forecast


# ==========================================
# 12. 가장 가까운 시간대 찾기
# ==========================================

def get_nearest_time(
    forecast,
    target_date,
    target_hour
):

    candidates = []

    for (date, time), values in forecast.items():

        if date != target_date:
            continue

        if "TMP" not in values:
            continue

        hour = int(time[:2])

        difference = abs(
            hour - target_hour
        )

        candidates.append(
            (difference, hour, values)
        )

    if not candidates:
        return None

    candidates.sort(
        key=lambda x: (x[0], x[1])
    )

    return candidates[0][2]


# ==========================================
# 13. 최고 / 최저 기온 계산
# ==========================================

def get_daily_min_max(
    forecast,
    target_date
):

    min_values = []
    max_values = []

    for (date, time), values in forecast.items():

        if date != target_date:
            continue

        if values.get("TMN") not in (None, "-"):
            min_values.append(
                float(values["TMN"])
            )

        if values.get("TMX") not in (None, "-"):
            max_values.append(
                float(values["TMX"])
            )

    minimum = (
        min(min_values)
        if min_values else None
    )

    maximum = (
        max(max_values)
        if max_values else None
    )

    return minimum, maximum


# ==========================================
# 14. 웹앱 제목
# ==========================================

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


# ==========================================
# 15. 전국 지역 선택
# ==========================================

st.markdown("### 📍 지역 선택")

try:

    regions = load_regions()

    province_names = [
        region["adm_nm"]
        for region in regions
    ]

    selected_province = st.selectbox(
        "시·도 선택",
        province_names,
        key="province"
    )

    province = next(
        region for region in regions
        if region["adm_nm"] == selected_province
    )

    districts = province.get("districts", [])

    district = None
    town = None

    if districts:

        district_names = [
            item["adm_nm"]
            for item in districts
            if isinstance(item, dict) and item.get("adm_nm")
        ]

        if district_names:

            selected_district = st.selectbox(
                "시·군·구 선택",
                district_names,
                key="district"
            )

            district = next(
                item for item in districts
                if item.get("adm_nm") == selected_district
            )

            towns = district.get("towns", [])

            if towns:

                town_names = [
                    item["adm_nm"]
                    for item in towns
                    if isinstance(item, dict) and item.get("adm_nm")
                ]

                if town_names:

                    selected_town = st.selectbox(
                        "읍·면·동 선택",
                        town_names,
                        key="town"
                    )

                    town = next(
                        item for item in towns
                        if item.get("adm_nm") == selected_town
                    )

except Exception as e:

    st.error(
        f"전국 지역 정보를 불러오지 못했습니다: {e}"
    )

    st.stop()


# ==========================================
# 16. 날씨 확인 버튼
# ==========================================

if st.button(
    "🔍 날씨 확인하기",
    use_container_width=True
):

    address_parts = [
        town["adm_nm"] if town else None,
        district["adm_nm"] if district else None,
        province["adm_nm"],
        "대한민국"
    ]

    address = " ".join(
        part for part in address_parts
        if part
    )

    with st.spinner(
        "날씨 정보를 가져오고 있습니다..."
    ):

        try:

            location = geocode_region(address)

            # 읍면동 검색 실패 시 시군구로 재검색
            if location is None and district:

                fallback = (
                    district["adm_nm"]
                    + " "
                    + province["adm_nm"]
                    + " 대한민국"
                )

                location = geocode_region(fallback)

                if location:
                    st.warning(
                        "세부 지역 좌표를 찾지 못해 "
                        "시·군·구 기준으로 조회합니다."
                    )

            # 시군구 검색 실패 시 시도 기준
            if location is None:

                fallback = (
                    province["adm_nm"]
                    + " 대한민국"
                )

                location = geocode_region(fallback)

            if location is None:

                raise ValueError(
                    "해당 지역의 좌표를 찾을 수 없습니다."
                )

            lat, lon = location

            nx, ny = convert_grid(
                lat,
                lon
            )

            # 단기예보 조회
            forecast_items = get_forecast(
                nx,
                ny
            )

            if not forecast_items:
                raise ValueError(
                    "예보 데이터가 없습니다."
                )

            forecast = organize_forecast(
                forecast_items
            )

            # 현재 기온 조회
            current = get_current_weather(
                nx,
                ny
            )

            current_temp = current.get("T1H")

            if current_temp is None:

                today_key = datetime.now(
                    KST
                ).strftime("%Y%m%d")

                nearest = get_nearest_time(
                    forecast,
                    today_key,
                    datetime.now(KST).hour
                )

                if nearest:
                    current_temp = nearest.get("TMP")

            if current_temp is None:
                raise ValueError(
                    "현재 기온을 가져올 수 없습니다."
                )

            st.session_state["weather_result"] = {
                "address": address,
                "current_temp": current_temp,
                "forecast": forecast
            }

        except Exception as e:

            st.error(
                f"날씨 조회에 실패했습니다: {e}"
            )


# ==========================================
# 17. 날씨 결과 출력
# ==========================================

if "weather_result" in st.session_state:

    result = st.session_state["weather_result"]

    forecast = result["forecast"]

    now = datetime.now(KST)

    today = now.date()

    today_key = today.strftime("%Y%m%d")

    st.write("")

    st.markdown(
        f"### 📍 {result['address']}"
    )

    st.caption(
        "조회 시각: "
        + now.strftime("%Y년 %m월 %d일 %H:%M")
    )

    # 오늘 최고 / 최저 기온
    min_temp, max_temp = get_daily_min_max(
        forecast,
        today_key
    )

    min_text = (
        f"{min_temp:.1f}℃"
        if min_temp is not None
        else "정보 없음"
    )

    max_text = (
        f"{max_temp:.1f}℃"
        if max_temp is not None
        else "정보 없음"
    )

    # 현재 기온 크게 표시
    st.markdown(
        f"""
        <div class="current-weather">
            <div class="current-label">현재 기온</div>
            <div class="current-temp">
                {float(result['current_temp']):.1f}℃
            </div>
            <div class="current-label">
                오늘 최고 {max_text}
                &nbsp; | &nbsp;
                오늘 최저 {min_text}
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

    st.markdown(
        '<div class="section-title">'
        '📅 3일간의 날씨 예보'
        '</div>',
        unsafe_allow_html=True
    )

    # 아침 / 정오 / 저녁
    time_slots = [
        ("🌅 아침", 8),
        ("☀️ 정오", 13),
        ("🌙 저녁", 19)
    ]

    for day_offset in range(3):

        target_date = today + timedelta(
            days=day_offset
        )

        date_key = target_date.strftime(
            "%Y%m%d"
        )

        weekday = [
            "월", "화", "수", "목",
            "금", "토", "일"
        ][target_date.weekday()]

        st.markdown(
            f"### {target_date.strftime('%m월 %d일')} ({weekday})"
        )

        columns = st.columns(3)

        for col, (slot_name, target_hour) in zip(
            columns,
            time_slots
        ):

            with col:

                values = get_nearest_time(
                    forecast,
                    date_key,
                    target_hour
                )

                if values is None:

                    st.warning(
                        f"{slot_name}: 예보 정보 없음"
                    )

                    continue

                temp = values.get("TMP", "-")
                sky = values.get("SKY", "0")
                pty = values.get("PTY", "0")
                pop = values.get("POP", "-")

                weather = weather_description(
                    sky,
                    pty
                )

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

    st.divider()

    st.caption(
        "자료 출처: 기상청 단기예보 조회서비스"
    )

    st.caption(
        "※ 예보 발표 시각 및 지역에 따라 "
        "일부 시간대의 정보가 없을 수 있습니다."
    )

else:

    st.info(
        "지역을 선택하고 날씨 확인하기 버튼을 눌러주세요! ☁️"
    )
