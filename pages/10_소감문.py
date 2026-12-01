import streamlit as st
from openai import OpenAI

# 페이지 기본 설정
st.set_page_config(
    page_title="AI 교육 소감문 작성기",
    page_icon="✍️",
    layout="wide"
)

# API 키 확인 및 클라이언트 초기화
if "gpt_api" not in st.secrets:
    st.error("⚠️ Streamlit Secrets에 'gpt_api' 키가 설정되어 있지 않습니다. 설정에서 API 키를 추가해주세요.")
    st.stop()

client = OpenAI(api_key=st.secrets["gpt_api"])

# 40개 단어 데이터 (카테고리별 구성)
WORD_CATEGORIES = {
    "1. 성찰과 배움": {
        "성찰하다": "자신의 행동이나 마음을 깊이 반성하고 살피다",
        "깨닫다": "사물의 이치나 본질을 알게 되다",
        "터득하다": "경험을 통해 이치나 기술을 깊이 깨달아 알다",
        "습득하다": "배워서 자기 것으로 만들다",
        "함양하다": "능력이나 품성 등을 기르고 닦다",
        "고취하다": "의욕이나 정신을 북돋아 일으키다",
        "재고하다": "어떤 일에 대해 다시 생각하다",
        "확장하다": "시야나 생각의 범위를 넓히다",
        "도약하다": "더 높은 단계로 발전하다",
        "정진하다": "한 가지 일에 마음을 쏟아 힘쓰다",
    },
    "2. 감사와 관계 (타인 중심)": {
        "헌신하다": "몸과 마음을 바쳐 애쓰다",
        "배려하다": "도와주거나 보살펴 주려고 마음을 쓰다",
        "연대하다": "여럿이 함께 무슨 일을 하거나 함께 책임을 지다",
        "협력하다": "힘을 합하여 서로 돕다",
        "소통하다": "뜻이 서로 통하여 오해가 없다",
        "경청하다": "귀를 기울여 주의 깊게 듣다",
        "존중하다": "높이어 귀중하게 대하다",
        "동행하다": "길을 같이 가다, 뜻을 함께하다",
        "응원하다": "곁에서 용기를 북돋아 주다",
        "감사하다": "고마움을 느끼다",
    },
    "3. 감동과 보람 (감정 표현)": {
        "감명깊다": "마음에 깊이 새겨져 감동적이다",
        "뿌듯하다": "벅찬 느낌이 들 만큼 기쁘고 만족스럽다",
        "벅차다": "감동이나 기쁨이 마음에 가득 차다",
        "경이롭다": "놀랍고 신비롭다",
        "따뜻하다": "정겹고 온화하다",
        "소중하다": "매우 귀중하다",
        "값지다": "매우 귀하고 보람이 있다",
        "뜻깊다": "의미가 깊다",
        "인상적이다": "마음속에 깊이 새겨질 만하다",
        "설레다": "마음이 가라앉지 아니하고 들떠서 두근거리다",
    },
    "4. 다짐과 미래 (마무리 중심)": {
        "실천하다": "생각한 바를 실제로 행하다",
        "이바지하다": "도움이 되도록 힘쓰다",
        "기여하다": "공헌하여 이바지하다",
        "계승하다": "선인의 업적이나 전통을 물려받아 이어 나가다",
        "도전하다": "정면으로 맞서 싸우거나 새로운 일에 뛰어들다",
        "극복하다": "악조건이나 고비 등을 이겨 내다",
        "지향하다": "어떤 목표로 뜻이 쏠리어 향하다",
        "내면화하다": "외부의 가치나 규범을 자신의 것으로 받아들이다",
        "발돋움하다": "더 나은 상태로 나아가기 위해 첫걸음을 떼다",
        "약속하다": "앞으로의 일을 다짐하다",
    }
}

# 타이틀 및 설명
st.title("✍️ AI 맞춤형 교육 소감문 작성기")
st.markdown("교육 내용과 핵심 단어를 선택하면, 원하는 글자 수와 문체에 맞춰 자연스러운 소감문을 작성해 드립니다.")
st.divider()

# 1. 기본 설정 입력 영역
col1, col2, col3 = st.columns([2, 1, 1.5])

with col1:
    edu_topic = st.text_input(
        "📚 어떤 교육(또는 활동)의 소감문인가요? (필수)",
        placeholder="예: 신입사원 역량 강화 워크숍, 리더십 특강, 봉사활동 등"
    )

with col2:
    char_limit = st.number_input(
        "📏 목표 글자 수 (공백 포함)",
        min_value=100,
        max_value=3000,
        value=500,
        step=50
    )

with col3:
    tone = st.selectbox(
        "🗣️ 소감문 문체 선택",
        options=[
            "격식체 (~했습니다 / ~합니다) - 공식 제출용",
            "부드러운 해요체 (~했어요 / ~해요) - 친근한 공유용",
            "간결한 평어체 (~했다 / ~한다) - 에세이·일기용"
        ]
    )

# 2. 선택 사항: 간단한 초안/메모 입력
user_memo = st.text_area(
    "📝 간단하게 포함하고 싶은 내용이나 느낀 점 (선택사항)",
    placeholder="비워두셔도 AI가 교육 주제와 선택한 단어에 맞춰 자연스럽게 작성합니다.\n(예: 강사님의 사례가 인상 깊었고, 팀원들과 소통하는 법을 배워 현업에 적용해보고 싶다.)",
    height=100
)

