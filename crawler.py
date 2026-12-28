import os
import re
import json
import requests
from datetime import datetime
from bs4 import BeautifulSoup

# ==========================================
# 1. 환경변수 (GitHub Secrets에서 자동 로드)
# ==========================================
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")
NOTION_TOKEN = os.environ.get("NOTION_TOKEN")
NOTION_DB_ID = os.environ.get("NOTION_DB_ID")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
}

# ==========================================
# 2. 맞춤형 필터링 & 우선순위 키워드 설정
# ==========================================
BLACKLIST = [
    "체험형", "영업", "세일즈", "B2B영업", "B2C영업", "CS", "고객상담",
    "콜센터", "인바운드", "아웃바운드", "교대", "3교대", "2교대",
    "파견", "도급", "계약직", "단기", "아르바이트", "알바", "생산직", "물류센터"
]

LOCATION_OK = ["서울", "경기", "인천", "수도권", "전국", "판교", "분당", "강남", "여의도", "광화문", "마곡"]

PRIORITY_KEYWORDS = [
    "기획", "운영", "PM", "마케팅", "데이터", "GA", "HR", "인사", "채용",
    "교육", "경영지원", "총무", "회계", "재무", "행사", "프로젝트", "전략", "신사업"
]

LANG_KEYWORDS = ["토익", "TOEIC", "오픽", "OPIC", "토스", "어학", "영어능통", "영어필수"]


def evaluate_job(title: str, company: str, location: str, extra: str = ""):
    """블랙리스트 제외, 지역 확인, 카테고리 및 우선순위 태깅"""
    full_text = f"{title} {company} {extra}"

    # 1) 블랙리스트 제외
    for bad in BLACKLIST:
        if bad in full_text:
            return None

    # 2) 수도권 필터 (지역 정보가 아예 없는 공채 사이트는 통과)
    if location and not any(loc in location for loc in LOCATION_OK):
        return None

    # 3) 카테고리 분류
    if "채용형" in full_text or ("인턴" in full_text and "전환" in full_text):
        category = "채용형 인턴"
    elif any(k in full_text for k in ["공채", "공개채용", "신입사원", "대졸신입"]):
        category = "신입 공채"
    else:
        category = "경력무관·주니어"

    # 4) ★강력추천 태깅
    matched_skills = [k for k in PRIORITY_KEYWORDS if k in full_text]
    is_priority = len(matched_skills) > 0

    # 5) 어학 확인 태그
    need_lang = any(k.lower() in full_text.lower() for k in LANG_KEYWORDS)

    return {
        "category": category,
        "is_priority": is_priority,
        "tags": matched_skills[:3],
        "need_lang": need_lang
    }


# ==========================================
# 3. 사이트별 크롤러 (6개 채널)
# ==========================================
def crawl_saramin():
    """사람인: 대기업/중견/공기업 + 신입/경력무관 + 수도권"""
    jobs = []
    # 대기업·중견·공기업 신입 검색 URL
    url = "https://www.saramin.co.kr/zf_user/search/recruit?searchType=search&company_cd=0%2C1%2C2%2C3%2C4%2C5%2C6%2C7%2C9%2C10&exp_cd=1&loc_mcd=101000%2C102000%2C108000&panel_type=&search_optional_item=y&search_done=y&panel_count=y&preview=y&recruitPage=1&recruitSort=reg_dt&recruitPageCount=40"
    try:
        res = requests.get(url, headers=HEADERS, timeout=10)
        soup = BeautifulSoup(res.text, "lxml")
        for item in soup.select(".item_recruit"):
            title_el = item.select_one(".job_tit a")
            comp_el = item.select_one(".corp_name a")
            cond_els = item.select(".job_condition span")
            if not title_el or not comp_el:
                continue
            title = title_el.get_text(strip=True)
            link = "https://www.saramin.co.kr" + title_el["href"]
            company = comp_el.get_text(strip=True)
            location = cond_els[0].get_text(strip=True) if cond_els else ""
            extra = " ".join([c.get_text(strip=True) for c in cond_els[1:]])
            jobs.append({"source": "사람인", "company": company, "title": title, "location": location, "extra": extra, "url": link})
    except Exception as e:
        print(f"[사람인 오류] {e}")
    return jobs


