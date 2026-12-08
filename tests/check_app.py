"""daily-briefing-app 점검 스크립트.

실행:  python3 tests/check_app.py

확인 항목
  1) 앱 첫 로드 — 최신 날짜(2026-11-29) 자동 선택, 아침 브리핑 6·4건 렌더링,
     출근길·지도·증시는 '아직 도착하지 않았습니다' 대기 표시
  2) 날짜를 2026-11-27로 바꾸면 출근길 41/49분, 지도 이미지 1장, 증시 3슬롯이 뜬다
  3) 빈 JSON·부분 JSON·깨진 JSON·형식이 다른 JSON 날짜도 예외 없이 뜬다
  4) 화면의 모든 HTML에 4칸 이상 들여쓰기(= Markdown 코드 블록)가 없다
  5) HTML은 md() 한 곳으로만 st.markdown에 들어가고 clean_html을 거친다
  6) 제목에 들어온 <script>가 이스케이프된다
  7) 지도 이미지 파일이 없으면 안내 문구로 대체된다
  8) 데이터 폴더가 비면 안내 화면이 뜬다
  9) 샘플 JSON 두 개가 스키마(날짜·섹션·링크)를 지킨다
 10) 요약 줄이 날짜에 맞는 값을 보여 준다
 11) 짧은 시간에 날짜를 다시 골라도 선택이 유지된다
 12) 증시 슬롯의 indices 항목이 문자열이어도 그려진다
 13) data/ 폴더에 날짜 파일만 목록에 오른다(파일명=날짜)
 14) 상단 바로가기 3종(분석앱·저녁선물·주간리포트)이 새 탭 링크로 그려진다
"""

from __future__ import annotations

import ast
import json
import os
import shutil
import sys
import tempfile
import traceback
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from streamlit.testing.v1 import AppTest  # noqa: E402

from html_util import clean_html, has_code_block_indent  # noqa: E402

APP = str(ROOT / "app.py")
EMPTY_TEXT = "아직 오늘 해당 브리핑이 도착하지 않았습니다"
DATA = ROOT / "data"
failures: list[str] = []


def check(name: str, fn) -> None:
    try:
        fn()
        print(f"  ✅ {name}")
    except Exception as exc:  # noqa: BLE001
        failures.append(f"{name}: {exc}")
        print(f"  ❌ {name} — {exc}")
        traceback.print_exc()


# ---------------------------------------------------------------------------
# 도구
# ---------------------------------------------------------------------------
def run_app(data_dir: Path | None = None, day: str | None = None) -> AppTest:
    """데이터 폴더를 바꿔 앱을 한 번 실행한다(없으면 저장소 data/)."""
    if data_dir is None:
        os.environ.pop("BRIEFING_DATA_DIR", None)
    else:
        os.environ["BRIEFING_DATA_DIR"] = str(data_dir)
    at = AppTest.from_file(APP, default_timeout=180)
    at.run()
    if day:
        at.selectbox(key="db_date").set_value(day).run()
    return at


def body(at: AppTest) -> str:
    return " ".join(str(m.value) for m in at.markdown)


def no_exception(at: AppTest) -> None:
    if at.exception:
        raise AssertionError("; ".join(str(e.value) for e in at.exception))
    guard_markdown(at)


def guard_markdown(at: AppTest) -> None:
    for i, element in enumerate(at.markdown):
        text = str(element.value)
        bad = [line for line in text.split("\n")
               if len(line) - len(line.lstrip(" \t")) >= 4]
        if bad:
            sample = " | ".join(line.strip()[:60] for line in bad[:3])
            raise AssertionError(
                f"마크다운 #{i}: 4칸 이상 들여쓰기 {len(bad)}줄 → 코드 블록으로 노출됩니다 ({sample})"
            )
        if "```" in text:
            raise AssertionError(f"마크다운 #{i}: 코드 펜스가 섞였습니다")


def temp_data(files: dict[str, str]) -> Path:
    root = Path(tempfile.mkdtemp(prefix="briefing-"))
    for name, text in files.items():
        (root / f"{name}.json").write_text(text, encoding="utf-8")
    return root


# ---------------------------------------------------------------------------
# 1) 첫 로드
# ---------------------------------------------------------------------------
def latest_day() -> str:
    return max(p.stem for p in DATA.glob("*.json"))


