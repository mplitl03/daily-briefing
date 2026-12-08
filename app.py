"""모닝·증시 브리핑 전용 웹앱 — 윤정호님.

실행: streamlit run app.py

데이터는 `data/YYYY-MM-DD.json` 한 파일에 하루치 브리핑이 모두 들어 있다.
브리핑을 만드는 쪽(스케줄 작업)이 그날 JSON을 만들어 GitHub에 푸시하면
Streamlit Cloud가 새 파일을 그대로 읽어 화면에 띄운다(별도 DB 없음).
지도 이미지(수원광명고속도로)는 `data/images/` 아래에 두고 JSON에는
앱 폴더 기준 상대경로(`data/images/...`)를 적는다.

하루치 JSON 구조
  date, updated_at
  morning  { weather, news[], chemical[], memo }       06:35 아침 브리핑
  commute  { updated_at, now_min, now_eta, depart_0730_min,
             depart_0730_eta, weather, alerts[] }       06:45 출근길
  highway  { updated_at, image_path, summary }          07:00 고속도로 지도
  markets  { morning_0700, evening_1700, night_2100 }   지수·국채금리
           각 슬롯 = { summary, indices[], bonds_fx[], points[] }
없는 섹션은 null 이거나 아예 빼도 된다. 그때는 화면에 대기 표시가 뜬다.

환경변수 BRIEFING_DATA_DIR 로 데이터 폴더를 바꿀 수 있다(테스트·미리보기용).
"""

from __future__ import annotations

import html as _html
import json
import os
from datetime import date
from pathlib import Path

import streamlit as st

from html_util import clean_html

APP_DIR = Path(__file__).resolve().parent
DEFAULT_DATA_DIR = APP_DIR / "data"
WEEKDAYS = ("월", "화", "수", "목", "금", "토", "일")
EMPTY_TEXT = "아직 오늘 해당 브리핑이 도착하지 않았습니다"
SLOTS = (
    ("morning_0700", "07:00", "모닝"),
    ("evening_1700", "17:00", "퇴근길"),
    ("night_2100", "21:00", "이브닝"),
)
MINUS = ("-", "−", "–", "—")
# 헤더 바로 아래 바로가기 3종. 이 저장소는 Public이므로 라벨에 개인 정보를 넣지 않는다.
SHORTCUTS = (
    ("📊", "종목·지수 분석", "https://mplitl03-stock-card-app-app-9xgj9l.streamlit.app"),
    ("🌙", "저녁 선물 예측", "https://claude.ai/artifact/EgnUmsSwjDZ7pNH1xMrBHu"),
    ("📑", "주간 리포트", "https://claude.ai/artifact/F8XGY9cHcpd8N3QXvQeJ8q"),
)