def crawl_jobkorea():
    """잡코리아: 대기업/중견/공기업 신입·경력무관"""
    jobs = []
    url = "https://www.jobkorea.co.kr/Search/?stext=%EC%8B%A0%EC%9E%85&careerType=1%2C4&coType=1%2C2%2C4%2C8&local=I000%2CB000%2CK000&ord=RegDtDesc"
    try:
        res = requests.get(url, headers=HEADERS, timeout=10)
        soup = BeautifulSoup(res.text, "lxml")
        for item in soup.select("article.list-item"):
            title_el = item.select_one("a.information-title-link")
            comp_el = item.select_one("a.corp-name-link")
            if not title_el or not comp_el:
                continue
            title = title_el.get_text(strip=True)
            href = title_el["href"]
            link = href if href.startswith("http") else "https://www.jobkorea.co.kr" + href
            company = comp_el.get_text(strip=True)
            extra = item.get_text(" ", strip=True)
            jobs.append({"source": "잡코리아", "company": company, "title": title, "location": "수도권", "extra": extra, "url": link})
    except Exception as e:
        print(f"[잡코리아 오류] {e}")
    return jobs


def crawl_incruit():
    """인크루트: 대기업/중견/공기업 신입"""
    jobs = []
    url = "https://job.incruit.com/jobdb_list/searchjob.asp?ct=3&ty=1&cd=1&rgn2=11&rgn2=14&rgn2=18"
    try:
        res = requests.get(url, headers=HEADERS, timeout=10)
        res.encoding = "utf-8"
        soup = BeautifulSoup(res.text, "lxml")
        for item in soup.select(".c_row"):
            title_el = item.select_one(".cell_mid .cl_top a")
            comp_el = item.select_one(".cell_first .cl_top a")
            if not title_el or not comp_el:
                continue
            title = title_el.get_text(strip=True)
            link = title_el["href"]
            company = comp_el.get_text(strip=True)
            extra = item.get_text(" ", strip=True)
            jobs.append({"source": "인크루트", "company": company, "title": title, "location": "수도권", "extra": extra, "url": link})
    except Exception as e:
        print(f"[인크루트 오류] {e}")
    return jobs


def crawl_jobalio():
    """잡알리오(공공기관 채용정보시스템): 정규직/채용형인턴"""
    jobs = []
    url = "https://job.alio.go.kr/recruit.do?pageNo=1&work_type=R1010&work_type=R1040"
    try:
        res = requests.get(url, headers=HEADERS, timeout=10)
        soup = BeautifulSoup(res.text, "lxml")
        for row in soup.select("table.tbl_list tbody tr"):
            cols = row.select("td")
            if len(cols) < 5:
                continue
            a_tag = cols[2].select_one("a")
            if not a_tag:
                continue
            company = cols[1].get_text(strip=True)
            title = a_tag.get_text(strip=True)
            location = cols[4].get_text(strip=True)
            href = a_tag.get("href", "")
            link = f"https://job.alio.go.kr/{href.lstrip('/')}" if href else "https://job.alio.go.kr/recruit.do"
            jobs.append({"source": "잡알리오", "company": company, "title": title, "location": location, "extra": "공기업 공공기관", "url": link})
    except Exception as e:
        print(f"[잡알리오 오류] {e}")
    return jobs


def crawl_jasoseol():
    """자소설닷컴: 공채 달력 API (오늘 기준 진행중 공고)"""
    jobs = []
    today = datetime.now().strftime("%Y-%m-%d")
    url = f"https://jasoseol.com/employment/calendar_list.json?start_time={today}&end_time={today}"
    try:
        res = requests.get(url, headers=HEADERS, timeout=10)
        data = res.json()
        for item in data.get("employment", [])[:40]:
            company = item.get("name", "")
            title = item.get("title", "")
            emp_id = item.get("id", "")
            link = f"https://jasoseol.com/recruit/{emp_id}"
            jobs.append({"source": "자소설닷컴", "company": company, "title": title, "location": "", "extra": "공채 대기업 중견", "url": link})
    except Exception as e:
        print(f"[자소설닷컴 오류] {e}")
    return jobs


def crawl_catch():
    """캐치(CATCH): 대기업/중견 신입 공채"""
    jobs = []
    url = "https://www.catch.co.kr/NCS/RecruitSearch"
    try:
        res = requests.get(url, headers=HEADERS, timeout=10)
        soup = BeautifulSoup(res.text, "lxml")
        for item in soup.select(".recruit_list li, .list_box"):
            title_el = item.select_one("a")
            if not title_el:
                continue
            text = item.get_text(" ", strip=True)
            href = title_el.get("href", "")
            link = href if href.startswith("http") else "https://www.catch.co.kr" + href
            jobs.append({"source": "캐치", "company": "캐치공고", "title": text[:60], "location": "", "extra": text, "url": link})
    except Exception as e:
        print(f"[캐치 오류] {e}")
    return jobs