def test_initial_load() -> None:
    at = run_app()
    no_exception(at)
    assert [s.value for s in at.selectbox] == [latest_day()], \
        f"기본 선택 날짜 {[s.value for s in at.selectbox]}"
    assert [t.label for t in at.tabs] == ["🌤️ 아침", "🚗 출근길·지도", "📈 지수·금리"], \
        [t.label for t in at.tabs]
    # 최신 날짜는 무엇이든 아침 브리핑 네 묶음이 떠 있어야 한다
    text = body(at)
    for token in ("Daily Briefing · 윤정호님", "최신", "생활권 날씨",
                  "조간 주요 뉴스", "화학 · 소재 소식", "오늘 챙길 것"):
        assert token in text, f"최신 날짜 화면에 '{token}' 없음"

    # 일요일 표본(11-29)의 상세는 그 날짜를 직접 골라 확인한다
    at = run_app(day="2026-11-29")
    no_exception(at)
    text = body(at)
    for token in ("2026년 11월 29일 일요일",
                  "최종 업데이트 2026-11-29 06:35", f"{len(list(DATA.glob('*.json')))}일치 보관",
                  "생활권 날씨", "울진", "수원 호매실", "3℃", "-2℃",
                  "조간 주요 뉴스", "화학 · 소재 소식", "오늘 챙길 것",
                  "동산약국", "울진군의료원"):
        assert token in text, f"화면에 '{token}' 없음"
    assert text.count('class="db-news-title"') == 10, "조간 6건 + 화학 4건 카드가 아닙니다"
    assert text.count('class="db-tag chem"') == 4, "화학 카드 4건이 아닙니다"
    assert text.count('class="db-no"') == 6, "조간 번호 6개가 아닙니다"
    assert len(at.image) == 0, "일요일인데 지도 이미지가 그려졌습니다"
    assert text.count(EMPTY_TEXT) >= 3, "출근길·지도·증시 대기 표시가 부족합니다"
    assert "카카오맵" not in text.split("출근길 교통")[1][:200], "빈 출근길에 값이 있습니다"


def test_archive_day() -> None:
    at = run_app(day="2026-11-27")
    no_exception(at)
    text = body(at)
    for token in ("지난 브리핑", "2026년 11월 27일 금요일", "최종 업데이트 2026-11-27 21:00",
                  "지금 41분", "07:30 출발 49분", "08:19 도착", "34.7km",
                  "오전 9~12시", "07:00", "모닝", "17:00", "퇴근길", "21:00", "이브닝",
                  "4,915.68", "+4.34%", "755.75", "-0.18%", "미 10년물", "4.89%",
                  "구봉산터널북측"):
        assert token in text, f"11-27 화면에 '{token}' 없음"
    assert len(at.image) == 1, f"지도 이미지 {len(at.image)}장"
    assert text.count('class="db-idx"') >= 13, "지수 칸이 모자랍니다"
    assert text.count('class="db-bf-row"') == 12, "금리·환율 12줄이 아닙니다"
    assert text.count('class="db-points"') == 3, "증시 3슬롯 포인트 목록이 아닙니다"


def test_date_pick_persists() -> None:
    at = run_app(day="2026-11-27")
    at.run()
    no_exception(at)
    assert at.selectbox(key="db_date").value == "2026-11-27", "다시 그려도 선택이 풀렸습니다"
    assert "2026년 11월 27일 금요일" in body(at)


