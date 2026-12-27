import os
import time
import datetime
import urllib.request
import urllib.parse
import urllib.error
import xml.etree.ElementTree as ET
import json
import gzip
import re
import math
import html

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
KEEPA_KEY = os.environ.get("KEEPA_API_KEY", "").strip()
KEEPA_API = "https://api.keepa.com"

PREP_COST = 1.65
UPS_COST = 0.45
PLACEMENT_FEE = 0.35
INBOUND_COST = round(PREP_COST + UPS_COST + PLACEMENT_FEE, 2)

MIN_AMZ_PRICE = 18.00
MIN_NET_PROFIT = 4.00
MIN_ROI = 18.0
MAX_BUDGET_PER_ITEM = 250.0
MAX_BUY_PRICE = 85.00
HISTORY_FILE = "seen_deals.json"
SCAN_HISTORY_FILE = "scan_history.json"
USER_AGENT = "Mozilla/5.0 (compatible; AMZMorningBot/6.2)"

HAZMAT_WORDS = [
    "propane", "butane", "fuel cylinder", "camp fuel", "lighter fluid",
    "aerosol", "spray paint", "flammable", "bleach", "lithium battery",
    "jump starter", "fire extinguisher", "bear spray", "pepper spray",
    "freon", "acetone", "torch",
]

IP_RISK_BRANDS = [
    "apple", "nike", "bose", "otterbox", "dyson", "beats", "roku", "gopro",
    "cricut", "yeti", "velcro", "popsockets", "trx", "beachbody", "nordic naturals",
    "amazon basics", "ring", "blink", "kindle", "fire tv", "echo", "solimo",
]

OA_BRANDS = [
    "OXO", "Rubbermaid", "Contigo", "Sistema", "Pyrex", "Corelle", "Bialetti", "Brita",
    "Zojirushi", "Thermos", "Lodge", "Cuisinart", "Wilton", "Nordic Ware", "Command", "Scotch",
    "3M", "Gorilla", "Loctite", "DAP", "JB Weld", "Irwin", "DEWALT", "Milwaukee",
    "Bosch", "Makita", "RIDGID", "Klein Tools", "Channellock", "Fiskars", "Terro", "Bonide",
    "Meguiars", "Chemical Guys", "Rain-X", "CeraVe", "Cetaphil", "La Roche-Posay", "Neutrogena", "Aveeno",
    "Eucerin", "Aquaphor", "Olay", "Nivea", "Bioderma", "Vanicream", "Differin", "PanOxyl",
    "Thayers", "OGX", "SheaMoisture", "Revlon", "Maybelline", "NYX", "Pilot", "Pentel",
    "Sharpie", "Expo", "Paper Mate", "Prismacolor", "Ticonderoga", "Scotch-Brite", "Swiffer", "O-Cedar",
    "Scrub Daddy", "Bissell", "KONG", "Nylabone", "Chuckit", "Furminator", "Arm & Hammer", "Natures Miracle",
    "Melissa & Doug", "Learning Resources", "Stanley", "Nalgene", "Braun", "Oral-B", "Philips Sonicare", "Waterpik",
    "Conair", "Remington", "Vicks", "Humidifier Filter",
]


def is_hazmat_or_ip(text, brand=""):
    combined = f"{text or ''} {brand or ''}".lower()
    for w in HAZMAT_WORDS:
        if w in combined:
            return True
    b_low = (brand or "").strip().lower()
    for b in IP_RISK_BRANDS:
        if b == b_low or f" {b} " in f" {combined} ":
            return True
    return False


def detect_pack_qty(title):
    t = (title or "").lower()
    for pat in [r"(\d+)\s*-?\s*pack", r"pack\s+of\s+(\d+)", r"set\s+of\s+(\d+)", r"(\d+)\s*pk\b", r"(\d+)\s*count\b"]:
        m = re.search(pat, t)
        if m:
            q = int(m.group(1))
            if 1 <= q <= 24:
                return q
    return 1


def keepa_get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        raw = resp.read()
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    return json.loads(raw.decode("utf-8"))