CSS = """
:root {
  --db-bg: #0b0f17;
  --db-card: #101722;
  --db-card2: #0d131d;
  --db-line: rgba(255, 255, 255, .08);
  --db-txt: #e8eef7;
  --db-dim: #8b99ad;
  --db-gold: #e7bc55;
  --db-up: #ff6b6b;
  --db-down: #4d9dff;
}
.stApp {
  background:
    radial-gradient(1100px 380px at 50% -140px, rgba(231, 188, 85, .10), transparent 62%),
    var(--db-bg);
  color: var(--db-txt);
}
[data-testid="stHeader"] { background: transparent; }
[data-testid="stToolbar"], #MainMenu, footer { visibility: hidden; }
.block-container { max-width: 1040px; padding: 1rem .9rem 3.2rem; }
.db-hero {
  border: 1px solid var(--db-line);
  background: linear-gradient(160deg, #151d29 0%, #0f1621 62%);
  border-radius: 20px;
  padding: 18px 18px 15px;
  box-shadow: 0 18px 40px -28px rgba(0, 0, 0, .9);
}
.db-kicker { font-size: 10.5px; letter-spacing: .16em; color: var(--db-gold); font-weight: 700; }
.db-title { font-size: 23px; font-weight: 800; letter-spacing: -.02em; margin: 7px 0 5px; }
.db-sub { font-size: 12.5px; color: var(--db-dim); line-height: 1.55; }
.db-pills { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 12px; }
.db-pill {
  font-size: 11.5px; padding: 4px 9px; border-radius: 999px;
  border: 1px solid var(--db-line); background: rgba(255, 255, 255, .04); color: #cfd9e6;
}
.db-pill.gold { background: var(--db-gold); border-color: var(--db-gold); color: #171b21; font-weight: 700; }
.db-jump { display: flex; flex-wrap: wrap; gap: 6px; margin: 10px 0 8px; }
.db-jump-a {
  flex: 1 1 auto; max-width: 246px; box-sizing: border-box;
  display: inline-flex; align-items: center; justify-content: center; gap: 5px;
  font-size: 11.8px; font-weight: 700; letter-spacing: -.01em; white-space: nowrap;
  padding: 7px 11px; border-radius: 999px; text-decoration: none;
  border: 1px solid var(--db-line); background: rgba(255, 255, 255, .05); color: #dbe5f2;
  transition: background .15s, border-color .15s, color .15s;
}
.db-jump-a:hover { background: rgba(231, 188, 85, .12); border-color: rgba(231, 188, 85, .45); color: #f6e9c8; }
.db-jump-a .ic { font-size: 12.5px; line-height: 1; }
.db-strip { display: grid; grid-template-columns: repeat(auto-fit, minmax(208px, 1fr)); gap: 9px; margin: 12px 0 2px; }
.db-mini { border: 1px solid var(--db-line); border-radius: 16px; padding: 10px 13px; background: var(--db-card); }
.db-mini .k { font-size: 10.5px; letter-spacing: .05em; color: var(--db-dim); }
.db-mini .v { font-size: 16px; font-weight: 750; margin-top: 2px; color: #f4f8fd; letter-spacing: -.01em; }
.db-mini .s { font-size: 10.8px; color: var(--db-dim); margin-top: 2px; line-height: 1.4; }
.db-sec { display: flex; align-items: baseline; gap: 8px; margin: 20px 0 9px; }
.db-sec .n { font-size: 15.5px; font-weight: 800; letter-spacing: -.01em; }
.db-sec .h { font-size: 11.5px; color: var(--db-dim); }
.db-card { border: 1px solid var(--db-line); border-radius: 18px; padding: 13px 15px; background: var(--db-card); margin-bottom: 9px; }
.db-card.soft { background: var(--db-card2); }
.db-areas { display: grid; grid-template-columns: repeat(auto-fit, minmax(215px, 1fr)); gap: 9px; }
.db-area {
  border-radius: 16px; padding: 13px 15px;
  background: linear-gradient(150deg, #152233 0%, #0f1621 78%);
  border: 1px solid rgba(120, 170, 255, .16);
}
.db-area .nm { font-size: 11.5px; color: #9fb2cb; letter-spacing: .02em; }
.db-area .now { font-size: 25px; font-weight: 800; margin: 2px 0 1px; }
.db-area .feels { font-size: 11px; color: var(--db-dim); }
.db-area .row { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 8px; }
.db-chip {
  font-size: 10.8px; padding: 2px 7px; border-radius: 999px;
  background: rgba(255, 255, 255, .06); border: 1px solid var(--db-line); color: #c8d4e4;
}
.db-note { font-size: 12px; color: #cdd8e6; line-height: 1.6; }
.db-news-top { display: flex; align-items: center; gap: 7px; margin-bottom: 6px; }
.db-tag {
  font-size: 10px; font-weight: 800; letter-spacing: .05em;
  padding: 2px 7px; border-radius: 6px; color: #14181f; background: var(--db-gold);
}
.db-tag.chem { background: #7fd1b9; }
.db-src { font-size: 10.5px; color: var(--db-dim); }
.db-no { font-size: 10.5px; color: #6f7d92; font-variant-numeric: tabular-nums; }
.db-news-title { font-size: 14.5px; font-weight: 750; line-height: 1.42; letter-spacing: -.01em; }
.db-news-sum { font-size: 12.3px; color: #b7c4d6; line-height: 1.62; margin-top: 5px; }
.db-link { display: inline-block; font-size: 11.5px; color: var(--db-gold); text-decoration: none; margin-top: 7px; }
.db-link:hover { text-decoration: underline; }
.db-stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 9px; }
.db-stat { border: 1px solid var(--db-line); border-radius: 16px; padding: 12px 14px; background: var(--db-card); }
.db-stat .k { font-size: 10.5px; color: var(--db-dim); letter-spacing: .04em; }
.db-stat .v { font-size: 23px; font-weight: 800; margin: 3px 0 2px; letter-spacing: -.02em; }
.db-stat .s { font-size: 11.5px; color: #a9b8cc; }
.db-stat.main { background: linear-gradient(150deg, #17263a 0%, #101722 80%); border-color: rgba(120, 170, 255, .2); }
.db-meta { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 10px; }
.db-alerts { list-style: none; padding: 0; margin: 10px 0 0; }
.db-alerts li { font-size: 12px; color: #d5dfec; line-height: 1.6; padding-left: 15px; position: relative; }
.db-alerts li::before { content: "•"; position: absolute; left: 3px; color: var(--db-gold); }
.db-slot { border: 1px solid var(--db-line); border-radius: 18px; padding: 13px 15px; background: var(--db-card); margin-bottom: 10px; }
.db-slot.empty { border-style: dashed; background: transparent; }
.db-slot-top { display: flex; align-items: center; gap: 7px; margin-bottom: 8px; }
.db-time {
  font-size: 11.5px; font-weight: 800; letter-spacing: .03em; padding: 2px 8px;
  border-radius: 7px; background: rgba(231, 188, 85, .16); color: #f0d79a;
  border: 1px solid rgba(231, 188, 85, .3); font-variant-numeric: tabular-nums;
  white-space: nowrap; flex: none;
}
.db-slot-name { font-size: 12.5px; font-weight: 750; color: #dbe5f2; }
.db-slot-time { font-size: 10.5px; color: #6f7d92; margin-left: auto; flex: none; white-space: nowrap; }
.db-slot-sum { font-size: 12.4px; color: #c2cfdf; line-height: 1.62; margin-bottom: 10px; }
.db-idx-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(148px, 1fr)); gap: 7px; }
.db-idx {
  border: 1px solid var(--db-line); border-radius: 12px; padding: 8px 10px;
  background: rgba(255, 255, 255, .025); display: flex; flex-direction: column; gap: 1px;
}
.db-idx .nm { font-size: 10.8px; color: var(--db-dim); display: flex; flex-direction: column; gap: 2px; }
.db-idx .sub { font-size: 9.5px; color: #67758a; }
.db-idx .val { font-size: 14.5px; font-weight: 750; font-variant-numeric: tabular-nums; }
.db-idx .pct { font-size: 11.5px; font-weight: 700; font-variant-numeric: tabular-nums; }
.db-bf { margin-top: 8px; border-top: 1px solid var(--db-line); padding-top: 7px; }
.db-bf-row { display: flex; align-items: baseline; gap: 8px; font-size: 11.8px; padding: 3px 0; }
.db-bf-row .nm { flex: 1; color: #aab8ca; }
.db-bf-row .val { font-weight: 700; font-variant-numeric: tabular-nums; }
.db-bf-row .delta { font-size: 11px; font-weight: 700; font-variant-numeric: tabular-nums; }
.db-points { list-style: none; padding: 0; margin: 9px 0 0; }
.db-points li { font-size: 11.8px; color: #b9c6d8; line-height: 1.58; padding-left: 12px; position: relative; margin-bottom: 3px; }
.db-points li::before { content: "›"; position: absolute; left: 1px; color: #6f7d92; }
.up { color: var(--db-up); }
.down { color: var(--db-down); }
.flat { color: var(--db-dim); }
.db-empty {
  border: 1px dashed rgba(255, 255, 255, .16); border-radius: 18px;
  padding: 22px 16px; text-align: center; background: rgba(255, 255, 255, .015); margin-bottom: 10px;
}
.db-empty .ic { font-size: 21px; opacity: .75; }
.db-empty .t { font-size: 13px; color: #c6d2e2; margin-top: 7px; font-weight: 650; }
.db-empty .s { font-size: 11px; color: #6f7d92; margin-top: 4px; line-height: 1.5; }
.db-empty-line { font-size: 12px; color: #8b99ad; padding: 4px 0 2px; }
.db-foot { margin-top: 26px; border-top: 1px solid var(--db-line); padding-top: 12px; font-size: 10.8px; color: #66748a; line-height: 1.6; }
.db-cap { font-size: 11px; color: #8b99ad; margin: 4px 0 10px; line-height: 1.5; }
.stTabs [data-baseweb="tab-list"] {
  gap: 3px; background: #0d131d; padding: 4px; border-radius: 999px;
  border: 1px solid var(--db-line); margin-bottom: 12px;
  overflow-x: auto; flex-wrap: nowrap; scrollbar-width: none;
}
.stTabs [data-baseweb="tab-list"]::-webkit-scrollbar { display: none; }
.stTabs [data-baseweb="tab"] { height: auto; padding: 7px 12px; border-radius: 999px; font-size: 12.4px; color: #9aa9bd; white-space: nowrap; }
@media (max-width: 430px) {
  .stTabs [data-baseweb="tab"] { padding: 6px 9px; font-size: 11.6px; }
  .block-container { padding-left: .7rem; padding-right: .7rem; }
  .db-title { font-size: 21px; }
  .db-hero { padding: 16px 14px 13px; }
  .db-jump-a { padding: 6px 9px; font-size: 11px; }
}
.stTabs [aria-selected="true"] { background: rgba(231, 188, 85, .14) !important; color: #f6e9c8 !important; font-weight: 700; }
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] { display: none; }
[data-testid="stImage"] img { border-radius: 16px; border: 1px solid var(--db-line); }
[data-testid="stSelectbox"] label p { font-size: 11.5px !important; color: #8b99ad !important; }
"""