# ---------------------------------------------------------------------------
# 2) 빈·부분·깨진 JSON
# ---------------------------------------------------------------------------
def test_tolerant_render() -> None:
    files = {
        "2026-12-01": "{}",
        "2026-12-02": json.dumps({
            "date": "2026-12-02",
            "morning": None,
            "commute": {},
            "highway": {"image_path": "data/images/없는파일.png"},
            "markets": {"morning_0700": None, "evening_1700": {"summary": "요약만 있는 슬롯"}},
        }, ensure_ascii=False),
        "2026-12-03": "이건 JSON이 아닙니다",
        "2026-12-04": "[1, 2, 3]",
        "2026-12-05": json.dumps({
            "date": "2026-12-05",
            "morning": {"weather": {"areas": "문자열"}, "news": "문자열", "chemical": [1, 2]},
            "commute": {"now_min": "사십일분", "alerts": "문자열"},
            "markets": {"night_2100": {"indices": ["코스피", {"name": None}], "points": "없음"}},
        }, ensure_ascii=False),
        "2026-12-06": "",
        "not-a-date": "{}",
    }
    root = temp_data(files)
    try:
        at = run_app(root)
        no_exception(at)
        # 최신 날짜가 자동 선택된다(not-a-date 는 목록에서 빠진다)
        assert at.selectbox(key="db_date").value == "2026-12-06", at.selectbox(key="db_date").value
        assert [o for o in at.selectbox(key="db_date").options] == [
            "2026-12-06 (일)", "2026-12-05 (토)", "2026-12-04 (금)",
            "2026-12-03 (목)", "2026-12-02 (수)", "2026-12-01 (화)",
        ], at.selectbox(key="db_date").options

        for day in ("2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04", "2026-12-05", "2026-12-06"):
            at.selectbox(key="db_date").set_value(day).run()
            no_exception(at)
            text = body(at)
            assert "Daily Briefing" in text, f"{day}: 헤더가 없습니다"
            if day in ("2026-12-01", "2026-12-03", "2026-12-04", "2026-12-06"):
                assert EMPTY_TEXT in text, f"{day}: 대기 표시가 없습니다"
            if day == "2026-12-03":
                assert "JSON 형식 오류" in text, "깨진 JSON 안내가 없습니다"
            if day == "2026-12-04":
                assert "JSON 최상위가 객체가 아닙니다" in text
            if day == "2026-12-06":
                assert "파일이 비어 있습니다" in text
            if day == "2026-12-02":
                assert "요약만 있는 슬롯" in text
                assert "지도 이미지를 찾지 못했습니다" in text
                assert "출근길 교통" in text  # 빈 commute 는 대기 카드
            if day == "2026-12-05":
                assert "코스피" in text and "없음" not in text.split("지수 · 국채금리")[-1][:30]
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_escape_html() -> None:
    root = temp_data({
        "2026-12-07": json.dumps({
            "date": "2026-12-07",
            "morning": {
                "news": [{"title": "<script>alert(1)</script>", "summary": "<b>굵게</b>",
                          "tag": "<i>x</i>", "url": "javascript:alert(1)"}],
                "memo": '<img src=x onerror=alert(2)>',
            },
        }, ensure_ascii=False),
    })
    try:
        at = run_app(root)
        no_exception(at)
        text = body(at)
        assert "<script>" not in text, "script 태그가 그대로 들어갔습니다"
        assert "&lt;script&gt;" in text, "제목이 이스케이프되지 않았습니다"
        assert "<img src=x" not in text, "memo가 이스케이프되지 않았습니다"
        assert 'href="javascript:alert(1)"' not in text, "javascript: 링크가 살아 있습니다"
        assert "<b>굵게</b>" not in text, "요약의 태그가 살아 있습니다"
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_no_data_dir() -> None:
    root = Path(tempfile.mkdtemp(prefix="briefing-empty-"))
    try:
        at = run_app(root)
        no_exception(at)
        text = body(at)
        assert "브리핑 데이터가 아직 없습니다" in text, text[:200]
        assert not at.tabs, "데이터가 없는데 탭이 그려졌습니다"
    finally:
        shutil.rmtree(root, ignore_errors=True)


# ---------------------------------------------------------------------------
# 3) HTML 들여쓰기·단일 통로
# ---------------------------------------------------------------------------
def test_html_indent_guard_unit() -> None:
    broken = ('\n    <div class="db-card">\n'
              '      <div class="db-news-title">제목</div>\n'
              '    </div>')
    assert has_code_block_indent(broken), "4칸 들여쓰기를 잡지 못했습니다"
    fixed = clean_html(broken)
    assert not has_code_block_indent(fixed), fixed
    assert fixed.split("\n")[1].startswith('<div class="db-card">')
    assert "<pre" not in fixed and "<code" not in fixed

    assert not has_code_block_indent(clean_html("\n\t<div>x</div>\n\t\t<b>y</b>"))
    gentle = "\n <div>\n   <b>x</b>\n </div>"
    assert clean_html(gentle) == gentle, "1~3칸 들여쓰기는 그대로 두어야 합니다"
    assert clean_html("    plain text") == "    plain text", "HTML이 아닌 문자열을 건드렸습니다"
    assert clean_html("") == ""


