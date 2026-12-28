import os
import requests
from datetime import datetime, timedelta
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
# 2. 네임밸류 화이트리스트 & 블랙리스트
# ==========================================
NAME_VALUE_WHITELIST = [
    # 주요 대기업 및 그룹사
    "삼성", "SK", "현대", "기아", "LG", "롯데", "포스코", "POSCO", "한화", "GS",
    "HD현대", "신세계", "이마트", "KT", "CJ", "한진", "대한항공", "두산", "LS",
    "효성", "코오롱", "DL", "대림", "DB", "KCC", "LX", "영원무역", "세아", "태광",
    "금호", "호반", "중흥", "부영", "셀트리온", "유한양행", "녹십자", "종근당", "대웅",
    # 주요 소비재 / 식품 / 유통 / 뷰티 중견·대기업
    "아모레", "농심", "오뚜기", "대상", "삼양", "하이트진로", "동원", "SPC", "풀무원",
    "빙그레", "매일유업", "오리온", "쿠팡", "올리브영", "무신사", "컬리", "배달의민족", "우아한형제들",
    # 주요 IT / 플랫폼 / 게임 / 엔터
    "네이버", "NAVER", "카카오", "KAKAO", "토스", "비바리퍼블리카", "당근", "야놀자",
    "넥슨", "넷마블", "엔씨소프트", "크래프톤", "펄어비스", "컴투스", "하이브", "HYBE",
    "SM엔터", "JYP", "YG", "스튜디오드래곤", "티빙", "쏘카", "직방", "리디",
    # 금융권 (은행, 증권, 카드, 보험, 캐피탈)
    "은행", "증권", "카드", "캐피탈", "생명", "화재", "손해보험", "자산운용", "금융",
    "KB", "신한", "하나", "우리", "NH", "IBK", "미래에셋", "한국투자", "교보", "메리츠",
    # 공공기관 / 공기업 / 주요 협회 / 재단
    "공사", "공단", "진흥원", "공제회", "공제조합", "협회", "재단", "중앙회", "거래소", "결제원",
    # 대형 로펌 / 4대 회계법인
    "김앤장", "Kim & Chang", "광장", "태평양", "세종", "율촌", "화우",
    "삼일", "삼정", "안진", "한영", "PwC", "KPMG", "Deloitte", "EY"
]

BLACKLIST = [
    # 고용형태 & 근무조건
    "체험형", "파견", "도급", "계약직", "단기", "아르바이트", "알바",
    "교대", "3교대", "2교대", "야간", "주말근무", "단시간",
    # 생산 / 제조 / 현장 / 기술 / 물류 / 운전
    "생산", "제조", "전장", "공정", "품질", "QC", "QA", "현장", "시공",
    "건축", "토목", "설비", "공무", "전기", "기계", "설치", "무대", "조명",
    "오퍼레이터", "안전관리", "환경관리", "시설관리", "미화", "경비", "보안요원",
    "운전", "승무원", "기사", "배송", "배차", "물류센터", "운송", "창고",
    # 영업 / CS / TM / 매장 / 병원 / 서비스
    "영업", "세일즈", "B2B", "B2C", "CS", "고객상담", "콜센터", "TM", "OB",
    "인바운드", "아웃바운드", "텔레마케팅", "매장", "판매", "캐셔", "홍보관",
    "주방", "조리", "홀서빙", "바리스타", "영양사", "위생",
    "피부과", "치과", "의원", "병원", "간호", "코디네이터", "물리치료",
    "손해사정", "설계사", "인테리어", "CAD", "노동조합", "노조", "경리", "보조",
    # 개발 / IT 엔지니어 / R&D / 디자인
    "개발", "백엔드", "프론트엔드", "풀스택", "SW", "소프트웨어",
    "엔지니어", "DevOps", "클라우드", "서버", "iOS", "Android", "안드로이드",
    "머신러닝", "딥러닝", "DBA", "임베디드", "펌웨어", "하드웨어",
    "회로", "기구설계", "연구개발", "R&D", "연구원", "디자이너", "영상편집"
]

LOCATION_OK = ["서울", "경기", "인천", "수도권", "전국", "판교", "분당", "강남", "여의도", "광화문", "마곡"]