# ---------------------------------------------------------------------------
# 기본 도구
# ---------------------------------------------------------------------------
def md(markup: str) -> None:
    """HTML은 언제나 이 함수 하나를 거쳐 그린다(들여쓰기 코드 블록 방지)."""
    st.markdown(clean_html(markup), unsafe_allow_html=True)


def esc(value) -> str:
    return _html.escape("" if value is None else str(value), quote=True)


def _s(value) -> str:
    if isinstance(value, str):
        return value.strip()
    if value is None:
        return ""
    return str(value).strip()


def _d(value) -> dict:
    return value if isinstance(value, dict) else {}


def _l(value) -> list:
    return value if isinstance(value, list) else []


def trend(pct) -> str:
    """등락 문자열의 부호로 색을 고른다 — 국내 관례대로 상승 빨강·하락 파랑."""
    text = _s(pct)
    if not text:
        return "flat"
    if text[0] in MINUS:
        return "down"
    if text[0] == "+":
        return "up"
    return "flat"


def fmt_min(value) -> str:
    if isinstance(value, bool) or value is None:
        return "—"
    if isinstance(value, (int, float)):
        return f"{value:g}분"
    text = _s(value)
    return text


def clock_text(value) -> str:
    """'2026-11-27 06:46' → '06:46'. 시간만 남겨 카드 머리 줄을 짧게 쓴다."""
    text = _s(value)
    if len(text) >= 5 and text[-3] == ":" and text[-5:-3].isdigit():
        return text[-5:]
    return text