# ==========================================
# 4. 노션 DB 중복 체크 & 자동 적재
# ==========================================
def get_existing_notion_urls():
    """노션 DB에 이미 저장된 URL 목록 가져오기 (중복 방지)"""
    if not NOTION_TOKEN or not NOTION_DB_ID:
        return set()
    url = f"https://api.notion.com/v1/databases/{NOTION_DB_ID}/query"
    headers = {
        "Authorization": f"Bearer {NOTION_TOKEN}",
        "Notion-Version": "2022-06-28",
        "Content-Type": "application/json"
    }
    existing = set()
    try:
        res = requests.post(url, headers=headers, json={"page_size": 100}, timeout=10)
        for page in res.json().get("results", []):
            link = page.get("properties", {}).get("링크", {}).get("url")
            if link:
                existing.add(link)
    except Exception as e:
        print(f"[노션 조회 오류] {e}")
    return existing


def save_to_notion(job):
    """노션 DB에 신규 공고 1건 추가"""
    if not NOTION_TOKEN or not NOTION_DB_ID:
        return
    url = "https://api.notion.com/v1/pages"
    headers = {
        "Authorization": f"Bearer {NOTION_TOKEN}",
        "Notion-Version": "2022-06-28",
        "Content-Type": "application/json"
    }
    prefix = "★ " if job["is_priority"] else ""
    lang_flag = " [어학확인]" if job["need_lang"] else ""
    payload = {
        "parent": {"database_id": NOTION_DB_ID},
        "properties": {
            "공고명": {"title": [{"text": {"content": f"{prefix}{job['title']}{lang_flag}"[:100]}}]},
            "기업명": {"rich_text": [{"text": {"content": job["company"][:50]}}]},
            "카테고리": {"select": {"name": job["category"]}},
            "출처": {"select": {"name": job["source"]}},
            "추천여부": {"checkbox": job["is_priority"]},
            "링크": {"url": job["url"]},
            "수집일": {"date": {"start": datetime.now().strftime("%Y-%m-%d")}}
        }
    }
    try:
        requests.post(url, headers=headers, json=payload, timeout=10)
    except Exception as e:
        print(f"[노션 저장 오류] {e}")


# ==========================================
# 5. 텔레그램 아침 브리핑 발송
# ==========================================
def send_telegram(message: str):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        print("텔레그램 설정 누락")
        return
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    # 텔레그램 4096자 제한 대응 분할 발송
    for i in range(0, len(message), 3800):
        chunk = message[i:i+3800]
        requests.post(url, data={
            "chat_id": TELEGRAM_CHAT_ID,
            "text": chunk,
            "parse_mode": "HTML",
            "disable_web_page_preview": True
        }, timeout=10)


# ==========================================
# 6. 메인 실행부
# ==========================================
def main():
    raw_jobs = []
    for crawler in [crawl_jobalio, crawl_saramin, crawl_jobkorea, crawl_incruit, crawl_jasoseol, crawl_catch]:
        raw_jobs.extend(crawler())

    existing_urls = get_existing_notion_urls()
    new_jobs = []
    seen_urls = set()

    for job in raw_jobs:
        if job["url"] in existing_urls or job["url"] in seen_urls:
            continue
        seen_urls.add(job["url"])

        eval_res = evaluate_job(job["title"], job["company"], job["location"], job["extra"])
        if not eval_res:
            continue

        job.update(eval_res)
        new_jobs.append(job)
        save_to_notion(job)

    # ★강력추천 공고를 최상단으로 정렬
    new_jobs.sort(key=lambda x: (not x["is_priority"], x["category"]))

    today_str = datetime.now().strftime("%Y-%m-%d")
    if not new_jobs:
        send_telegram(f"🌅 <b>[{today_str} 아침 채용 브리핑]</b>\n오늘은 조건에 맞는 신규 공고가 없습니다.")
        return

    lines = [f"🌅 <b>[{today_str} 아침 채용 브리핑]</b> (신규 {len(new_jobs)}건)\n"]
    for cat in ["신입 공채", "채용형 인턴", "경력무관·주니어"]:
        cat_jobs = [j for j in new_jobs if j["category"] == cat]
        if not cat_jobs:
            continue
        lines.append(f"\n📌 <b>[{cat}] ({len(cat_jobs)}건)</b>")
        for j in cat_jobs[:15]:  # 카테고리당 상위 15건 요약 (전체는 노션 확인)
            star = "⭐️ " if j["is_priority"] else "• "
            lang = " <code>[어학확인]</code>" if j["need_lang"] else ""
            lines.append(f"{star}<b>{j['company']}</b> - <a href=\"{j['url']}\">{j['title']}</a> ({j['source']}){lang}")

    send_telegram("\n".join(lines))
    print(f"완료: 총 {len(new_jobs)}건 수집 및 발송")


if __name__ == "__main__":
    main()
