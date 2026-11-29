# 🗞️ Daily Briefing · 윤정호님

매일 아침 자동으로 오는 네 가지 브리핑을 아이폰·갤럭시 탭에서 한 화면에 모아 보는 전용 웹앱입니다.

| 브리핑 | 시각 | 보이는 곳 |
|---|---|---|
| 🌤️ 아침 (생활권 날씨 · 조간 뉴스 · 화학·소재) | 06:35 | 탭 1 |
| 🚗 출근길 (카카오맵 기준 지금/07:30 출발) | 06:45 | 탭 2 |
| 🗺️ 수원광명고속도로 지도 | 07:00 | 탭 2 |
| 📈 지수 · 국채금리 (07:00 · 17:00 · 21:00) | 07·17·21시 | 탭 3 |

데이터베이스는 없습니다. **`data/YYYY-MM-DD.json` 한 파일 + `data/images/` 이미지**만 있으면 되고,
브리핑을 만드는 쪽이 그날 JSON을 GitHub에 푸시하면 Streamlit Cloud가 새 파일을 그대로 읽어 화면에 띄웁니다.

## 화면

- 상단: 앱 제목, **날짜 선택 드롭다운**(최신 날짜 자동 선택, 이전 날짜 아카이브 열람), 최종 업데이트 시각, 보관 일수
- 그 아래 **한 줄 요약**: 지금 기온 / 출근길 소요 / 최신 지수 (그날 도착한 것만 표시)
- 탭 3개: `🌤️ 아침` · `🚗 출근길·지도` · `📈 지수·금리`
- 아직 도착하지 않은 섹션은 `아직 오늘 해당 브리핑이 도착하지 않았습니다` 로 대기 표시
- 다크 테마(`#0b0f17`), 아이폰 390px ~ 태블릿 1040px까지 반응형

## 폴더 구조

```
daily-briefing-app/
├─ app.py                 # 화면 전체(렌더링·데이터 읽기)
├─ html_util.py           # clean_html — Markdown 코드 블록(4칸 들여쓰기) 방지
├─ requirements.txt
├─ .streamlit/config.toml # 다크 테마
├─ data/
│  ├─ 2026-11-27.json     # 샘플: 금요일 하루 전체(아침·출근길·지도·증시 3회)
│  ├─ 2026-11-29.json     # 샘플: 일요일 아침 브리핑(울진·호매실 날씨, 조간 6건, 화학 4건)
│  └─ images/
│     └─ highway-2026-11-27-0704.png
└─ tests/check_app.py     # AppTest 점검 13종
```

## 실행

```bash
pip install -r requirements.txt
streamlit run app.py
```

테스트:

```bash
python3 tests/check_app.py     # 모든 점검 통과 → exit 0
```

## 데이터 형식 (`data/YYYY-MM-DD.json`)

하루치 파일 하나에 네 섹션이 모두 들어갑니다. 없는 섹션은 `null` 이거나 아예 빼도 됩니다.

```json
{
  "date": "2026-11-30",
  "updated_at": "2026-11-30 07:00",
  "morning": {
    "weather": {
      "areas": [
        {"name": "고척동", "now": "9℃", "feels": "7℃", "day": "낮 16℃",
         "condition": "맑음", "air": "좋음 (PM10 27 · PM2.5 13)"},
        {"name": "호매실동", "now": "7℃", "feels": "6℃", "day": "낮 16℃",
         "condition": "대체로 맑음", "air": "보통"}
      ],
      "note": "오전 11시~오후 2시 약한 가랑비 가능성 — 작은 우산"
    },
    "news": [
      {"tag": "정책", "title": "제목", "summary": "두세 줄 요약",
       "source": "연합뉴스", "url": "https://..."}
    ],
    "chemical": [
      {"cat": "CA", "title": "제목", "summary": "요약", "source": "선시스", "url": "https://..."}
    ],
    "memo": "오늘 챙길 것 한두 줄"
  },
  "commute": {
    "updated_at": "2026-11-30 06:46",
    "now_min": 41, "now_eta": "07:27",
    "depart_0730_min": 49, "depart_0730_eta": "08:19",
    "weather": "호매실 8℃(체감 6℃) · 고척동 9℃(체감 7℃)",
    "alerts": ["수원광명고속도로~소하IC~금천IC 원활", "오전 빗방울 — 작은 우산"],
    "distance": "34.7km", "toll": "통행료 약 2,300원", "buffer": "08:40 기준 약 21분 여유",
    "source": "카카오맵 · 카카오내비"
  },
  "highway": {
    "updated_at": "2026-11-30 07:04",
    "image_path": "data/images/highway-2026-11-30-0704.png",
    "summary": "광명 방향 구봉산터널북측~남군포IC만 정체, 나머지는 원활"
  },
  "markets": {
    "morning_0700": {
      "updated_at": "07:00",
      "summary": "한 문단 요약",
      "indices": [
        {"name": "코스피", "sub": "15:30 마감", "value": "4,915.68", "pct": "+4.34%"}
      ],
      "bonds_fx": [
        {"name": "미 10년물", "value": "4.89%", "delta": "+4.9bp"},
        {"name": "원/달러", "value": "1,334.7~1,335.9원", "delta": "-2~3원"}
      ],
      "points": ["수급: 외국인 +1조 1,298억", "오늘 밤 조기 폐장 23:30~03:00"]
    },
    "evening_1700": {"summary": "...", "indices": [], "bonds_fx": [], "points": []},
    "night_2100": {"summary": "...", "indices": [], "bonds_fx": [], "points": []}
  }
}
```