def fmt_day(day_str: str) -> str:
    try:
        d = date.fromisoformat(day_str)
    except ValueError:
        return day_str
    return f"{day_str} ({WEEKDAYS[d.weekday()]})"


def day_label(day_str: str) -> str:
    try:
        d = date.fromisoformat(day_str)
    except ValueError:
        return day_str
    return f"{d.year}년 {d.month}월 {d.day}일 {WEEKDAYS[d.weekday()]}요일"


# ---------------------------------------------------------------------------
# 데이터
# ---------------------------------------------------------------------------
def data_dir() -> Path:
    raw = os.environ.get("BRIEFING_DATA_DIR", "").strip()
    return Path(raw) if raw else DEFAULT_DATA_DIR


def list_days(root: Path) -> list[str]:
    if not root.is_dir():
        return []
    days = []
    for path in root.glob("*.json"):
        try:
            date.fromisoformat(path.stem)
        except ValueError:
            continue
        days.append(path.stem)
    return sorted(set(days), reverse=True)


def load_day(root: Path, day: str) -> tuple[dict, str | None]:
    path = root / f"{day}.json"
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return {}, f"{day}.json 파일을 읽지 못했습니다"
    if not text.strip():
        return {}, "파일이 비어 있습니다"
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return {}, f"JSON 형식 오류 · {exc.msg} (줄 {exc.lineno})"
    if not isinstance(data, dict):
        return {}, "JSON 최상위가 객체가 아닙니다"
    return data, None


def image_file(root: Path, image_path) -> Path | None:
    rel = _s(image_path)
    if not rel:
        return None
    raw = Path(rel)
    candidates = [raw] if raw.is_absolute() else [
        APP_DIR / raw, root / raw, root.parent / raw, root / raw.name,
    ]
    for cand in candidates:
        try:
            if cand.is_file():
                return cand
        except OSError:
            continue
    return None


# ---------------------------------------------------------------------------
# 조각 HTML
# ---------------------------------------------------------------------------
def hero_html(day: str, updated_at: str, is_latest: bool, total: int) -> str:
    pills = []
    if is_latest:
        pills.append('<span class="db-pill gold">최신</span>')
    else:
        pills.append('<span class="db-pill">지난 브리핑</span>')
    pills.append(f'<span class="db-pill">{esc(day_label(day))}</span>')
    pills.append(f'<span class="db-pill">최종 업데이트 {esc(updated_at or "—")}</span>')
    if total:
        pills.append(f'<span class="db-pill">{total}일치 보관</span>')
    return (
        '<div class="db-hero">'
        '<div class="db-kicker">MORNING · COMMUTE · HIGHWAY · MARKETS</div>'
        '<div class="db-title">🗞️ Daily Briefing · 윤정호님</div>'
        '<div class="db-sub">매일 아침 네 가지 브리핑을 한 화면에 모았어요 — 날씨·조간·화학 소식, 출근길, 수원광명고속도로, 지수·국채금리.</div>'
        '<div class="db-pills">' + "".join(pills) + '</div>'
        '</div>'
    )


