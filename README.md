# 공간 탐닉 · 도쿄 맛집 루트 가이드 (Space Tamnik Tokyo Guide)

🌐 **웹사이트 바로가기 (GitHub Pages)**: https://iyheh.github.io/tokyo-tamnik-map/

YouTube 채널 **공간 탐닉 (Space Tamnik)** 의 `Tokyo` 공개 재생목록(330편)을 **공식 YouTube Data API v3**(`playlistItems`, `videos`, `commentThreads`)로 수집·분석하고, **일본 국토지리원(GSI) 공식 주소 API**(`msearch.gsi.go.jp`)로 좌표를 매핑해 만든 도쿄 여행 동선(센소지 · 하라주쿠 · 신주쿠 · 네리마 해리포터 스튜디오) 맞춤 맛집 지도 & 비교표 패키지입니다.

## 바로 사용하기

1. 압축을 푼 뒤 **`index.html`** 파일을 브라우저(Chrome / Safari / Edge)로 더블클릭해 열면 **별도 서버나 인터넷 없이 오프라인으로도** 지도 · 표 · 카드 뷰, 필터, 동그리 브금 판독, 찜 목록 저장이 바로 동작합니다.
   - 상단의 **`🌙 다크` / `☀️ 라이트`** 버튼으로 테마를 전환할 수 있습니다.
   - 각 가게의 **YouTube 쇼츠** / **구글맵 길찾기** 버튼은 인터넷 연결 시 바로 해당 페이지로 이동합니다.
2. 엑셀(Excel)이나 구글 시트에서 표로 편집·필터링하려면 **`tokyo_restaurants.csv`** (UTF-8 BOM 인코딩)를 바로 여시면 한글·일본어가 깨지지 않습니다.

## 구성 파일

- `index.html`: 오프라인 독립 실행 가능한 도쿄 맛집 지도 · 비교표 · 카드 웹앱 (183개 맛집 + 13개 족보정리 쇼츠 내장)
- `assets/tailwindcss.min.js`: 오프라인 실행용 로컬 스타일 번들
- `tokyo_restaurants.csv`: 엑셀/구글 시트용 전체 183개 맛집 비교표 (권역, 장르, 평가, 족보 픽, 동그리 브금 판독, 댓글 여론, 4대 거점별 거리, 메뉴, 영업시간, 쇼츠/구글맵 링크)
- `data/tokyo_restaurants.json`: 정제·통합된 도쿄 및 근교 183개 맛집 데이터셋
- `data/geocode_cache.json`: 291개 단일 가게 쇼츠 좌표 캐시
- `data/youtube_official.json`: 공식 YouTube Data API v3로 수집한 330편 영상·설명·댓글 원본 JSON (API 키 미포함)
- `scripts/fetch_youtube_official.py`: 공식 YouTube Data API v3 수집 스크립트 (`YOUTUBE_API_KEY` 환경변수 사용)
- `scripts/process_and_geocode.py`: 메타데이터 파싱, 중복 쇼츠 통합, 시그니처 평가 & 댓글 기반 동그리 브금 판독, 4대 거점 거리 계산, 지오코딩 스크립트
- `scripts/tokyo_geo_layers.py`: 도쿄만·스미다강·주요 공원 및 5개 핵심 전철 노선 벡터 좌표 데이터
- `scripts/build_html.py`: 정제 JSON을 `index.html`에 주입하는 빌드 스크립트
- `scripts/export_csv.py`: 정제 JSON을 엑셀용 `tokyo_restaurants.csv`로 내보내는 스크립트

## 데이터 재가공 / 최신 갱신 방법

원본 데이터(`data/youtube_official.json`)로 분류 기준이나 웹앱만 다시 빌드할 때(API 키 불필요):

```bash
python3 scripts/process_and_geocode.py
python3 scripts/build_html.py
python3 scripts/export_csv.py
```

유튜브 재생목록에서 최신 영상을 다시 수집할 때(공식 YouTube Data API v3 키 필요):

```bash
export YOUTUBE_API_KEY="YOUR_YOUTUBE_DATA_API_V3_KEY"
python3 scripts/fetch_youtube_official.py
python3 scripts/process_and_geocode.py
python3 scripts/build_html.py
python3 scripts/export_csv.py
```