def analyze_keepa_phase2(stats):
    curr = stats.get("current") or []
    avg90 = stats.get("avg90") or []
    amz_curr = curr[0] if len(curr) > 0 and curr[0] is not None else -1
    amz_avg90 = avg90[0] if len(avg90) > 0 and avg90[0] is not None else -1
    bb_curr = curr[18] if len(curr) > 18 and curr[18] is not None and curr[18] > 0 else (curr[1] if len(curr) > 1 and curr[1] is not None else -1)
    bb_avg90 = avg90[18] if len(avg90) > 18 and avg90[18] is not None and avg90[18] > 0 else (avg90[1] if len(avg90) > 1 and avg90[1] is not None else -1)
    offers = curr[11] if len(curr) > 11 and curr[11] is not None and curr[11] >= 0 else 0
    offers_avg90 = avg90[11] if len(avg90) > 11 and avg90[11] is not None and avg90[11] >= 0 else 0
    drops30 = stats.get("salesRankDrops30") or 0
    amz_in_stock = amz_curr > 0
    price_spike = (amz_avg90 > 0 and bb_curr > 0 and bb_curr >= amz_avg90 * 1.14) or (bb_avg90 > 0 and bb_curr > 0 and bb_curr >= bb_avg90 * 1.14)
    sharp_drop = offers_avg90 > 0 and offers <= offers_avg90 * 0.72
    oos_spike = bool((not amz_in_stock) and drops30 >= 18 and (amz_avg90 > 0 or price_spike or sharp_drop))
    offer_trend = "stable"
    offer_note = ""
    if offers_avg90 > 0:
        if offers >= offers_avg90 * 1.5 and (offers - offers_avg90) >= 4:
            offer_trend = "rising_risk"
            offer_note = "⚠️ სელერების ტალღა"
        elif offers <= offers_avg90 * 0.72:
            offer_trend = "dropping_shortage"
            offer_note = "🔥 მარაგი იწურება"
    return {
        "amz_in_stock": amz_in_stock,
        "offers": offers,
        "offers_avg90": round(offers_avg90, 1) if offers_avg90 else 0,
        "drops30": drops30,
        "oos_spike": oos_spike,
        "offer_trend": offer_trend,
        "offer_note": offer_note,
    }


def extract_buy_price(title, desc):
    text = f"{title} {desc}"
    m = re.search(r"\$(\d+(?:\.\d{1,2})?)", text)
    if not m:
        return None
    price = float(m.group(1))
    if 2.0 <= price <= MAX_BUY_PRICE:
        return price
    return None


def clean_search_query(title):
    q = re.sub(r"\$\d+(?:\.\d{1,2})?", "", title)
    q = re.sub(r"@\s*[A-Za-z0-9 ._-]+", "", q)
    q = re.sub(r"[^A-Za-z0-9\s\-]", " ", q)
    words = [w for w in q.split() if len(w) > 1][:8]
    return " ".join(words).strip()


def evaluate_deal(title, link, desc, source_name):
    if is_hazmat_or_ip(f"{title} {desc}"):
        return None
    buy_price = extract_buy_price(title, desc)
    if buy_price is None:
        return None
    clean_q = clean_search_query(title)
    if len(clean_q) < 4:
        return None
    return {
        "title": title,
        "clean_query": clean_q,
        "link": link,
        "source": source_name,
        "buy_price": round(buy_price, 2),
        "store_pack_qty": detect_pack_qty(title),
        "pack_qty": detect_pack_qty(title),
    }


def query_keepa_live(query, buy_price, store_pack_qty=1):
    if not KEEPA_KEY:
        return {"found": False}, None
    try:
        url = f"{KEEPA_API}/search?key={KEEPA_KEY}&domain=1&type=product&term={urllib.parse.quote(query)}&stats=90"
        data = keepa_get_json(url)
        tokens_left = data.get("tokensLeft")
        products = data.get("products") or []
        if not products:
            return {"found": False}, tokens_left
        prod = products[0]
        asin = prod.get("asin", "")
        amz_title = prod.get("title") or query
        brand = prod.get("brand") or ""
        if is_hazmat_or_ip(amz_title, brand):
            return {"found": False}, tokens_left
        stats = prod.get("stats") or {}
        curr = stats.get("current") or []
        bb_cents = curr[18] if len(curr) > 18 and curr[18] is not None and curr[18] > 0 else (curr[1] if len(curr) > 1 and curr[1] is not None else -1)
        if bb_cents <= 0:
            return {"found": False}, tokens_left
        est_amz_price = round(bb_cents / 100.0, 2)
        fba_eff = round((prod.get("fbaFees") or {}).get("pickAndPackFee", 450) / 100.0, 2)
        if fba_eff <= 0:
            fba_eff = 4.50
        referral = round(est_amz_price * 0.15, 2)
        amz_pack_qty = detect_pack_qty(amz_title)
        eff_buy = buy_price
        if amz_pack_qty > store_pack_qty and buy_price > 0:
            units = math.ceil(amz_pack_qty / max(1, store_pack_qty))
            eff_buy = round(buy_price * units + 0.50, 2)
        net_profit = round(est_amz_price - fba_eff - referral - INBOUND_COST - eff_buy, 2)
        roi = round((net_profit / eff_buy) * 100, 1) if eff_buy > 0 else 0.0
        p2 = analyze_keepa_phase2(stats)
        upc_list = prod.get("upcList") or []
        return {
            "found": True,
            "asin": asin,
            "title": amz_title,
            "brand": brand,
            "upc": upc_list[0] if upc_list else "",
            "pack_qty": amz_pack_qty,
            "amz_url": f"https://www.amazon.com/dp/{asin}",
            "keepa_url": f"https://keepa.com/#!product/1-{asin}",
            "img": f"https://images-na.ssl-images-amazon.com/images/P/{asin}.01._SCLZZZZZZZ_.jpg",
            "oos_spike": p2["oos_spike"],
            "offer_trend": p2["offer_trend"],
            "offer_note": p2["offer_note"],
            "offers": p2["offers"],
            "offers_avg90": p2["offers_avg90"],
            "drops30": p2["drops30"],
            "amz_in_stock": p2["amz_in_stock"],
            "metrics": {
                "est_amz_price": est_amz_price,
                "fba_eff": fba_eff,
                "referral": referral,
                "adj_buy_price": eff_buy,
                "net_profit": net_profit,
                "roi": roi,
            },
        }, tokens_left
    except Exception:
        return {"found": False}, None


