"""Export the verified Tokyo Space Tamnik restaurant dataset to an Excel-friendly
UTF-8 (with BOM) CSV file."""

import csv
import json
import math
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_PATH = os.path.join(BASE_DIR, "data", "tokyo_restaurants.json")
CSV_PATH = os.path.join(BASE_DIR, "tokyo_restaurants.csv")

VERDICT_WEIGHT = {
    "revisited": 100,
    "will_revisit": 90,
    "want_again": 82,
    "recommended": 72,
    "mixed": 45,
    "disappointed": 10,
}
BGM_BONUS = {
    "epic_non_donguri": 10,
    "original_donguri": 6,
    "normal_other": 0,
    "variant_donguri": -4,
    "dark_donguri": -25,
}


def rec_score(v: dict) -> float:
    hof_b = 22 if v.get("isHof") else 0
    zone = v.get("zone", "corridor")
    route_b = -15 if zone == "suburb" else (2 if zone == "corridor" else 12)
    views = v.get("totalViews") or v.get("views") or 0
    view_b = min(math.log10(views + 1) * 2.5, 16)
    return (
        VERDICT_WEIGHT.get(v.get("verdict", ""), 60)
        + BGM_BONUS.get(v.get("bgmStatus", ""), 0)
        + hof_b
        + route_b
        + (v.get("sentimentScore", 70) * 0.35)
        + view_b
    )


def main():
    with open(DATA_PATH, encoding="utf-8") as f:
        data = json.load(f)

    venues = sorted(data["venues"], key=rec_score, reverse=True)

    headers = [
        "권역",
        "가게명",
        "장르",
        "말차여부",
        "유튜버 평가",
        "족보 공식 픽",
        "유튜버 평점",
        "동그리 브금 판독",
        "댓글 여론(%)",
        "여론 등급",
        "가까운 거점",
        "거점 거리(km)",
        "센소지(km)",
        "하라주쿠(km)",
        "신주쿠(km)",
        "해리포터/네리마(km)",
        "루트 참고",
        "대표 메뉴",
        "영업시간",
        "주소",
        "방문 팁",
        "유튜버 소개 요약",
        "베스트 시청자 댓글",
        "쇼츠 수",
        "총 조회수",
        "대표 쇼츠 링크",
        "구글맵 링크",
        "위도",
        "경도",
    ]

    with open(CSV_PATH, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(headers)
        for v in venues:
            dists = v.get("dists", {})
            top_comments = " | ".join(
                f"{c.get('author', '')} (👍{c.get('likes', 0)}): {c.get('text', '')}"
                for c in v.get("topComments", [])[:3]
            )
            rating = f"{v['explicitRating']}/5" if v.get("explicitRating") else ""
            writer.writerow([
                v.get("zoneLabel", ""),
                v.get("storeName", ""),
                v.get("genre", ""),
                "Y" if v.get("isMatcha") else "",
                v.get("verdictLabel", ""),
                "Y" if v.get("isHof") else "",
                rating,
                v.get("bgmLabel", ""),
                v.get("sentimentScore", ""),
                v.get("sentimentTier", ""),
                v.get("nearestHubName", ""),
                v.get("nearestKm", ""),
                dists.get("sensoji", ""),
                dists.get("harajuku", ""),
                dists.get("shinjuku", ""),
                dists.get("nerima", ""),
                v.get("routeNote", ""),
                v.get("menu", ""),
                v.get("hours", ""),
                v.get("address", ""),
                ", ".join(v.get("tips", [])),
                v.get("summary", ""),
                top_comments,
                v.get("shortsCount", 1),
                v.get("totalViews") or v.get("views") or 0,
                v.get("youtubeUrl", ""),
                v.get("googleMapsUrl", ""),
                round(v.get("lat", 0.0), 5),
                round(v.get("lng", 0.0), 5),
            ])

    print(f"Exported {len(venues)} venues -> {CSV_PATH}")


if __name__ == "__main__":
    main()