PRIORITY_KEYWORDS = [
    "기획", "운영", "PM", "마케팅", "데이터", "GA", "HR", "인사", "채용",
    "교육", "경영지원", "총무", "회계", "재무", "재경", "행사", "프로젝트", "전략", "신사업", "사무", "AX"
]

LANG_KEYWORDS = ["토익", "TOEIC", "오픽", "OPIC", "토스", "어학", "영어능통", "영어필수"]


def decode_html(res):
    """한글 깨짐 방지용 자동 인코딩 판별"""
    try:
        return res.content.decode("utf-8")
    except UnicodeDecodeError:
        return res.content.decode("cp949", errors="replace")


def evaluate_job(source: str, title: str, company: str, location: str, extra: str = ""):
    """네임밸류 검증 + 블랙리스트 제외 + 지역 확인 + 카테고리 태깅"""
    full_text = f"{title} {company} {extra}"
    full_lower = full_text.lower()

    if "\ufffd" in title or "\ufffd" in company:
        return None

    # 1) 블랙리스트 제외
    for bad in BLACKLIST:
        if bad.lower() in full_lower:
            return None

    # 2) 네임밸류 검증 (잡알리오는 공공기관이므로 자동 통과)
    if source != "잡알리오":
        company_and_title = f"{company} {title}"
        is_name_value = any(nv.lower() in company_and_title.lower() for nv in NAME_VALUE_WHITELIST)
        if not is_name_value:
            return None

    # 3) 수도권 필터
    if location and not any(loc in location for loc in LOCATION_OK):
        return None

    # 4) 카테고리 분류
    if "채용형" in full_text or ("인턴" in full_text and "전환" in full_text):
        category = "채용형 인턴"
    elif any(k in full_text for k in ["공채", "공개채용", "신입사원", "대졸신입", "정규직 신입", "신입"]):
        category = "신입 공채"
    else:
        category = "경력무관·주니어"

    # 5) ★강력추천 태깅
    matched_skills = [k for k in PRIORITY_KEYWORDS if k in full_text]
    is_priority = len(matched_skills) > 0

    # 6) 어학 확인 태그
    need_lang = any(k.lower() in full_lower for k in LANG_KEYWORDS)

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
    jobs = []
    url = "https://www.saramin.co.kr/zf_user/search/recruit?searchType=search&company_cd=1%2C4%2C5&exp_cd=1&loc_mcd=101000%2C102000%2C108000&recruitPage=1&recruitSort=reg_dt&recruitPageCount=50"
    try:
        res = requests.get(url, headers=HEADERS, timeout=10)
        soup = BeautifulSoup(decode_html(res), "lxml")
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
    jobs = []
    url = "https://www.jobkorea.co.kr/Search/?stext=%EC%8B%A0%EC%9E%85&careerType=1%2C4&coType=1%2C2%2C4&local=I000%2CB000%2CK000&ord=RegDtDesc"
    try:
        res = requests.get(url, headers=HEADERS, timeout=10)
        soup = BeautifulSoup(decode_html(res), "lxml")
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
    jobs = []
    url = "https://job.incruit.com/jobdb_list/searchjob.asp?ct=3&ty=1&cd=1&rgn2=11&rgn2=14&rgn2=18"
    try:
        res = requests.get(url, headers=HEADERS, timeout=10)
        soup = BeautifulSoup(decode_html(res), "lxml")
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
    jobs = []
    url = "https://job.alio.go.kr/recruit.do?pageNo=1&work_type=R1010&work_type=R1040"
    try:
        res = requests.get(url, headers=HEADERS, timeout=10)
        soup = BeautifulSoup(decode_html(res), "lxml")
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
    """자소설닷컴: 공채 달력 API (헤더 보강 및 POST/GET 자동 대응)"""
    jobs = []
    start_dt = datetime.now().strftime("%Y-%m-%dT00:00:00+09:00")
    end_dt = (datetime.now() + timedelta(days=7)).strftime("%Y-%m-%dT23:59:59+09:00")
    url = "https://jasoseol.com/employment/calendar_list.json"
    js_headers = {
        **HEADERS,
        "Accept": "application/json, text/plain, */*",
        "Referer": "https://jasoseol.com/recruit",
        "Origin": "https://jasoseol.com",
        "X-Requested-With": "XMLHttpRequest"
    }
    try:
        res = requests.post(url, headers=js_headers, json={"start_time": start_dt, "end_time": end_dt}, timeout=10)
        if res.status_code != 200 or not res.text.strip().startswith("{"):
            res = requests.get(url, headers=js_headers, params={"start_time": start_dt[:10], "end_time": end_dt[:10]}, timeout=10)
        if res.status_code == 200 and res.text.strip().startswith("{"):
            data = res.json()
            for item in data.get("employment", [])[:60]:
                company = item.get("name", "")
                title = item.get("title", "")
                emp_id = item.get("id", "")
                link = f"https://jasoseol.com/recruit/{emp_id}"
                jobs.append({"source": "자소설닷컴", "company": company, "title": title, "location": "", "extra": "공채 신입", "url": link})
        else:
            print(f"[자소설닷컴 안내] 응답 코드 {res.status_code} (서버 차단 또는 구조 변경)")
    except Exception as e:
        print(f"[자소설닷컴 오류] {e}")
    return jobs


