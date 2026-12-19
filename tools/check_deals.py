#!/usr/bin/env python3
"""deals.json 검사 + 오래된 항목 정리.

사용법:
  python3 tools/check_deals.py            # 검사만
  python3 tools/check_deals.py --prune    # 마감 후 7일 지난 항목을 지우고 저장

end(종료일)는 비워 둘 수 있다 — 상시형 딜. 자동 정리 대상이 아니라 목록만 알려 준다.

허용 값 밖의 표기(예: 'Npay'), 날짜 형식 오류, ID 중복, 필수 필드 누락을 찾는다.
문제가 있으면 종료 코드 1.
"""
import json, re, sys, datetime, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
PATH = ROOT / "deals.json"

ALLOWED = {
    "category": {"카페", "디저트", "베이커리·케이크", "버거·토스트", "치킨", "피자", "식사", "편의점", "식품"},
    "pay": {"네이버페이", "카카오페이", "토스페이", "당근페이", "페이코", "요기요", "배민", "땡겨요", "해피포인트"},
    "channel": {"매장", "포장", "배달", "앱"},
    "tags": {"가격할인", "쿠폰", "적립", "증정", "1+1", "사전예약", "요일할인", "주류", "신규가입"},
    "weekdays": {"일", "월", "화", "수", "목", "금", "토"},
}
REQUIRED = ["id", "brand", "title", "category", "channel", "benefits", "checked"]
# end는 선택: 종료일 공지가 없는 상시형 딜은 end를 비워 둔다 (페이지는 마감 배지 없이 계속 진행 중으로 보여 줌,
# --prune 대상이 아니므로 checked 날짜로 주기적으로 다시 확인)
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
KEEP_DAYS_AFTER_END = 7


def today_kst():
    return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).date()


def main():
    prune = "--prune" in sys.argv
    data = json.loads(PATH.read_text(encoding="utf-8"))
    deals = data.get("deals", [])
    errors, seen = [], set()

    for i, d in enumerate(deals):
        tag = d.get("id") or f"#{i}"
        for k in REQUIRED:
            if not d.get(k):
                errors.append(f"{tag}: '{k}' 비어 있음")
        if tag in seen:
            errors.append(f"{tag}: ID 중복")
        seen.add(tag)
        for k in ("start", "end", "checked"):
            v = d.get(k)
            if v and not DATE.match(v):
                errors.append(f"{tag}: {k} 날짜 형식은 YYYY-MM-DD ('{v}')")
        if d.get("start") and d.get("end") and d["start"] > d["end"]:
            errors.append(f"{tag}: start가 end보다 늦음")
        if d.get("category") and d["category"] not in ALLOWED["category"]:
            errors.append(f"{tag}: category '{d['category']}' 허용 값 아님")
        for k in ("pay", "channel", "tags", "weekdays"):
            for v in d.get(k) or []:
                if v not in ALLOWED[k]:
                    errors.append(f"{tag}: {k} '{v}' 허용 값 아님 → {sorted(ALLOWED[k])}")
        url = (d.get("source") or {}).get("url") or ""
        if url and not url.startswith(("https://", "http://")):
            errors.append(f"{tag}: source.url은 http(s)만")

    cutoff = (today_kst() - datetime.timedelta(days=KEEP_DAYS_AFTER_END)).isoformat()
    old = [d for d in deals if d.get("end") and d["end"] < cutoff]

    if errors:
        print("❌ 문제 %d개" % len(errors))
        for e in errors:
            print(" -", e)
    else:
        print("✅ 검사 통과 (%d개)" % len(deals))

    no_end = [d.get("id", "?") for d in deals if not d.get("end")]
    if no_end:
        print("ℹ️ 종료일 없는 딜 %d개 (%s) — 자동 정리 안 됨, checked 날짜 보고 다시 확인" % (len(no_end), ", ".join(no_end)))

    if old:
        ids = ", ".join(d.get("id", "?") for d in old)
        if prune and not errors:
            data["deals"] = [d for d in deals if d not in old]
            data["updated"] = today_kst().isoformat()
            PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(f"🧹 마감 후 {KEEP_DAYS_AFTER_END}일 지난 {len(old)}개 삭제: {ids}")
        else:
            print(f"ℹ️ 정리 대상 {len(old)}개 ({ids}) — --prune 으로 삭제")

    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
