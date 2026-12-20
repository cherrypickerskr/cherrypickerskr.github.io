#!/usr/bin/env python3
"""홍보 게시물 이미지 1장 렌더 — 할인 찾기 페이지를 한 화면에 담은 스크린샷 (1080×1350 JPEG).

  python3 tools/render_promo.py --mode today|endtoday|end3 --out /home/claude/out/promo_1218 \
      [--cat 버거·토스트] [--brand 롯데리아,KFC] [--q 검색어] [--date 2026-12-18]
  python3 tools/render_promo.py --ids P160,P195,P193 --out … [--date …]   # 통합글: 그 딜만 (2026-12-21)

- 실제 페이지(index.html?shot=1)를 4:5 화면 크기로 열어 page.jpg 한 장을 만든다. shot=1이면 화면 맨 아래에
  @cherrypickerskr·프로필 링크 안내 띠가 붙는다(평소 방문자에게는 안 보임)(2026-12-17 사용자 결정 —
  예전 요약 카드 card.jpg는 쓰지 않는다).
- 목록이 화면 안에 다 들어올 때까지 화면 폭을 600 → 760px로 넓힌다(글자는 작아짐).
  760px에서도 넘치면 경고를 찍는다 → 필터를 좁히거나 모드를 바꾼다.
- --date: 게시일 기준으로 D-day·'오늘 마감'을 맞춘다(예약 글을 전날 만들 때). 저장소 파일은 건드리지 않고
  임시 복사본에서 날짜만 바꿔 렌더한다.
필요: pip install playwright && playwright install chromium
"""
import argparse, asyncio, pathlib, re, shutil, subprocess, sys, tempfile, time, urllib.parse

ROOT = pathlib.Path(__file__).resolve().parent.parent
PORT = 8766
QUICK = {"today": "today", "endtoday": "endtoday", "end3": "end3"}
WIDTHS = [600, 640, 680, 720, 760]
OUT_W = 1080

def prepare_site(date):
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="promo_site_"))
    for name in ("index.html", "deals.json", "logo.png", "favicon.png", "apple-touch-icon.png"):
        if (ROOT / name).exists():
            shutil.copy(ROOT / name, tmp / name)
    if date:
        html = (tmp / "index.html").read_text(encoding="utf-8")
        new = html.replace("var TODAY = todayKST();", f"var TODAY = '{date}';", 1)
        if new == html:
            sys.exit("❌ index.html에서 'var TODAY = todayKST();'를 못 찾음 — --date 없이 게시일 0시 이후에 렌더하세요")
        (tmp / "index.html").write_text(new, encoding="utf-8")
    return tmp

def start_server(root):
    p = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT)], cwd=root,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1.2)
    return p

async def render(args, out):
    from playwright.async_api import async_playwright
    params = {"shot": "1"}
    if args.ids: params["ids"] = args.ids   # 통합글 캡처: 이 딜만 (빠른 필터 없이)
    else: params["quick"] = QUICK[args.mode]
    if args.cat: params["cat"] = args.cat
    if args.brand: params["brand"] = args.brand
    if args.q: params["q"] = args.q
    url = f"http://localhost:{PORT}/index.html?" + urllib.parse.urlencode(params)
    out.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch()
        chosen = None
        for w in WIDTHS:
            h = round(w * 1.25)
            pg = await b.new_page(viewport={"width": w, "height": h}, device_scale_factor=OUT_W / w)
            await pg.goto(url, wait_until="networkidle")
            await pg.wait_for_timeout(600)
            bottom, band = await pg.evaluate("(()=>{const l=document.getElementById('list');const k=l&&l.lastElementChild;const s=document.getElementById('shotband');return [k?Math.ceil(k.getBoundingClientRect().bottom):0, s?Math.floor(s.getBoundingClientRect().top):h]})()".replace('h]', f'{h}]'))
            if bottom and bottom <= band - 8:
                chosen = (w, h, pg); break
            await pg.close()
        if not chosen:
            w = WIDTHS[-1]; h = round(w * 1.25)
            pg = await b.new_page(viewport={"width": w, "height": h}, device_scale_factor=OUT_W / w)
            await pg.goto(url, wait_until="networkidle"); await pg.wait_for_timeout(600)
            chosen = (w, h, pg)
            print("⚠️ 목록이 한 화면에 다 안 들어감 — 필터를 좁히거나 모드를 바꾸세요")
        w, h, pg = chosen
        await pg.screenshot(path=str(out / "page.jpg"), type="jpeg", quality=92)
        count = (await pg.inner_text("#count")).strip()
        rows = await pg.evaluate("""[...document.querySelectorAll('#list > *')].map(e=>e.innerText.split('\\n').map(s=>s.trim()).filter(Boolean).slice(0,3).join(' | '))""")
        await b.close()
    print("주소 조건:", {k:v for k,v in params.items() if k!='shot'}, '+ 하단 띠(shot=1)')
    print(f"화면 폭: {w}px (1080×1350 저장)")
    print("개수:", count)
    for r in rows: print(" -", r)
    print("저장:", out / "page.jpg")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="today", choices=list(QUICK))
    ap.add_argument("--out", required=True)
    ap.add_argument("--cat", default="", help="분류 필터 (예: 버거·토스트, 카페)")
    ap.add_argument("--brand", default="", help="브랜드 필터, 쉼표로 여러 개")
    ap.add_argument("--q", default="", help="검색어")
    ap.add_argument("--ids", default="", help="통합글 캡처용 딜 id, 쉼표로 여러 개 (주면 --mode 무시)")
    ap.add_argument("--date", default="", help="기준 날짜 YYYY-MM-DD (예약 글용)")
    a = ap.parse_args()
    if a.date and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", a.date):
        sys.exit("❌ --date는 YYYY-MM-DD")
    site = prepare_site(a.date)
    srv = start_server(site)
    try:
        asyncio.run(render(a, pathlib.Path(a.out)))
    finally:
        srv.terminate()
        shutil.rmtree(site, ignore_errors=True)