def shortcuts_html() -> str:
    """헤더 바로 아래 바로가기 알약 한 줄 — 각 앱을 새 탭으로 연다."""
    links = "".join(
        f'<a class="db-jump-a" href="{esc(url)}" target="_blank" rel="noopener noreferrer">'
        f'<span class="ic">{mark}</span>{esc(label)}</a>'
        for mark, label, url in SHORTCUTS
    )
    return f'<div class="db-jump">{links}</div>'


def section_head(mark: str, title: str, hint: str = "") -> str:
    hint_html = f'<span class="h">{esc(hint)}</span>' if hint else ""
    return f'<div class="db-sec"><span class="n">{esc(mark)} {esc(title)}</span>{hint_html}</div>'


def empty_html(title: str, hint: str = "") -> str:
    hint_html = f'<div class="s">{esc(hint)}</div>' if hint else ""
    return (
        '<div class="db-empty">'
        '<div class="ic">🗓️</div>'
        f'<div class="t">{esc(EMPTY_TEXT)}</div>'
        f'<div class="s">{esc(title)}</div>'
        f'{hint_html}'
        '</div>'
    )


def strip_html(items: list[tuple[str, str, str]]) -> str:
    cells = "".join(
        f'<div class="db-mini"><div class="k">{esc(k)}</div>'
        f'<div class="v">{esc(v)}</div><div class="s">{esc(s)}</div></div>'
        for k, v, s in items
    )
    return f'<div class="db-strip">{cells}</div>'


def weather_areas(weather) -> tuple[list[dict], str]:
    """weather 는 {areas:[...], note} 또는 단일 지역 dict, 또는 list."""
    if isinstance(weather, list):
        return [a for a in (_d(x) for x in weather) if a], ""
    block = _d(weather)
    if not block:
        return [], ""
    areas = [a for a in (_d(x) for x in _l(block.get("areas"))) if a]
    note = _s(block.get("note"))
    if areas:
        return areas, note
    return [block], note


def areas_html(areas: list[dict]) -> str:
    cards = []
    for area in areas:
        chips = []
        if _s(area.get("condition")):
            chips.append(f'<span class="db-chip">{esc(area.get("condition"))}</span>')
        if _s(area.get("day")):
            chips.append(f'<span class="db-chip">{esc(area.get("day"))}</span>')
        if _s(area.get("air")):
            chips.append(f'<span class="db-chip">미세먼지 {esc(area.get("air"))}</span>')
        feels = _s(area.get("feels"))
        feels_html = f'<div class="feels">체감 {esc(feels)}</div>' if feels else ""
        cards.append(
            '<div class="db-area">'
            f'<div class="nm">{esc(area.get("name") or "생활권")}</div>'
            f'<div class="now">{esc(area.get("now") or "—")}</div>'
            f'{feels_html}'
            f'<div class="row">{"".join(chips)}</div>'
            '</div>'
        )
    return f'<div class="db-areas">{"".join(cards)}</div>'


def news_html(items: list[dict]) -> str:
    cards = []
    for i, item in enumerate(items, start=1):
        if isinstance(item, str):
            item = {"title": item}
        tag = _s(item.get("tag")) or "조간"
        src = _s(item.get("source"))
        src_html = f'<span class="db-src">{esc(src)}</span>' if src else ""
        title = _s(item.get("title")) or "(제목 없음)"
        summary = _s(item.get("summary"))
        sum_html = f'<div class="db-news-sum">{esc(summary)}</div>' if summary else ""
        url = _s(item.get("url"))
        link = f'<a class="db-link" href="{esc(url)}" target="_blank" rel="noopener">원문 보기 →</a>' if url.startswith("http") else ""
        cards.append(
            '<div class="db-card">'
            '<div class="db-news-top">'
            f'<span class="db-no">{i:02d}</span>'
            f'<span class="db-tag">{esc(tag)}</span>{src_html}'
            '</div>'
            f'<div class="db-news-title">{esc(title)}</div>'
            f'{sum_html}{link}'
            '</div>'
        )
    return "".join(cards)


def chem_html(items: list[dict]) -> str:
    cards = []
    for item in items:
        if isinstance(item, str):
            item = {"title": item}
        cat = _s(item.get("cat")) or _s(item.get("tag")) or "화학"
        src = _s(item.get("source"))
        src_html = f'<span class="db-src">{esc(src)}</span>' if src else ""
        title = _s(item.get("title")) or "(제목 없음)"
        summary = _s(item.get("summary"))
        sum_html = f'<div class="db-news-sum">{esc(summary)}</div>' if summary else ""
        url = _s(item.get("url"))
        link = f'<a class="db-link" href="{esc(url)}" target="_blank" rel="noopener">원문 보기 →</a>' if url.startswith("http") else ""
        cards.append(
            '<div class="db-card soft">'
            '<div class="db-news-top">'
            f'<span class="db-tag chem">{esc(cat)}</span>{src_html}'
            '</div>'
            f'<div class="db-news-title">{esc(title)}</div>'
            f'{sum_html}{link}'
            '</div>'
        )
    return "".join(cards)


