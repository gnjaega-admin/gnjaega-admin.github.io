"""홈페이지 소식 글(content/posts/*.json)에 개인정보가 들어 있는지 점검합니다.

사용법:  python tools/개인정보_점검.py            (모든 글 점검)
         python tools/개인정보_점검.py 글ID ...   (특정 글만 점검, 예: old-board5_1-87682)

찾는 것 (docs/소식-문체가이드.md 5번 기준)
- 반드시 고쳐야 함: 주민등록번호·외국인등록번호, 카드번호, 휴대전화 번호
- 확인 필요: 계좌번호(기관 후원 계좌일 수 있음), 개인 메일 주소(포털 메일), 성함이 붙은 어르신 호칭, 개인 이름이 많이 나열된 글(후원자 명단 등),
             건강·질병·수급 정보로 보이는 표현, 명단·대상자 이름의 첨부파일

고쳐야 할 내용이 있으면 끝에 '고쳐야 함'을 알리고 종료 코드 1을 돌려줍니다.
결과에는 찾은 값을 그대로 쓰지 않고 앞부분만 보여 줍니다.
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
POSTS = ROOT / "content" / "posts"
POPUPS = ROOT / "content" / "popups.json"

# 기관이 공개하려고 적는 연락처는 개인정보로 보지 않는다.
ALLOWED_EMAILS = {"gnjaega@gnjaega.or.kr", "hanareum7943@hanmail.net", "hanareum7943@daum.net", "hanareum7943@daum.com"}
PORTAL = r"(?:naver\.com|daum\.net|hanmail\.net|gmail\.com|nate\.com|hotmail\.com|kakao\.com|icloud\.com)"

MUST = [
    ("주민등록번호·외국인등록번호", re.compile(r"(?<!\d)\d{6}\s?-\s?[1-8]\d{6}(?!\d)")),
    ("카드번호", re.compile(r"(?<!\d)\d{4}[-\s]\d{4}[-\s]\d{4}[-\s]\d{4}(?!\d)")),
    ("휴대전화 번호", re.compile(r"(?<!\d)01[016789][-.\s)]?\d{3,5}[-.\s]?\d{4,5}(?!\d)")),
]
SUR = "김이박최정강조윤장임한오서신권황안송류전홍고문양손배백허유남심노하곽성차주우구민진나지엄채원천방공현함변염여추도소석선설마길연위표명기반왕금옥육인맹제모탁국어은편용"
CHECK = [
    # 계좌번호는 기관 후원 계좌일 수 있어 막지 않고 확인만 한다(업무관리 homepage_ai.js 와 같은 기준).
    ("계좌번호(기관 후원 계좌가 아니라면 지우기)", re.compile(r"(?:계좌|예금주|입금|은행|농협|국민|신한|우리|하나|기업)[^\n]{0,20}?\d{2,6}-\d{2,6}-\d{2,8}")),
    ("개인 메일 주소", re.compile(r"[\w.+-]+@" + PORTAL)),
    ("성함이 붙은 어르신 호칭", re.compile(r"(?<![가-힣])(?!나들이|이웃의|이번에|지역별)[" + SUR + r"][가-힣][가-힣](?<![운는한은을의시구동들던된적별해고며서와과로에])\s?(?:어르신|할머니|할아버지)")),
    ("건강·형편 정보", re.compile(r"치매|뇌졸중|암 투병|투석|기초생활\s?수급|수급자|장애\s?\d급|진단(?:을|받)")),
]
NAME_TOKEN = re.compile(r"(?<![가-힣○])[" + SUR + r"][가-힣]{2}(?:님)?(?![가-힣○])")
LIST_TITLE = re.compile(r"후원자|명단|명부|합격자|당첨")


# 탐지 회피 막기: 전각 숫자·유사 하이픈·제로폭 문자로 번호를 숨겨도 같은 기준으로 찾도록 먼저 정규화한다.
# (한글·엑셀·한글문서에서 복사해 붙일 때 실제로 흔한 형태. 화면 가림(site.js) 과 같은 기준.)
_DASHES = "\u2010\u2011\u2012\u2013\u2014\u2015\u2212\uff0d"
_ZEROWIDTH = "\u200b\u200c\u200d\ufeff"
_NORM = {ord(c): "-" for c in _DASHES}
_NORM.update({ord(c): "" for c in _ZEROWIDTH})
_NORM.update({0xff10 + i: str(i) for i in range(10)})  # 전각 ０-９ → 0-9


def normalize(text):
    return str(text or "").translate(_NORM)


def peek(v):
    v = v.strip()
    return v[:4] + "…" if len(v) > 4 else v


def check(path):
    d = json.loads(path.read_text(encoding="utf-8"))
    # 화면에 함께 공개되는 필드(장소·함께한 곳·언론사)도 제목·본문과 같은 기준으로 점검한다.
    text = normalize("\n".join(str(d.get(k) or "") for k in ("title", "body", "place", "partner", "press")))
    must, warn = [], []
    for name, pat in MUST:
        hits = pat.findall(text)
        if hits:
            must.append(f"{name} {len(hits)}건 ({', '.join(sorted({peek(h) for h in hits})[:3])})")
    for name, pat in CHECK:
        hits = [h for h in pat.findall(text) if h.lower() not in ALLOWED_EMAILS]
        if hits:
            warn.append(f"{name} {len(hits)}건 ({', '.join(sorted({peek(h) for h in hits})[:3])})")
    if LIST_TITLE.search(d.get("title") or ""):
        n = len(NAME_TOKEN.findall(d.get("body") or ""))
        if n >= 5:
            warn.append(f"개인 이름으로 보이는 말 {n}개 — 명단이면 단체명만 두고 개인은 '김○○'처럼 가리세요")
    for f in d.get("files") or []:
        if re.search(r"명단|명부|대상자|합격자|신청자", f.get("name", "")):
            warn.append(f"첨부파일 확인: {f.get('name')}")
    if LIST_TITLE.search(d.get("title") or "") and d.get("photos"):
        warn.append("명단 글에 사진이 있음 — 사진 속에 개인 이름이 있는지 확인")
    # 업무관리에서 작성자가 공개 사유를 적고 중간·최종결재자가 확인·승인한 글(privacyReviewed)은 막지 않는다.
    # 결재 때 확인한 항목만 풀어 주고, 결재 뒤 새로 생긴 항목은 그대로 '고쳐야 함'으로 둔다.
    reviewed = d.get("privacyReviewed") or []
    if reviewed:
        still = []
        for m in must:
            if any(m.startswith(r) for r in reviewed):
                warn.append(f"결재자 확인 후 공개: {m}")
            else:
                still.append(m)
        must = still
    return d, must, warn


def scan_text(text):
    """글 본문과 같은 기준으로 MUST(고쳐야 함)·CHECK(확인 필요)를 찾는다."""
    text = normalize(text)
    must, warn = [], []
    for name, pat in MUST:
        hits = pat.findall(text)
        if hits:
            must.append(f"{name} {len(hits)}건 ({', '.join(sorted({peek(h) for h in hits})[:3])})")
    for name, pat in CHECK:
        hits = [h for h in pat.findall(text) if h.lower() not in ALLOWED_EMAILS]
        if hits:
            warn.append(f"{name} {len(hits)}건 ({', '.join(sorted({peek(h) for h in hits})[:3])})")
    return must, warn


def check_popups():
    """첫 화면 팝업(content/popups.json)도 글과 같은 기준으로 점검한다.
    팝업은 CI 점검을 거치지 않고 첫 화면에 바로 뜨므로, 글 본문과 똑같이 막아야 한다."""
    rows = []
    if not POPUPS.exists():
        return rows
    data = json.loads(POPUPS.read_text(encoding="utf-8"))
    for p in (data.get("items") or []):
        text = "\n".join(str(p.get(k) or "") for k in ("title", "text", "alt", "linkText"))
        must, warn = scan_text(text)
        if must or warn:
            rows.append((p.get("id") or "(아이디 없음)", p.get("title") or "", must, warn))
    return rows


def main(argv):
    files = [POSTS / f"{a}.json" for a in argv] if argv else sorted(p for p in POSTS.glob("*.json") if p.name != "index.json")
    n_must = n_warn = 0
    for p in files:
        if not p.exists():
            print(f"[없음] {p.name}")
            continue
        d, must, warn = check(p)
        if must or warn:
            print(f"\n■ {p.stem}  {d.get('date', '')}  {d.get('title', '')}")
            for m in must:
                print("   [고쳐야 함]", m)
            for w in warn:
                print("   [확인 필요]", w)
        n_must += bool(must)
        n_warn += bool(warn) and not must
    popups = check_popups() if not argv else []
    for pid, ptitle, must, warn in popups:
        print(f"\n■ 팝업 {pid}  {ptitle}")
        for m in must:
            print("   [고쳐야 함]", m)
        for w in warn:
            print("   [확인 필요]", w)
        n_must += bool(must)
        n_warn += bool(warn) and not must
    print(f"\n점검한 글 {len(files)}개 · 팝업 {len(popups)}건 표시 · 고쳐야 함 {n_must}개 · 확인 필요 {n_warn}개")
    if n_must:
        print("고쳐야 함: 위 글은 공개하기 전에 해당 내용을 지우거나 가려 주세요.")
    return 1 if n_must else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