def test_html_indent_guard_sources() -> None:
    src = (ROOT / "app.py").read_text(encoding="utf-8")
    assert "st.markdown(clean_html(markup), unsafe_allow_html=True)" in src, \
        "md()가 clean_html을 거치지 않습니다"
    tree = ast.parse(src)
    raw_calls = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if (isinstance(func, ast.Attribute) and func.attr == "markdown"
                and isinstance(func.value, ast.Name) and func.value.id == "st"
                and any(k.arg == "unsafe_allow_html" for k in node.keywords)):
            raw_calls.append(node.lineno)
    assert len(raw_calls) == 1, f"md() 밖에서 HTML을 직접 st.markdown에 넘깁니다: 줄 {raw_calls}"


def test_rendered_html_has_no_code_block() -> None:
    for day in (None, "2026-11-27"):
        at = run_app(day=day)
        no_exception(at)  # guard_markdown 이 모든 마크다운을 검사한다
        text = body(at)
        assert 'class="db-hero"' in text, "히어로 HTML이 없습니다"
        for line in text.split("\n"):
            if "<div" in line or "<span" in line:
                assert not line.startswith(" "), f"태그가 공백으로 시작합니다: {line[:60]}"


# ---------------------------------------------------------------------------
# 4) 요약 줄·샘플 데이터
# ---------------------------------------------------------------------------
def test_summary_strip() -> None:
    at = run_app(day="2026-11-29")
    text = body(at)
    assert "울진 3℃ · 수원 호매실 -2℃" in text, "11-29 요약 기온이 없습니다"
    assert text.count('class="db-mini"') == 1, "일요일 요약 줄은 날씨 한 칸이어야 합니다"

    at = run_app(day="2026-11-27")
    text = body(at)
    assert "지금 41분" in text and "07:30 출발 49분 · 08:19 도착" in text, "출근길 요약이 없습니다"
    assert text.count('class="db-mini"') == 3, "평일 요약 줄은 세 칸이어야 합니다"
    assert "755.75 -0.18%" in text, "증시 요약이 없습니다"
    assert "코스피200 야간선물" in text


def test_sample_files() -> None:
    sunday = json.loads((DATA / "2026-11-29.json").read_text(encoding="utf-8"))
    assert sunday["date"] == "2026-11-29" and sunday["updated_at"].startswith("2026-11-29")
    morning = sunday["morning"]
    assert len(morning["news"]) == 6 and len(morning["chemical"]) == 4
    assert len(morning["weather"]["areas"]) == 2
    assert {a["name"] for a in morning["weather"]["areas"]} == {"울진", "수원 호매실"}
    for area in morning["weather"]["areas"]:
        for key in ("now", "feels", "day", "condition", "air"):
            assert area.get(key), f"날씨 {area['name']} {key} 없음"
    for item in morning["news"] + morning["chemical"]:
        for key in ("title", "summary"):
            assert item.get(key), f"{item} 의 {key} 없음"
        if item.get("url"):
            assert item["url"].startswith("https://"), item["url"]
    assert morning["memo"], "메모가 비었습니다"
    for section in ("commute", "highway", "markets"):
        assert sunday[section] is None, f"일요일 {section} 는 null 이어야 합니다"

    friday = json.loads((DATA / "2026-11-27.json").read_text(encoding="utf-8"))
    commute = friday["commute"]
    assert isinstance(commute["now_min"], int) and isinstance(commute["depart_0730_min"], int)
    assert commute["alerts"] and all(isinstance(a, str) for a in commute["alerts"])
    highway = friday["highway"]
    assert (ROOT / highway["image_path"]).is_file(), f"{highway['image_path']} 가 없습니다"
    assert highway["summary"] and highway["updated_at"]
    markets = friday["markets"]
    assert set(markets) == {"morning_0700", "evening_1700", "night_2100"}
    for key, slot in markets.items():
        for field in ("summary", "indices", "bonds_fx", "points"):
            assert field in slot, f"{key} 에 {field} 없음"
        assert slot["summary"] and slot["indices"] and slot["points"], key
        for row in slot["indices"]:
            assert row.get("name") and row.get("value"), row
        for row in slot["bonds_fx"]:
            assert row.get("name") and "value" in row, row
    assert (DATA / "2026-11-29.json").is_file()