def commute_html(commute: dict, weather_text: str) -> str:
    now_min = fmt_min(commute.get("now_min"))
    now_eta = _s(commute.get("now_eta"))
    dep_min = fmt_min(commute.get("depart_0730_min"))
    dep_eta = _s(commute.get("depart_0730_eta"))
    now_sub = f"{esc(now_eta)} 도착 예정" if now_eta else "지금 출발"
    dep_sub = f"{esc(dep_eta)} 도착 예정" if dep_eta else "07:30 출발"
    stats = (
        '<div class="db-stats">'
        f'<div class="db-stat main"><div class="k">지금 출발</div><div class="v">{esc(now_min)}</div><div class="s">{now_sub}</div></div>'
        f'<div class="db-stat"><div class="k">07:30 출발</div><div class="v">{esc(dep_min)}</div><div class="s">{dep_sub}</div></div>'
        '</div>'
    )
    meta = []
    for key in ("distance", "toll", "buffer"):
        if _s(commute.get(key)):
            meta.append(f'<span class="db-chip">{esc(commute.get(key))}</span>')
    if _s(commute.get("source")):
        meta.append(f'<span class="db-chip">{esc(commute.get("source"))}</span>')
    meta_html = f'<div class="db-meta">{"".join(meta)}</div>' if meta else ""
    weather = _s(weather_text) or _s(commute.get("weather"))
    weather_html = f'<div class="db-cap" style="margin:12px 0 0">🌡️ {esc(weather)}</div>' if weather else ""
    alerts = [_s(a) for a in _l(commute.get("alerts")) if _s(a)]
    alerts_html = (
        '<ul class="db-alerts">' + "".join(f"<li>{esc(a)}</li>" for a in alerts) + "</ul>"
        if alerts else ""
    )
    updated = clock_text(commute.get("updated_at"))
    stamp = f'<div class="db-slot-time">{esc(updated)} 기준</div>' if updated else ""
    return (
        '<div class="db-card">'
        '<div class="db-slot-top"><span class="db-time">출근길</span>'
        '<span class="db-slot-name">카카오맵(카카오내비) 자동차 길찾기</span>'
        f'{stamp}</div>'
        f'{stats}{meta_html}{weather_html}{alerts_html}'
        '</div>'
    )


def highway_meta(highway: dict) -> str:
    updated = clock_text(highway.get("updated_at"))
    stamp = f'<div class="db-slot-time">{esc(updated)} 기준</div>' if updated else ""
    return (
        '<div class="db-slot-top"><span class="db-time">지도</span>'
        '<span class="db-slot-name">수원광명고속도로 · 원활/지체/정체</span>'
        f'{stamp}</div>'
    )


def slot_html(time_label: str, name: str, slot: dict) -> str:
    parts = ['<div class="db-slot">']
    updated = clock_text(slot.get("updated_at"))
    stamp = f'<div class="db-slot-time">{esc(updated)}</div>' if updated else ""
    parts.append(
        '<div class="db-slot-top">'
        f'<span class="db-time">{esc(time_label)}</span>'
        f'<span class="db-slot-name">{esc(name)}</span>{stamp}</div>'
    )
    summary = _s(slot.get("summary"))
    if summary:
        parts.append(f'<div class="db-slot-sum">{esc(summary)}</div>')

    indices = _l(slot.get("indices"))
    if indices:
        cells = []
        for item in indices:
            if isinstance(item, str):
                cells.append(f'<div class="db-idx"><span class="nm">{esc(item)}</span></div>')
                continue
            item = _d(item)
            sub = _s(item.get("sub"))
            sub_html = f'<span class="sub">{esc(sub)}</span>' if sub else ""
            pct = _s(item.get("pct"))
            pct_html = f'<span class="pct {trend(pct)}">{esc(pct)}</span>' if pct else ""
            cells.append(
                '<div class="db-idx">'
                f'<span class="nm">{esc(item.get("name") or "지수")}{sub_html}</span>'
                f'<span class="val">{esc(item.get("value") or "—")}</span>'
                f'{pct_html}</div>'
            )
        parts.append(f'<div class="db-idx-grid">{"".join(cells)}</div>')

    bonds = _l(slot.get("bonds_fx"))
    if bonds:
        rows = []
        for item in bonds:
            item = _d(item) if not isinstance(item, str) else {"name": item}
            delta = _s(item.get("delta")) or _s(item.get("change"))
            delta_html = f'<span class="delta {trend(delta)}">{esc(delta)}</span>' if delta else ""
            rows.append(
                '<div class="db-bf-row">'
                f'<span class="nm">{esc(item.get("name") or "—")}</span>'
                f'<span class="val">{esc(item.get("value") or "—")}</span>{delta_html}</div>'
            )
        parts.append(f'<div class="db-bf">{"".join(rows)}</div>')

    points = [_s(p) for p in _l(slot.get("points")) if _s(p)]
    if points:
        parts.append('<ul class="db-points">' + "".join(f"<li>{esc(p)}</li>" for p in points) + "</ul>")
    parts.append('</div>')
    return "".join(parts)