규칙 몇 가지.

- `date` 파일명과 같은 날짜. `updated_at` 은 그 파일을 마지막으로 고친 시각(`YYYY-MM-DD HH:MM`).
- `pct`/`delta` 의 **부호**로 색이 정해집니다 — `+` 빨강(상승), `-` 파랑(하락), 없으면 회색.
  국내 관례를 따르므로 미국 지수도 상승이 빨강입니다.
- `image_path` 는 **앱 폴더 기준 상대경로**(`data/images/...`). 파일이 없으면 화면은 안내 문구로 대체되니 푸시를 빠뜨려도 앱이 깨지지 않습니다.
- 링크(`url`)는 `https://` 만 실제 링크로 그립니다. 나머지 문자열은 모두 이스케이프되어 HTML로 해석되지 않습니다.
- 주말·휴장일처럼 오지 않는 브리핑은 `null` 로 두면 됩니다(예: 일요일의 `commute`·`highway`·`markets`).

### 같은 날 파일에 이어 쓰기

브리핑이 하루에 여러 번 오므로, 스케줄 작업은 **기존 파일을 읽어 해당 섹션만 바꿔 다시 쓰는** 방식(JSON merge)이 맞습니다.

```python
import json
from pathlib import Path

path = Path("data/2026-11-30.json")
day = json.loads(path.read_text("utf-8")) if path.exists() else {"date": "2026-11-30"}
day["commute"] = {...}                 # 이번 브리핑 섹션만 교체
day["updated_at"] = "2026-11-30 06:46"
path.write_text(json.dumps(day, ensure_ascii=False, indent=2), "utf-8")
```

지도 이미지는 `data/images/` 에 날짜·시각을 붙여 저장하고 `highway.image_path` 로 가리킵니다.

## 배포 (Streamlit Community Cloud)

1. GitHub 저장소 `mplitl03/daily-briefing` 의 `main` 브랜치에 이 폴더를 푸시.
2. [share.streamlit.io](https://share.streamlit.io) → **New app** → 저장소 `mplitl03/daily-briefing`,
   Branch `main`, Main file path `app.py` → Deploy.
3. 나온 주소를 아이폰 Safari에서 열고 **공유 → 홈 화면에 추가** 하면 앱처럼 뜹니다.
   갤럭시 탭은 Chrome에서 열고 **홈 화면에 추가**.
4. JSON을 푸시하면 Streamlit이 파일 변경을 감지해 다시 그립니다. 화면이 그대로면 앱 우측 상단
   `⋮ → Reboot app` 한 번.

특정 날짜를 바로 열려면 주소 뒤에 `?d=2026-11-30` 을 붙입니다(브리핑 문자에서 링크로 쓸 때).

## 설계 메모

- **HTML은 `md()` 한 곳으로만** `st.markdown` 에 들어가고, 그 안에서 `clean_html()` 이 줄 앞 4칸 이상
  들여쓰기를 걷어 냅니다. Markdown은 4칸 들여쓴 줄을 코드 블록으로 읽어 태그를 글자로 찍어 버리기
  때문입니다(stock-card-app 2026-11-29 사고). `tests/check_app.py` 가 화면의 모든 마크다운을 훑어 확인합니다.
- 파일을 읽지 못하거나 JSON이 깨져도 앱은 뜨고, 그 날짜 카드에 오류 한 줄만 보여 줍니다.
  브리핑 JSON을 만드는 쪽이 실수해도 화면 전체가 죽지 않게 한 선택입니다.
- 요약 줄은 그날 도착한 섹션만 보여 줍니다(일요일이면 날씨 한 칸).
- 이미지·JSON은 푸시 크기를 위해 지도 한 장 300~500KB 정도를 권장합니다.
