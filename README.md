# 공간 탐닉 · 도쿄 맛집 루트 가이드 (Space Tamnik Tokyo Guide)

🌐 **웹사이트 바로가기 (GitHub Pages)**: https://iyheh.github.io/tokyo-tamnik-map/

YouTube 채널 **공간 탐닉 (Space Tamnik)** 의 `Tokyo` 공개 재생목록(330편)을 **공식 YouTube Data API v3**(`playlistItems`, `videos`, `commentThreads`)로 수집·분석하고, **일본 국토지리원(GSI) 공식 주소 API**(`msearch.gsi.go.jp`)로 좌표를 매핑해 만든 도쿄 여행 동선(센소지 · 하라주쿠 · 신주쿠 · 네리마 해리포터 스튜디오) 맞춤 맛집 지도 & 비교표 패키지입니다.

## 바로 사용하기

1. 압축을 푼 뒤 **`index.html`** 파일을 브라우저(Chrome / Safari / Edge)로 더블클릭해 열거나 상단 **GitHub Pages 링크**로 접속하면 바로 사용할 수 있습니다.
   - **실제 도로·건물 지도 (별도 API 키 불필요)**: Leaflet 기반으로 **도로·건물 (Esri World Street Map)**, **OSM 상세 (OpenStreetMap)**, **일본 지도 (일본 국토지리원 담색지도)** 3가지 무료 지도를 버튼 하나로 전환할 수 있으며, 도쿄 5대 전철 노선·4대 거점 루트선·183개 맛집 핀·GPS 내 위치(`📍`)가 함께 표시됩니다.
   - 인터넷이 없는 완전 오프라인 환경에서도 로컬 번들(`assets/`) 덕분에 핀·전철 노선·표 비교·카드·동그리 브금 판독·찜 목록 저장이 모두 정상 작동합니다(배경 지도 타일·쇼츠·구글맵 이동만 인터넷 필요).
   - 기본 **라이트 모드**이며, 상단의 **`🌙 다크` / `☀️ 라이트`** 버튼으로 테마(지도 다크 필터 포함)를 전환할 수 있습니다.
2. 엑셀(Excel)이나 구글 시트에서 표로 편집·필터링하려면 **`tokyo_restaurants.csv`** (UTF-8 BOM 인코딩)를 바로 여시면 한글·일본어가 깨지지 않습니다.

## 구성 파일

- `index.html`: 실제 도로·건물 지도(Leaflet) + 비교표 + 카드 웹앱 (183개 맛집 + 13개 족보정리 쇼츠 내장, 모바일 최적화)
- `assets/leaflet.js`, `assets/leaflet.css`: 로컬 번들 Leaflet 1.9.4 지도 엔진
- `assets/tailwindcss.min.js`: 로컬 번들 스타일 엔진
- `tokyo_restaurants.csv`: 엑셀/구글 시트용 전체 183개 맛집 비교표 (권역, 장르, 평가, 족보 픽, 동그리 브금 판독, 댓글 여론, 4대 거점별 거리, 메뉴, 영업시간, 쇼츠/구글맵 링크)
- `data/tokyo_restaurants.json`: 정제·통합된 도쿄 및 근교 183개 맛집 데이터셋
- `data/geocode_cache.json`: 291개 단일 가게 쇼츠 좌표 캐시
- `data/youtube_official.json`: 공식 YouTube Data API v3로 수집한 330편 영상·설명·댓글 원본 JSON (API 키 미포함)
- `scripts/fetch_youtube_official.py`: 공식 YouTube Data API v3 수집 스크립트 (`YOUTUBE_API_KEY` 환경변수 사용)
- `scripts/process_and_geocode.py`: 메타데이터 파싱, 중복 쇼츠 통합, 시그니처 평가 & 댓글 기반 동그리 브금 판독, 4대 거점 거리 계산, 지오코딩 스크립트
- `scripts/tokyo_geo_layers.py`: 5개 핵심 도쿄 전철 노선 및 주요 역 좌표 데이터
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
