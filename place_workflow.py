"""네이버 공식 매장 검색 및 출처가 있는 벤치마킹 자료."""
import html
import json
import os
import re
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import Request, urlopen


NAVER_API = "https://naverapihub.apigw.ntruss.com/search/v1/local"
NAVER_HOSTS = {"map.naver.com", "m.map.naver.com", "place.naver.com", "m.place.naver.com",
               "pcmap.place.naver.com", "naver.me"}

# 실제 공개 사례에서 확인한 내용만 제공하며, 수치 성과는 주장하지 않는다.
BENCHMARKS = {
    "salon_booking": {
        "title": "M. Scott Salon — 예약 알림과 고객 안내",
        "source": "Apptoto 고객 사례 (솔루션 공급사)",
        "url": "https://www.apptoto.com/use-cases-case-studies/apptoto-hair-salons-a-case-study-with-m-scott-salon",
        "facts": "미국 헤어샵 사례에서 예약 알림, 온라인 예약, 양방향 문자 연락을 활용했다. 예약 지연 시 고객에게 일괄 안내할 수 있게 했다.",
    },
    "spa_scheduling": {
        "title": "Monét Obree — 온라인 예약 개선",
        "source": "Salon Today 업계 기사",
        "url": "https://www.salontoday.com/articles/manage-the-summer-salon-rush-with-these-time-and-technology-tips",
        "facts": "미국 왁싱·웰니스 매장은 홈페이지에 온라인 예약 버튼을 배치해 전화 예약 과정의 번거로움을 줄였다. 예약 경험에 대한 고객 의견도 확인했다.",
    },
    "lush_support": {
        "title": "Lush — 고객 문의 창구 통합",
        "source": "Zendesk 고객 사례 (솔루션 공급사)",
        "url": "https://www.zendesk.com/sg/customer/lush/",
        "facts": "화장품 소매 브랜드 Lush는 이메일, 전화 등 고객 문의를 한 곳에서 관리하고 고객 의견 및 대응 현황을 분석했다.",
    },
    "kfc_feedback": {
        "title": "KFC — 매장 불만과 고객 문의의 연계",
        "source": "Firstsource 고객 사례 (서비스 공급사)",
        "url": "https://www.firstsource.com/insights/resource-hub/case-studies/firstsource-com-insights-resource-hub-case-studies",
        "facts": "직원 응대나 음식 제공량 관련 불만을 해결하기 위해 고객 문의와 해당 매장의 후속 조치를 연결된 티켓으로 관리했다.",
    },
}


def map_link(value):
    query = value.strip()
    if not query:
        return ""
    parsed = urlsplit(query)
    if "://" in query or parsed.netloc:
        if parsed.scheme == "https" and parsed.hostname in NAVER_HOSTS and not parsed.username and not parsed.password:
            return quote(query, safe=":/?#[]@!$&'()*+,;=%~-._")
        raise ValueError("네이버지도 또는 네이버플레이스 HTTPS 공유 주소를 입력해 주세요.")
    return "https://map.naver.com/p/search/" + quote(query, safe="")


def search_place(query):
    try:
        link = map_link(query)
    except ValueError as error:
        return str(error), []
    if not link:
        return "매장 이름이나 주소를 입력해 주세요.", []
    guidance = (f"[네이버플레이스에서 열기](<{link}>)\n\n"
                "매장과 주소를 확인한 후 방문자 리뷰를 열고 분석할 리뷰 내용을 복사하거나 준비한 파일을 첨부하세요.")
    if query.strip().startswith("https://"):
        return guidance, []
    client_id = os.getenv("NAVER_API_HUB_CLIENT_ID")
    client_secret = os.getenv("NAVER_API_HUB_CLIENT_SECRET")
    if not client_id or not client_secret:
        return guidance + "\n\n공식 매장 검색 API 인증 정보가 없어 지도 검색 링크를 제공했습니다.", []
    try:
        params = urlencode({"query": query.strip(), "display": 5, "start": 1, "sort": "random", "format": "json"})
        request = Request(f"{NAVER_API}?{params}", headers={"X-NCP-APIGW-API-KEY-ID": client_id,
                                                          "X-NCP-APIGW-API-KEY": client_secret})
        with urlopen(request, timeout=12) as response:
            payload = json.load(response)
        results = []
        for item in payload.get("items", []):
            title = html.unescape(re.sub(r"</?b>", "", item.get("title", ""), flags=re.IGNORECASE))
            results.append([title, item.get("roadAddress", ""), item.get("address", ""), item.get("category", ""), item.get("link", "")])
        return guidance + ("\n\n**네이버 지역 검색 결과**" if results else "\n\n검색 결과가 없습니다."), results
    except Exception:
        return guidance + "\n\n공식 API 조회에 실패했습니다. 지도 검색 링크를 이용해 주세요.", []


def benchmark_context():
    return json.dumps({key: {"title": case["title"], "facts": case["facts"]} for key, case in BENCHMARKS.items()}, ensure_ascii=False)


def render_benchmarks(items):
    sections = []
    if not isinstance(items, list):
        return "관련 사례를 확인하지 못했습니다."
    for item in items:
        if not isinstance(item, dict) or item.get("id") not in BENCHMARKS:
            continue
        case = BENCHMARKS[item["id"]]
        sections.append(f"### {case['title']}\n\n**공개 사례** — {case['facts']}\n\n"
                        f"**매장 적용 제안** — {item.get('application', '')}\n\n"
                        f"[출처 — {case['source']}]({case['url']})")
    return "\n\n---\n\n".join(sections) or "등록된 실제 사례 중 이번 리뷰의 문제와 직접 관련된 사례를 찾지 못했습니다. 개선 계획을 참고하세요."