def fetch_reverse_leads(tokens_left):
    if not KEEPA_KEY or (tokens_left is not None and tokens_left <= 250):
        return [], tokens_left
    offset = (int(time.time() // 3600) * 15) % len(OA_BRANDS)
    rotated = [OA_BRANDS[(offset + i) % len(OA_BRANDS)] for i in range(15)]
    leads = []
    seen_asins = set()
    for brand in rotated:
        if tokens_left is not None and tokens_left <= 250:
            break
        try:
            url = f"{KEEPA_API}/search?key={KEEPA_KEY}&domain=1&type=product&term={urllib.parse.quote(brand)}&stats=90"
            data = keepa_get_json(url)
            if "tokensLeft" in data:
                tokens_left = data["tokensLeft"]
            for prod in data.get("products", []):
                asin = prod.get("asin")
                if not asin or asin in seen_asins:
                    continue
                seen_asins.add(asin)
                title = prod.get("title") or ""
                b_name = prod.get("brand") or brand
                if is_hazmat_or_ip(title, b_name):
                    continue
                pack_qty = detect_pack_qty(title)
                if pack_qty > 6:
                    continue
                stats = prod.get("stats") or {}
                p2 = analyze_keepa_phase2(stats)
                if p2["amz_in_stock"] or p2["offers"] < 4 or p2["drops30"] < 18:
                    continue
                curr = stats.get("current") or []
                bb_cents = curr[18] if len(curr) > 18 and curr[18] is not None and curr[18] > 0 else (curr[1] if len(curr) > 1 and curr[1] is not None else -1)
                if bb_cents <= 0:
                    continue
                amz_price = round(bb_cents / 100.0, 2)
                if amz_price < MIN_AMZ_PRICE:
                    continue
                fba_fee = round((prod.get("fbaFees") or {}).get("pickAndPackFee", 450) / 100.0, 2)
                if fba_fee <= 0:
                    fba_fee = 4.50
                referral = round(amz_price * 0.15, 2)
                max_buy = round(max(0.0, (amz_price - fba_fee - referral - INBOUND_COST) / 1.25), 2)
                if max_buy < 3.0:
                    continue
                max_buy_unit = round(max_buy / pack_qty, 2)
                upc_list = prod.get("upcList") or []
                leads.append({
                    "asin": asin,
                    "title": title,
                    "brand": b_name,
                    "upc": upc_list[0] if upc_list else "",
                    "amz_price": amz_price,
                    "buy_box": amz_price,
                    "fba_fee": fba_fee,
                    "referral": referral,
                    "max_buy": max_buy,
                    "max_buy_unit": max_buy_unit,
                    "pack_qty": pack_qty,
                    "offers": p2["offers"],
                    "offers_avg90": p2["offers_avg90"],
                    "drops30": p2["drops30"],
                    "oos_spike": p2["oos_spike"],
                    "offer_trend": p2["offer_trend"],
                    "offer_note": p2["offer_note"],
                    "amz_url": f"https://www.amazon.com/dp/{asin}",
                    "keepa_url": f"https://keepa.com/#!product/1-{asin}",
                    "img": f"https://images-na.ssl-images-amazon.com/images/P/{asin}.01._SCLZZZZZZZ_.jpg",
                })
        except Exception:
            continue
        time.sleep(0.25)
    leads.sort(key=lambda x: (x["oos_spike"], x["drops30"], x["max_buy"]), reverse=True)
    return leads[:24], tokens_left


def build_feed_sources():
    return [
        ("Slickdeals Popular", "https://slickdeals.net/newsearch.php?mode=frontpage&searcharea=deals&searchin=first&rss=1"),
    ]


def fetch_rss_items(source_name, url):
    items = []
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=15) as resp:
            xml_bytes = resp.read()
        root = ET.fromstring(xml_bytes)
        for item in root.findall(".//item")[:50]:
            title = html.unescape((item.findtext("title") or "").strip())
            link = (item.findtext("link") or "").strip()
            desc = html.unescape((item.findtext("description") or "").strip())
            if title and link:
                items.append((title, link, desc, source_name))
    except Exception:
        pass
    return items


def classify_tier(d):
    if d.get("est_amz_price", 0) >= MIN_AMZ_PRICE and d.get("net_profit", 0) >= MIN_NET_PROFIT and d.get("roi", 0) >= MIN_ROI and not d.get("amz_in_stock", False):
        return "green"
    if d.get("net_profit", 0) >= 1.5 and d.get("roi", 0) >= 8.0:
        return "watch"
    return "skip"


def send_telegram(text):
    if not BOT_TOKEN or not CHAT_ID:
        return
    try:
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        payload = urllib.parse.urlencode({"chat_id": CHAT_ID, "text": text, "disable_web_page_preview": "true"}).encode("utf-8")
        req = urllib.request.Request(url, data=payload, method="POST")
        urllib.request.urlopen(req, timeout=10)
    except Exception:
        pass


def main():
    total_scanned = 0
    candidates = []
    for src_name, src_url in build_feed_sources():
        for title, link, desc, s_name in fetch_rss_items(src_name, src_url):
            total_scanned += 1
            d = evaluate_deal(title, link, desc, s_name)
            if d:
                candidates.append(d)

    green_deals = []
    watch_deals = []
    tokens_left = None
    keepa_checked = 0

    for d in candidates[:20]:
        if tokens_left is not None and tokens_left <= 250:
            break
        k_res, t_left = query_keepa_live(d["clean_query"], d["buy_price"], d.get("store_pack_qty", 1))
        if t_left is not None:
            tokens_left = t_left
        keepa_checked += 1
        if k_res.get("found"):
            m = k_res["metrics"]
            d["asin"] = k_res["asin"]
            d["amz_title"] = k_res["title"]
            d["brand"] = k_res["brand"]
            d["upc"] = k_res["upc"]
            d["pack_qty"] = k_res["pack_qty"]
            d["buy_price"] = m["adj_buy_price"]
            d["est_amz_price"] = m["est_amz_price"]
            d["net_profit"] = m["net_profit"]
            d["roi"] = m["roi"]
            d["fba_fee"] = m["fba_eff"]
            d["referral"] = m["referral"]
            d["amz_url"] = k_res["amz_url"]
            d["keepa_url"] = k_res["keepa_url"]
            d["img"] = k_res["img"]
            d["oos_spike"] = k_res["oos_spike"]
            d["offer_trend"] = k_res["offer_trend"]
            d["offer_note"] = k_res["offer_note"]
            d["offers"] = k_res["offers"]
            d["offers_avg90"] = k_res["offers_avg90"]
            d["drops30"] = k_res["drops30"]
            d["amz_in_stock"] = k_res["amz_in_stock"]
            tier = classify_tier(d)
            if tier == "green":
                green_deals.append(d)
            elif tier == "watch":
                watch_deals.append(d)
        time.sleep(0.25)

    reverse_leads, tokens_left = fetch_reverse_leads(tokens_left)

    out = {
        "updated_at": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "rules": {
            "min_amz_price": MIN_AMZ_PRICE,
            "min_net_profit": MIN_NET_PROFIT,
            "min_roi": MIN_ROI,
            "max_buy_price": MAX_BUY_PRICE,
            "inbound_cost": INBOUND_COST,
        },
        "stats": {
            "total_scanned": total_scanned,
            "candidates": len(candidates),
            "keepa_checked": keepa_checked,
            "green_count": len(green_deals),
            "watch_count": len(watch_deals),
            "reverse_count": len(reverse_leads),
        },
        "keepa": {
            "enabled": bool(KEEPA_KEY),
            "tokens_left": tokens_left,
        },
        "green_deals": green_deals,
        "watch_deals": watch_deals,
        "reverse_leads": reverse_leads,
    }
    with open("deals.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    msg = f"AMZ Morning Bot Phase 2: Green={len(green_deals)}, Watch={len(watch_deals)}, Reverse={len(reverse_leads)}, Tokens={tokens_left}"
    send_telegram(msg)
    print(msg)


if __name__ == "__main__":
    main()