def test_dates_listed() -> None:
    days = sorted(p.stem for p in DATA.glob("*.json"))
    for sample in ("2026-11-27", "2026-11-29"):
        assert sample in days, f"표본 날짜 {sample} 가 없습니다: {days}"
    for day in days:
        date.fromisoformat(day)
    assert days == sorted(days), days


def test_clean_markup_by_line() -> None:
    """화면 HTML 조각을 줄 단위로 훑어 들여쓰기 사고를 재현 확인한다."""
    at = run_app(day="2026-11-27")
    no_exception(at)
    for element in at.markdown:
        text = str(element.value)
        if "<style>" in text:
            continue
        for line in text.split("\n"):
            if line.strip().startswith("<") and line.startswith(" "):
                raise AssertionError(f"태그 줄이 공백으로 시작합니다: {line[:70]}")


def test_shortcuts_bar() -> None:
    """헤더 바로 아래 바로가기 3종 — 링크·라벨·새 탭 속성."""
    expected = (
        ("종목·지수 분석", "https://mplitl03-stock-card-app-app-9xgj9l.streamlit.app"),
        ("저녁 선물 예측", "https://claude.ai/artifact/EgnUmsSwjDZ7pNH1xMrBHu"),
        ("주간 리포트", "https://claude.ai/artifact/F8XGY9cHcpd8N3QXvQeJ8q"),
    )
    for at in (run_app(), run_app(day="2026-11-27")):
        no_exception(at)
        text = body(at)
        jump = [str(m.value) for m in at.markdown if 'class="db-jump"' in str(m.value)]
        assert len(jump) == 1, "바로가기 블록이 하나가 아닙니다"
        bar = jump[0]
        assert bar.count('class="db-jump-a"') == 3, "바로가기 알약이 3개가 아닙니다"
        assert bar.count('target="_blank" rel="noopener noreferrer"') == 3
        for label, url in expected:
            assert f'href="{url}"' in bar, f"{url} 링크가 없습니다"
            assert label in bar, f"'{label}' 라벨이 없습니다"
        assert "\n" not in bar, "바로가기 HTML이 여러 줄로 쪼개졌습니다"
        # 헤더 다음, 날짜 선택기 앞에 온다
        assert text.index('class="db-hero"') < text.index('class="db-jump"')

    # 데이터가 없어도 바로가기는 뜬다
    root = temp_data({})
    try:
        at = run_app(root)
        no_exception(at)
        assert body(at).count('class="db-jump-a"') == 3, "데이터 없는 화면에 바로가기가 없습니다"
    finally:
        shutil.rmtree(root, ignore_errors=True)


def main() -> int:
    print("daily-briefing-app 점검 시작")
    check("첫 로드(최신 날짜·아침 브리핑·대기 표시)", test_initial_load)
    check("지난 날짜(2026-11-27) 전체 브리핑", test_archive_day)
    check("날짜 선택 유지", test_date_pick_persists)
    check("빈·부분·깨진 JSON 날짜", test_tolerant_render)
    check("HTML 이스케이프", test_escape_html)
    check("데이터 없는 폴더", test_no_data_dir)
    check("🧱 들여쓰기 가드(clean_html 단위)", test_html_indent_guard_unit)
    check("🧱 들여쓰기 가드(소스 단일 통로)", test_html_indent_guard_sources)
    check("🧱 들여쓰기 가드(실제 렌더링)", test_rendered_html_has_no_code_block)
    check("🧱 들여쓰기 가드(태그 줄)", test_clean_markup_by_line)
    check("요약 줄", test_summary_strip)
    check("샘플 JSON 스키마", test_sample_files)
    check("데이터 폴더 날짜 목록", test_dates_listed)
    check("상단 바로가기 3종", test_shortcuts_bar)
    print()
    if failures:
        print(f"실패 {len(failures)}건")
        for item in failures:
            print(" -", item)
        return 1
    print("모든 점검 통과")
    return 0


if __name__ == "__main__":
    sys.exit(main())
