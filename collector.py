"""항공권 수집기 (GitHub Actions용): config.json 의 노선을 조회해 data.json 을 갱신하고,
목표가 이하가 나오면 텔레그램으로 알려줍니다.
- 키는 환경변수 IGNAV_KEY (GitHub Secrets). 내 컴퓨터에서 직접 돌릴 땐 실행 후 입력창에 붙여넣어도 돼요.
- 텔레그램은 선택: TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID 가 있을 때만 알림을 보내요.
- 자동 실행용 옵션: python collector.py --yes (호출 확인 질문을 건너뜀)
"""
import getpass
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(HERE, "config.json")
OUTPUT = os.path.join(HERE, "data.json")
MARKET = "KR"
REALERT_DAYS = 7  # 같은 가격대 알림을 다시 보내기까지의 최소 일수

try:
    sys.stdout.reconfigure(errors="replace")
except Exception:
    pass


def search(key, origin, dest, day, airlines):
    body = json.dumps({
        "origin": origin, "destination": dest, "departure_date": day, "market": MARKET,
        "max_stops": 0, "airlines_include": list(airlines),
    }).encode()
    req = urllib.request.Request(
        "https://ignav.com/api/fares/one-way", data=body, method="POST",
        headers={"X-Api-Key": key, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            data = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return None, f"HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:200]}", e.code
    except Exception as e:
        return None, f"{type(e).__name__}", None
    fares = {}
    for it in data.get("itineraries", []):
        amount = (it.get("price") or {}).get("amount")
        out = it.get("outbound") or {}
        segs = out.get("segments") or []
        if amount is None or not segs:
            continue
        code = segs[0].get("marketing_carrier_code")
        name = airlines.get(code) or out.get("carrier") or code or "?"
        fares[name] = min(amount, fares.get(name, amount))
    return fares, None, None


def telegram(text):
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat:
        return False
    data = urllib.parse.urlencode({"chat_id": chat, "text": text}).encode()
    try:
        urllib.request.urlopen(
            urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage", data=data), timeout=30)
        return True
    except Exception as e:  # 토큰이 오류 문구에 섞이지 않게 종류만 출력
        print("텔레그램 전송 실패:", type(e).__name__)
        return False


def main():
    with open(CONFIG, encoding="utf-8") as f:
        cfg = json.load(f)
    origin, airlines = cfg.get("origin", "ICN"), cfg["airlines"]
    sp = cfg.get("sampling", {})
    routes = [r for r in cfg["routes"] if r.get("enabled", True)]
    today = date.today()
    days = [(today + timedelta(days=sp.get("first_day_offset", 14) + sp.get("step_days", 7) * i)).isoformat()
            for i in range(sp.get("samples", 8))]
    calls = len(routes) * len(days)

    key = os.environ.get("IGNAV_KEY", "").strip()
    if not key:
        key = getpass.getpass("Ignav API 키를 붙여넣고 엔터 (화면에 안 보여요): ").strip()
    if not key:
        print("키가 없어서 종료합니다.")
        sys.exit(1)
    print(f"노선 {len(routes)}개 x 날짜 {len(days)}개 = API 호출 {calls}번 (이번 실행 최대 약 ${calls * 0.002:.2f})")
    if "--yes" not in sys.argv and input("진행할까요? (y/n): ").strip().lower() != "y":
        print("취소했어요.")
        return

    try:
        with open(OUTPUT, encoding="utf-8") as f:
            store = json.load(f)
    except Exception:
        store = {}
    store.update({"origin": origin, "currency": "KRW"})
    store["airlines"] = airlines
    old_routes = store.get("routes", {})
    new_routes, ok_calls, alerts = {}, 0, []
    now = datetime.now(timezone.utc)

    for rt in routes:
        code = rt["code"]
        prev = old_routes.get(code, {})
        r = {"name": rt["name"], "target": rt.get("target"), "fares": {},
             "history": prev.get("history", []), "alerted": prev.get("alerted")}
        best = None
        print(f"\n=== {origin} → {code} ({rt['name']}) ===")
        for day in days:
            fares, err, status = search(key, origin, code, day, airlines)
            time.sleep(0.3)
            if err:
                print(f"  {day}: 오류 {err}")
                if status in (401, 402, 403):
                    print("API 키 또는 계정 상태에 문제가 있어요. 중단합니다. (data.json 은 바뀌지 않았어요)")
                    sys.exit(1)
                continue
            ok_calls += 1
            r["fares"][day] = fares
            if fares:
                air, price = min(fares.items(), key=lambda x: x[1])
                print(f"  {day}: {air} {price:,.0f}원")
                if best is None or price < best[0]:
                    best = (price, air, day)
            else:
                print(f"  {day}: 직항 LCC 없음")
        if best:
            checked = date.today().isoformat()
            entry = {"checked": checked, "cheapest": best[0], "airline": best[1], "depart": best[2]}
            r["history"] = ([h for h in r["history"] if h.get("checked") != checked] + [entry])[-400:]
            target = rt.get("target")
            if target and best[0] <= target:
                last = r["alerted"] or {}
                try:
                    age = (now - datetime.fromisoformat(last["at"])).days
                except Exception:
                    age = 10 ** 6
                if not last or best[0] < last.get("price", 0) or age >= REALERT_DAYS:
                    alerts.append((r, best, target))
                    r["alerted"] = {"price": best[0], "at": now.isoformat()}
        new_routes[code] = r

    if ok_calls == 0:
        print("가져온 데이터가 하나도 없어요. data.json 은 바뀌지 않았어요.")
        sys.exit(1)

    store["routes"] = new_routes
    store["updated"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    with open(OUTPUT, "w", encoding="utf-8") as f:
        json.dump(store, f, ensure_ascii=False, indent=1)
    print(f"\n완료! data.json 저장 (성공 호출 {ok_calls}/{calls})")

    for r, (price, air, day), target in alerts:
        text = f"✈️ {r['name']} 특가! {air} {price:,.0f}원 (편도, {day} 출발)\n목표가 {target:,.0f}원 이하예요."
        print("알림:", text.replace("\n", " "), "→", "전송됨" if telegram(text) else "전송 안 함(텔레그램 미설정)")


main()
