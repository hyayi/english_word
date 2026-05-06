import re
from dataclasses import dataclass
from pathlib import Path
from datetime import datetime, timedelta

import pandas as pd
import streamlit as st

DATA_FILE = Path("english_vocabulary_days.md")
WORDS_PER_DAY = 10
REVIEW_INTERVALS = [1, 3, 7, 14, 30]


@dataclass
class Vocab:
    day: int
    no: int
    english: str
    korean: str
    example: str
    pos: str
    collocation: str


def guess_pos(word: str) -> str:
    lw = word.lower().strip()
    if " " in lw:
        return "구동사/표현"
    if lw.endswith("ly"):
        return "부사"
    if lw.endswith(("tion", "ment", "ness", "ity", "sis")):
        return "명사"
    if lw.endswith(("ive", "ous", "able", "al", "ic", "ant", "ent", "ful", "less")):
        return "형용사"
    return "동사/명사"


def default_example(word: str) -> str:
    return f"We should use '{word}' appropriately in real situations."


def default_collocation(word: str) -> str:
    return f"use {word} effectively"


def parse_days_md(path: Path) -> list[Vocab]:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    results: list[Vocab] = []
    cur_day = None
    for line in lines:
        dm = re.match(r"^##\s*Day\s*(\d+)", line.strip(), re.IGNORECASE)
        if dm:
            cur_day = int(dm.group(1))
            continue
        if cur_day is None:
            continue
        if not line.strip().startswith("|"):
            continue
        if "English" in line and "Korean" in line:
            continue
        if re.match(r"^\|\s*-+", line.strip()):
            continue
        cols = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cols) < 3:
            continue
        if not cols[0].isdigit():
            continue
        no = int(cols[0])
        eng = cols[1]
        kor = cols[2]
        ex = cols[3] if len(cols) > 3 and cols[3] else default_example(eng)
        results.append(
            Vocab(
                day=cur_day,
                no=no,
                english=eng,
                korean=kor,
                example=ex,
                pos=guess_pos(eng),
                collocation=default_collocation(eng),
            )
        )
    return results


def review_due(learned_day: int, today_day: int) -> bool:
    delta = today_day - learned_day
    return delta in REVIEW_INTERVALS


def check_sentence(user_sent: str, vocab: Vocab):
    issues = []
    if vocab.english.lower() not in user_sent.lower():
        issues.append("필수 단어가 문장에 포함되지 않았어요.")
    if len(user_sent.strip()) < 8:
        issues.append("문장이 너무 짧아요. 최소 8자 이상 권장해요.")
    if user_sent and user_sent.strip()[-1] not in ".!?":
        issues.append("문장 끝에 마침표/물음표/느낌표를 넣어보세요.")
    if user_sent and user_sent[0].islower():
        issues.append("문장 첫 글자를 대문자로 시작하면 더 자연스러워요.")

    sample = f"Some outdated rules should be abolished, and we should {vocab.english.lower()} this policy carefully."
    grammar_tip = "조동사(should/can/must) + 동사원형, 관사(a/an/the), 시제 일치 확인"
    return issues, sample, grammar_tip


def init_state():
    if "learned" not in st.session_state:
        st.session_state.learned = {}
    if "wrong" not in st.session_state:
        st.session_state.wrong = set()


def main():
    st.set_page_config(page_title="C1 Oxford Flashcard", layout="wide")
    st.title("C1 목표 Oxford 단어 학습 앱")
    st.caption("Day14 이후 단어를 추가해도 자동 반영되며, 복습 주기/단어 수(10개)를 유지합니다.")

    if not DATA_FILE.exists():
        st.error("english_vocabulary_days.md 파일을 찾을 수 없습니다.")
        return

    init_state()
    vocabs = parse_days_md(DATA_FILE)
    if not vocabs:
        st.warning("단어를 파싱하지 못했습니다. markdown 표 형식을 확인하세요.")
        return

    df = pd.DataFrame([v.__dict__ for v in vocabs]).sort_values(["day", "no"])
    max_day = int(df["day"].max())

    today_day = st.sidebar.number_input("오늘 학습 Day", min_value=1, max_value=max_day, value=min(14, max_day), step=1)
    st.sidebar.markdown("### 복습 주기")
    st.sidebar.write(", ".join([f"{d}일" for d in REVIEW_INTERVALS]))

    todays = df[df["day"] == today_day].head(WORDS_PER_DAY)
    due = df[df["day"].apply(lambda d: review_due(int(d), int(today_day)))]

    tabs = st.tabs(["오늘 학습", "복습", "오답노트", "직접 영작"])

    with tabs[0]:
        st.subheader(f"Day {today_day} 단어 ({len(todays)}개)")
        for _, row in todays.iterrows():
            with st.expander(f"{row['no']}. {row['english']}"):
                st.write(f"**한글 의미:** {row['korean']}")
                st.write(f"**예문:** {row['example']}")
                st.write(f"**예문 해석(학습자 직접 작성 권장):** {row['korean']} 문맥에서 사용")
                st.write(f"**품사:** {row['pos']}")
                st.write(f"**Collocation:** {row['collocation']}")
                ok = st.checkbox("암기 완료", key=f"learn_{row['day']}_{row['no']}")
                if ok:
                    st.session_state.learned[f"{row['day']}_{row['no']}"] = datetime.utcnow().isoformat()

    with tabs[1]:
        st.subheader(f"Day {today_day} 기준 복습 대상 ({len(due)}개)")
        for _, row in due.iterrows():
            cols = st.columns([5, 2])
            cols[0].write(f"- Day {row['day']} / {row['english']} : {row['korean']}")
            if cols[1].button("틀림 체크", key=f"wrong_{row['day']}_{row['no']}"):
                st.session_state.wrong.add(f"{row['day']}_{row['no']}")

    with tabs[2]:
        st.subheader("오답노트")
        if not st.session_state.wrong:
            st.info("아직 오답이 없습니다.")
        else:
            for code in sorted(st.session_state.wrong):
                day, no = map(int, code.split("_"))
                item = df[(df.day == day) & (df.no == no)].iloc[0]
                st.write(f"- Day {day} #{no} **{item.english}**: {item.korean}")

    with tabs[3]:
        st.subheader("직접 영작 + 정답/문법 피드백")
        pick = st.selectbox("단어 선택", [f"Day {r.day} #{r.no} - {r.english}" for r in vocabs])
        idx = int(re.search(r"Day (\d+) #(\d+)", pick).group(2))
        day = int(re.search(r"Day (\d+) #(\d+)", pick).group(1))
        v = next(x for x in vocabs if x.day == day and x.no == idx)
        st.markdown(f"**제시 한글 문장(예시):** 정책을 논의할 때 **{v.korean}** 의미의 `{v.english}`를 사용해 문장을 만드세요.")
        answer = st.text_area(
            "영어 문장 입력",
            placeholder="예: Some outdated rules should be abolished.",
            height=120,
        )
        if st.button("정답 체크"):
            issues, sample, tip = check_sentence(answer, v)
            if issues:
                st.error("수정 포인트")
                for i in issues:
                    st.write(f"- {i}")
            else:
                st.success("좋아요! 핵심 규칙은 잘 지켰어요.")
            st.info(f"모범 답안 예시: {sample}")
            st.write(f"문법 포인트: {tip}")

    st.markdown("---")
    st.markdown("#### UI 가독성 개선")
    st.write("영작 입력창 텍스트/배경 대비를 높이기 위해 기본 Streamlit 테마를 사용했습니다.")


if __name__ == "__main__":
    main()