def empty_slot_html(time_label: str, name: str) -> str:
    return (
        '<div class="db-slot empty">'
        '<div class="db-slot-top">'
        f'<span class="db-time">{esc(time_label)}</span>'
        f'<span class="db-slot-name">{esc(name)}</span></div>'
        f'<div class="db-empty-line">{esc(EMPTY_TEXT)}</div>'
        '</div>'
    )


# ---------------------------------------------------------------------------
# 요약 줄
# ---------------------------------------------------------------------------
def latest_slot(markets: dict) -> tuple[str, str, dict] | None:
    for key, time_label, name in reversed(SLOTS):
        slot = _d(markets.get(key))
        if slot:
            return key, f"{time_label} {name}", slot
    return None


def strip_items(day: dict) -> list[tuple[str, str, str]]:
    items: list[tuple[str, str, str]] = []

    morning = _d(day.get("morning"))
    areas, _note = weather_areas(morning.get("weather"))
    if areas:
        value = " · ".join(
            f'{_s(a.get("name"))} {_s(a.get("now"))}'.strip() for a in areas[:2]
        )
        sub = " / ".join(_s(a.get("day")) for a in areas[:2] if _s(a.get("day")))
        items.append(("🌤️ 지금 기온", value or "—", sub or "생활권 날씨"))

    commute = _d(day.get("commute"))
    if commute:
        eta = _s(commute.get("depart_0730_eta"))
        sub = f'07:30 출발 {fmt_min(commute.get("depart_0730_min"))}'
        if eta:
            sub += f" · {eta} 도착"
        items.append(("🚗 출근길", f'지금 {fmt_min(commute.get("now_min"))}', sub))

    markets = _d(day.get("markets"))
    found = latest_slot(markets)
    if found:
        _key, label, slot = found
        indices = [_d(x) for x in _l(slot.get("indices")) if isinstance(x, dict)]
        first = indices[0] if indices else {}
        value = f'{_s(first.get("value"))} {_s(first.get("pct"))}'.strip()
        sub = _s(first.get("name")) or "지수 브리핑"
        items.append((f"📈 {label}", value or "—", sub))
    return items


# ---------------------------------------------------------------------------
# 본문 렌더
# ---------------------------------------------------------------------------
def render_morning(day: dict) -> None:
    morning = _d(day.get("morning"))
    if not morning:
        md(empty_html("아침 브리핑 (날씨 · 조간 · 화학·소재)", "06:35 브리핑이 도착하면 여기에 표시됩니다"))
        return

    areas, note = weather_areas(morning.get("weather"))
    md(section_head("🌤️", "생활권 날씨", "평일 고척동 · 주말 호매실"))
    if areas:
        md(areas_html(areas))
    else:
        md(empty_html("아침 브리핑 (날씨)"))
    if note:
        md(f'<div class="db-card soft"><div class="db-note">🧥 {esc(note)}</div></div>')

    news = [_d(n) if not isinstance(n, str) else {"title": n} for n in _l(morning.get("news"))]
    md(section_head("📰", "조간 주요 뉴스", f"{len(news)}건" if news else "새 소식"))
    if news:
        md(news_html(news))
    else:
        md(empty_html("조간 주요 뉴스"))

    chem = [_d(c) if not isinstance(c, str) else {"title": c} for c in _l(morning.get("chemical"))]
    md(section_head("🧪", "화학 · 소재 소식", "CA · 무기화학 · 반도체 케미칼 · 2차전지"))
    if chem:
        md(chem_html(chem))
    else:
        md(empty_html("화학·소재 업계 소식"))

    memo = morning.get("memo")
    if isinstance(memo, list):
        memo = " / ".join(_s(x) for x in memo if _s(x))
    if _s(memo):
        md(section_head("📝", "오늘 챙길 것"))
        md(f'<div class="db-card"><div class="db-note">{esc(_s(memo))}</div></div>')


