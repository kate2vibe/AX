"""외부 리뷰 데이터 제공 API 연동. 원본 이용 권한 범위에서만 호출한다."""
import json
import os
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from place_workflow import map_link


ACTOR_URL = "https://api.apify.com/v2/actors/delicious_zebu~naver-place-reviews-scraper/run-sync-get-dataset-items"
PROVIDER_URL = "https://apify.com/delicious_zebu/naver-place-reviews-scraper"
MAX_REVIEWS = 40
MAX_PLACES = 3
MAX_COST_USD = 0.50


def provider_ready():
    return bool(os.getenv("APIFY_API_TOKEN"))


def collect_reviews(query, maximum):
    query = query.strip()
    if not query:
        raise ValueError("매장 이름, 주소 또는 네이버플레이스 URL을 입력하세요.")
    maximum = int(maximum)
    if not 1 <= maximum <= MAX_REVIEWS:
        raise ValueError(f"수집 개수는 1~{MAX_REVIEWS}개로 설정하세요.")
    token = os.getenv("APIFY_API_TOKEN")
    if not token:
        raise ValueError("Apify API 토큰이 설정되지 않았습니다. .env에 APIFY_API_TOKEN을 추가한 후 프로그램을 다시 시작하세요.")

    # API 계약에 명시된 공개 방문자 텍스트와 매장 정보 필드만 요청한다.
    if query.startswith("https://"):
        payload = {"placeUrls": [map_link(query)]}
    else:
        payload = {"searchKeywords": [query], "maxPlacesPerKeyword": MAX_PLACES}
    payload.update({"maxReviewsPerPlace": maximum, "reviewSort": "newest",
                    "includeVisitorReviews": True, "includeBlogReviews": False,
                    "includeRatingOnlyReviews": False, "includePlaceSummary": False})
    fields = "reviewType,placeId,placeName,placeCategory,placeAddress,placeUrl,reviewId,text,reviewDate,visitDate"
    params = urlencode({"format": "json", "timeout": 180, "maxTotalChargeUsd": MAX_COST_USD,
                        "limit": MAX_PLACES * maximum, "fields": fields})
    request = Request(f"{ACTOR_URL}?{params}", data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                      headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"}, method="POST")
    try:
        with urlopen(request, timeout=200) as response:
            data = json.load(response)
    except HTTPError as error:
        if error.code in (401, 403):
            raise ValueError("Apify API 토큰 또는 Actor 사용 권한을 확인하세요.") from error
        if error.code == 429:
            raise ValueError("Apify 호출 한도에 도달했습니다. 계정의 사용량을 확인하세요.") from error
        if error.code == 408:
            raise ValueError("수집 제한 시간을 초과했습니다. Apify 실행 기록을 확인하세요.") from error
        if error.code == 402:
            raise ValueError("Apify 잔여 크레딧 또는 결제 설정을 확인하세요.") from error
        raise ValueError(f"외부 리뷰 API에서 오류가 발생했습니다. (HTTP {error.code})") from error
    except (URLError, TimeoutError, json.JSONDecodeError) as error:
        raise ValueError("외부 리뷰 API에 연결하거나 응답을 받지 못했습니다.") from error
    if not isinstance(data, list):
        raise ValueError("외부 리뷰 API의 응답 형식이 예상과 다릅니다.")
    return group_reviews(data, maximum)


def group_reviews(data, maximum):
    places = {}
    seen_ids = set()
    for row in data:
        if not isinstance(row, dict) or row.get("reviewType") != "visitor":
            continue
        place_id = str(row.get("placeId") or "")
        text = row.get("text")
        if not place_id or not isinstance(text, str) or not text.strip():
            continue
        review_id = row.get("reviewId")
        if review_id and (place_id, str(review_id)) in seen_ids:
            continue
        if place_id not in places and len(places) >= MAX_PLACES:
            continue
        place = places.setdefault(place_id, {
            "id": place_id, "name": str(row.get("placeName") or ""),
            "address": str(row.get("placeAddress") or ""), "category": str(row.get("placeCategory") or ""),
            "url": str(row.get("placeUrl") or ""), "reviews": [], "dates": [],
        })
        if len(place["reviews"]) >= maximum:
            continue
        if review_id:
            seen_ids.add((place_id, str(review_id)))
        # 리뷰어 닉네임, 프로필 ID 및 URL은 결과에 저장하거나 LLM에 전송하지 않는다.
        place["reviews"].append(" ".join(text.split()))
        date = row.get("reviewDate")
        if isinstance(date, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
            place["dates"].append(date)
    return places


def matching_place(query, places):
    def normalized(value):
        return re.sub(r"[^0-9a-z가-힣]", "", value.casefold())

    if query.startswith("https://"):
        return next(iter(places)) if len(places) == 1 else None
    search = normalized(query)
    matches = [place_id for place_id, place in places.items()
               if search and any(search in normalized(value) for value in [place["name"], place["address"],
                                                                            place["name"] + place["address"],
                                                                            place["address"] + place["name"]])]
    return matches[0] if len(matches) == 1 else None