def crawl_catch():
    jobs = []
    url = "https://www.catch.co.kr/NCS/RecruitSearch"
    try:
        res = requests.get(url, headers=HEADERS, timeout=10)
        soup = BeautifulSoup(decode_html(res), "lxml")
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
        if res.status_code != 200:
            print(f"[노션 조회 실패 {res.status_code}] {res.text}")
            return existing
        for page in res.json().get("results", []):
            link = page.get("properties", {}).get("링크", {}).get("url")
            if link:
                existing.add(link)
    except Exception as e:
        print(f"[노션 조회 오류] {e}")
    return existing


def save_to_notion(job):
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
        res = requests.post(url, headers=headers, json=payload, timeout=10)
        if res.status_code != 200:
            print(f"[노션 저장 실패 {res.status_code}] {res.text}")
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
    for i in range(0, len(message), 3800):
        chunk = message[i:i+3800]
        requests.post(url, data={
            "chat_id": TELEGRAM_CHAT_ID,
            "text": chunk,
            "parse_mode": "HTML",
            "disable_web_page_preview": True
        }, timeout=10)


# ==========================================
# 6. 메인 실행부 (가독성 개선 & 빈 카테고리 명시)
# ==========================================
def main():
    raw_jobs = []
    for crawler in [crawl_jobalio, crawl_jasoseol, crawl_saramin, crawl_jobkorea, crawl_incruit, crawl_catch]:
        raw_jobs.extend(crawler())

    existing_urls = get_existing_notion_urls()
    today_jobs = []
    seen_urls = set()

    for job in raw_jobs:
        if job["url"] in seen_urls:
            continue
        seen_urls.add(job["url"])

        eval_res = evaluate_job(job["source"], job["title"], job["company"], job["location"], job["extra"])
        if not eval_res:
            continue

        job.update(eval_res)
        if job["url"] not in existing_urls:
            save_to_notion(job)
            job["is_new"] = True
        else:
            job["is_new"] = False

        today_jobs.append(job)

    today_jobs.sort(key=lambda x: (not x["is_priority"], not x["is_new"], x["category"]))

    today_str = datetime.now().strftime("%Y-%m-%d")
    lines = [f"🌅 <b>[{today_str} 아침 채용 브리핑]</b> (총 {len(today_jobs)}건)\n"]

    for cat in ["신입 공채", "채용형 인턴", "경력무관·주니어"]:
        cat_jobs = [j for j in today_jobs if j["category"] == cat]
        lines.append(f"━━━━━━━━━━━━━━━━\n📌 <b>[{cat}] ({len(cat_jobs)}건)</b>\n")

        if not cat_jobs:
            lines.append("• 오늘은 해당하는 공고가 없습니다.\n")
            continue

        for j in cat_jobs[:15]:
            star = "⭐️ " if j["is_priority"] else "• "
            lang = " <code>[어학확인]</code>" if j["need_lang"] else ""
            # 기업명과 공고 링크를 줄바꿈하고, 공고마다 빈 줄 추가
            lines.append(
                f"{star}<b>{j['company']}</b> ({j['source']}){lang}\n"
                f"└ <a href=\"{j['url']}\">{j['title']}</a>\n"
            )

    send_telegram("\n".join(lines))
    print(f"완료: 총 {len(today_jobs)}건 브리핑 발송")


if __name__ == "__main__":
    main()