def render_commute(day: dict) -> None:
    md(section_head("🚗", "출근길", "카카오맵 기준 · 평일 06:45"))
    commute = _d(day.get("commute"))
    morning = _d(day.get("morning"))
    areas, _ = weather_areas(morning.get("weather"))
    weather_text = " · ".join(
        f'{_s(a.get("name"))} {_s(a.get("now"))}'.strip() for a in areas[:2] if _s(a.get("now"))
    )
    if commute:
        md(commute_html(commute, weather_text))
    else:
        md(empty_html("출근길 교통 (지금 출발 · 07:30 출발)", "주말·휴일이면 이 브리핑은 오지 않습니다"))


def render_highway(day: dict, root: Path) -> None:
    md(section_head("🗺️", "수원광명고속도로", "07:00 지도 캡처 · 막히면 빨강"))
    highway = _d(day.get("highway"))
    if not highway:
        md(empty_html("수원광명고속도로 지도", "07:00 캡처가 도착하면 여기에 표시됩니다"))
        return

    md(f'<div class="db-card soft">{highway_meta(highway)}</div>')
    path = image_file(root, highway.get("image_path"))
    if path is not None:
        try:
            try:
                st.image(str(path), width="stretch")
            except TypeError:  # 구버전 Streamlit
                st.image(str(path), use_container_width=True)
        except Exception as exc:  # noqa: BLE001 - 이미지 파일이 깨져도 앱은 계속
            md(empty_html("지도 이미지를 열지 못했습니다", str(exc)[:120]))
    else:
        md(empty_html(
            "지도 이미지를 찾지 못했습니다",
            f'JSON의 image_path: {_s(highway.get("image_path")) or "(없음)"} · data/images/ 아래에 같은 파일이 있어야 합니다',
        ))
    summary = _s(highway.get("summary"))
    if summary:
        md(f'<div class="db-card"><div class="db-note">{esc(summary)}</div></div>')


def render_markets(day: dict) -> None:
    md(section_head("📈", "지수 · 국채금리", "07:00 모닝 · 17:00 퇴근길 · 21:00 이브닝"))
    markets = _d(day.get("markets"))
    if not markets:
        md(empty_html("지수·국채금리 브리핑 (07시 · 17시 · 21시)", "주말·휴장일에는 오지 않습니다"))
        return
    for key, time_label, name in SLOTS:
        slot = _d(markets.get(key))
        if slot:
            md(slot_html(time_label, name, slot))
        else:
            md(empty_slot_html(time_label, name))


def render_footer(day: str, root: Path) -> None:
    md(
        '<div class="db-foot">'
        f'데이터 · {esc(day)}.json · 매일 브리핑 JSON을 푸시하면 이 화면이 바로 바뀝니다.<br>'
        '출처 · Apple Weather · AirKorea · 연합뉴스 · 카카오맵 · 수원광명고속도로'
        '</div>'
    )


def main() -> None:
    st.set_page_config(
        page_title="Daily Briefing · 윤정호님",
        page_icon="🗞️",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    md(f"<style>{CSS}</style>")

    root = data_dir()
    days = list_days(root)
    if not days:
        md(hero_html(date.today().isoformat(), "", True, 0))
        md(shortcuts_html())
        md(empty_html("브리핑 데이터가 아직 없습니다", f"{root}/YYYY-MM-DD.json 파일을 넣으면 바로 표시됩니다"))
        return

    query_day = ""
    try:
        raw = st.query_params.get("d")
        query_day = raw if isinstance(raw, str) else ""
    except Exception:  # noqa: BLE001 - 구버전/특이 환경에서도 앱은 뜨게
        query_day = ""

    # 세션에 남은 선택(있으면) 또는 URL 날짜(?d=) 또는 최신 날짜. 헤더를 먼저 그려도
    # 선택한 날짜가 바로 반영되도록, 위젯을 그리기 전에 session_state에서 읽는다.
    remembered = st.session_state.get("db_date")
    guess = remembered if isinstance(remembered, str) and remembered in days else (
        query_day if query_day in days else days[0]
    )
    data, error = load_day(root, guess)
    updated_at = _s(data.get("updated_at"))
    md(hero_html(guess, updated_at, guess == days[0], len(days)))
    md(shortcuts_html())

    st.selectbox(
        "날짜",
        options=days,
        index=days.index(guess),
        format_func=fmt_day,
        key="db_date",
        label_visibility="collapsed",
    )

    items = strip_items(data)
    if items:
        md(strip_html(items))
    if error:
        md(empty_html(f"{guess}.json을 읽지 못했습니다", error))
        return

    tab_morning, tab_commute, tab_markets = st.tabs(
        ["🌤️ 아침", "🚗 출근길·지도", "📈 지수·금리"]
    )
    with tab_morning:
        render_morning(data)
    with tab_commute:
        render_commute(data)
        render_highway(data, root)
    with tab_markets:
        render_markets(data)

    render_footer(guess, root)


main()