st.divider()

# 3. 40개 단어 선택 영역
st.subheader("🎯 소감문에 포함할 핵심 단어 선택 (최소 4개 ~ 최대 10개)")
st.caption("각 단어의 뜻을 참고하여 소감문에 녹여내고 싶은 단어를 체크해주세요.")

selected_words = []
tabs = st.tabs(list(WORD_CATEGORIES.keys()))

for idx, (category, words_dict) in enumerate(WORD_CATEGORIES.items()):
    with tabs[idx]:
        cols = st.columns(2)
        for i, (word, meaning) in enumerate(words_dict.items()):
            with cols[i % 2]:
                if st.checkbox(f"**{word}** : {meaning}", key=f"word_{word}"):
                    selected_words.append(word)

# 선택된 단어 현황 알림
num_selected = len(selected_words)
st.markdown("---")
if num_selected < 4:
    st.warning(f"현재 **{num_selected}개** 선택됨 — 최소 **4개** 이상 선택해주세요. ({4 - num_selected}개 더 필요)")
elif num_selected > 10:
    st.error(f"현재 **{num_selected}개** 선택됨 — 최대 **10개**까지만 선택할 수 있습니다. ({num_selected - 10}개를 해제해주세요)")
else:
    st.success(f"현재 **{num_selected}개** 선택됨 (작성 가능): {', '.join(selected_words)}")

# 4. 소감문 생성 버튼 및 로직
generate_btn = st.button("✨ 소감문 생성하기", type="primary", use_container_width=True)

if generate_btn:
    if not edu_topic.strip():
        st.error("❗ 어떤 교육의 소감문인지 입력해주세요.")
    elif num_selected < 4 or num_selected > 10:
        st.error("❗ 핵심 단어는 최소 4개에서 최대 10개 사이로 선택해야 합니다.")
    else:
        with st.spinner("선택하신 단어들을 자연스럽게 엮어 소감문을 작성하고 있습니다..."):
            prompt = f"""
당신은 한국어 작문 및 교육 소감문 작성 전문가입니다. 아래 조건에 맞춰 완성도 높은 교육 소감문을 작성해주세요.

[작성 조건]
1. 교육 주제: {edu_topic}
2. 목표 글자 수: 공백 포함 약 {char_limit}자 (목표 글자 수의 ±10% 이내로 분량을 정확히 맞출 것)
3. 문체: {tone}
4. 필수 포함 단어 ({num_selected}개): {', '.join(selected_words)}
   - 위 단어들은 문맥에 맞게 자연스럽게 활용하되, 동사나 형용사의 경우 문장에 어울리도록 어미를 자연스럽게 활용(예: '성찰하다' -> '성찰하며', '성찰하는')하여 사용할 것.
5. 사용자 참고 메모: {user_memo if user_memo.strip() else "없음 (교육 주제와 선택한 단어들의 의미를 바탕으로 자연스럽게 내용을 구성할 것)"}

[주의사항]
- 제목이나 인사말("안녕하세요, 소감문을 작성했습니다" 등) 없이 바로 소감문 본문만 출력하세요.
- 선택한 단어들이 어색하게 나열되지 않고 하나의 유기적인 글로 읽히도록 서론-본론-결론 구조를 갖추어 작성하세요.
"""
            try:
                response = client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=[
                        {"role": "system", "content": "당신은 자연스럽고 진정성 있는 한국어 소감문을 작성하는 전문 작가입니다."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.7
                )
                result_text = response.choices[0].message.content.strip()
                st.session_state["generated_essay"] = result_text
                st.session_state["edu_topic_saved"] = edu_topic
            except Exception as e:
                st.error(f"소감문 생성 중 오류가 발생했습니다: {e}")

# 5. 결과 출력, 글자 수 표시, 복사 및 다운로드 영역
if "generated_essay" in st.session_state:
    st.divider()
    st.subheader("📄 작성된 소감문")
    
    # 사용자가 직접 수정도 가능하도록 text_area 제공
    edited_essay = st.text_area(
        "내용을 자유롭게 수정할 수 있습니다:",
        value=st.session_state["generated_essay"],
        height=300
    )
    
    # 실시간 글자 수 계산
    char_with_space = len(edited_essay)
    char_without_space = len(edited_essay.replace(" ", "").replace("\n", ""))
    
    col_stat1, col_stat2, col_down = st.columns([1, 1, 2])
    with col_stat1:
        st.metric("공백 포함 글자 수", f"{char_with_space}자")
    with col_stat2:
        st.metric("공백 제외 글자 수", f"{char_without_space}자")
    with col_down:
        st.write("") # 여백 맞춤용
        st.download_button(
            label="💾 텍스트 파일(.txt)로 다운로드",
            data=edited_essay,
            file_name=f"{st.session_state.get('edu_topic_saved', '교육')}_소감문.txt",
            mime="text/plain",
            use_container_width=True
        )
    
    # 원클릭 복사용 코드 블록
    st.caption("📋 아래 박스 우측 상단의 복사 아이콘을 누르면 한 번에 복사됩니다.")
    st.code(edited_essay, language=None)
