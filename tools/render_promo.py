#!/usr/bin/env python3
"""홍보 게시물 이미지 2장 렌더 (1080×1350 JPEG).

  python3 tools/render_promo.py --mode today|endtoday|end3 --out /home/claude/out/promo_1214 [--n 8]

1) card.jpg  — 캡처 전용 요약 카드 (?capture=1&mode=..&n=..)
2) page.jpg  — 실제 페이지 첫 화면 (모드에 맞는 빠른 필터가 눌린 상태)
저장소 폴더를 로컬 서버(8766)로 띄워서 렌더한다. 필요: pip install playwright && playwright install chromium
"""
import argparse, asyncio, pathlib, subprocess, sys, time, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
PORT = 8766
QUICK = {"today": "", "endtoday": "quick=endtoday", "end3": "quick=end3"}

def ensure_server():
    try:
        urllib.request.urlopen(f"http://localhost:{PORT}/index.html", timeout=2); return None
    except Exception:
        p = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT)], cwd=ROOT,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(1.2); return p

async def render(mode, out, n):
    from playwright.async_api import async_playwright
    out.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 540, "height": 675}, device_scale_factor=2)
        await pg.goto(f"http://localhost:{PORT}/index.html?capture=1&mode={mode}&n={n}", wait_until="networkidle")
        await pg.screenshot(path=str(out / "card.jpg"), type="jpeg", quality=92)
        head = (await pg.inner_text(".cap-h")).replace("\n", " ")
        rows = await pg.eval_on_selector_all(".cap-row", "els=>els.map(e=>e.innerText.replace(/\\n/g,' | '))")
        pg2 = await b.new_page(viewport={"width": 432, "height": 540}, device_scale_factor=2.5)
        q = QUICK.get(mode, "")
        await pg2.goto(f"http://localhost:{PORT}/index.html" + (f"?{q}" if q else ""), wait_until="networkidle")
        await pg2.screenshot(path=str(out / "page.jpg"), type="jpeg", quality=92)
        await b.close()
    print("제목:", head)
    for r in rows: print(" -", r)
    print("저장:", out / "card.jpg", out / "page.jpg")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="today", choices=list(QUICK))
    ap.add_argument("--out", required=True)
    ap.add_argument("--n", type=int, default=8)
    a = ap.parse_args()
    srv = ensure_server()
    try: asyncio.run(render(a.mode, pathlib.Path(a.out), a.n))
    finally:
        if srv: srv.terminate()
