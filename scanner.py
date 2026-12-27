import csv
import gzip
import html
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

KEEPA_KEY = os.environ.get("KEEPA_API_KEY", "").strip()
TG_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TG_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()

RSS_FEEDS = [
    ("Slickdeals", "https://slickdeals.net/newsearch.php?mode=frontpage&searcharea=deals&searchin=first&rss=1"),
    ("DealNews", "https://www.dealnews.com/?rss=1"),
]

OA_BRANDS = [
    "CeraVe", "Neutrogena", "La Roche-Posay", "Cetaphil", "Aveeno", "Eucerin",
    "Olay", "Garnier", "Maybelline", "Revlon", "Burt's Bees", "Oral-B",
    "Crest", "Colgate", "Gillette", "Dove", "Nivea", "Degree",
    "Tide", "Gain", "Cascade", "Dawn", "Lysol", "Clorox",
    "Swiffer", "Ziploc", "Reynolds", "Rubbermaid", "Pyrex", "OXO",
    "Thermos", "Contigo", "Sharpie", "Expo", "Paper Mate", "Pilot",
    "Scotch", "Command", "Gorilla", "WD-40", "Duracell", "Energizer",
    "Anker", "Logitech", "SanDisk", "JBL", "Purina", "Greenies",
    "Arm & Hammer", "Tylenol", "Advil", "Zyrtec", "Claritin", "Liquid I.V.",
]

KNOWN_BRANDS = {b.lower() for b in OA_BRANDS} | {
    "sony", "bose", "apple", "samsung", "lg", "ninja", "kitchenaid", "cuisinart",
    "instant pot", "keurig", "nespresso", "vitamix", "dyson", "shark", "irobot",
    "dewalt", "makita", "milwaukee", "bosch", "ryobi", "craftsman", "stanley",
    "yeti", "hydro flask", "lego", "hasbro", "mattel", "fisher-price", "nerf",
    "nike", "adidas", "under armour", "columbia", "north face", "carhartt",
    "phillips", "philips", "braun", "waterpik", "fitbit", "garmin", "roborock",
}

IP_BRANDS = {
    "apple", "beats", "bose", "sony", "nike", "adidas", "gucci", "rolex",
    "louis vuitton", "chanel", "dyson", "vitamix", "keurig", "nespresso",
    "microsoft", "xbox", "playstation", "nintendo", "gopro", "patagonia",
}

HAZMAT_WORDS = [
    "lithium", "battery", "batteries", "aerosol", "flammable", "spray",
    "compressed gas", "propane", "butane", "perfume", "cologne", "nail polish",
    "acetone", "bleach", "ammonia", "acid", "pesticide", "fertilizer",
    "alcohol", "hand sanitizer", "lighter", "matches", "fireworks",
]

EXCLUDED_KEYWORDS = [
    "gift card", "egift", "digital code", "subscription", "membership",
    "streaming", "airline", "hotel", "flight", "voucher", "freebie",
    "refurbished", "renewed", "used", "open box", "pre-owned",
]


def http_get_raw(url, timeout=20):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; AMZMorningBot/2.0)",
            "Accept-Encoding": "gzip",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
        if raw[:2] == b"\x1f\x8b":
            raw = gzip.decompress(raw)
        return raw


def http_get_json(url, timeout=20):
    try:
        raw = http_get_raw(url, timeout=timeout)
        return json.loads(raw.decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as e:
        print(f"HTTP {e.code} on {url.split('?')[0]}: {e.reason}")
        return None
    except Exception as e:
        print(f"Request error on {url.split('?')[0]}: {e}")
        return None


def get_tokens_left():
    if not KEEPA_KEY:
        return None
    url = f"https://api.keepa.com/token?key={KEEPA_KEY}"
    data = http_get_json(url, timeout=15)
    if isinstance(data, dict):
        return data.get("tokensLeft")
    return None


def detect_pack_qty(title):
    t = str(title or "")
    patterns = [
        r"\bpack\s+of\s+(\d+)\b",
        r"\b(\d+)\s*[-\s]?\s*pack\b",
        r"\b(\d+)\s*[-\s]?\s*(?:count|ct)\b",
        r"\bset\s+of\s+(\d+)\b",
        r"\((\d+)\s*(?:pk|pack|ct|count)\)",
    ]
    for pat in patterns:
        m = re.search(pat, t, re.IGNORECASE)
        if m:
            try:
                q = int(m.group(1))
                if 1 < q <= 100:
                    return q
            except ValueError:
                pass
    return 1


def extract_price(text):
    if not text:
        return None
    matches = re.findall(r"\$(\d{1,4}(?:,\d{3})*(?:\.\d{2})?)", str(text))
    for m in matches:
        try:
            val = float(m.replace(",", ""))
            if 3.0 <= val <= 500.0:
                return val
        except ValueError:
            pass
    return None


def extract_asin(text):
    if not text:
        return None
    m = re.search(r"\b(B0[A-Z0-9]{8})\b", str(text))
    return m.group(1) if m else None


def has_brand_or_model(title):
    t = str(title or "").lower()
    if any(b in t for b in KNOWN_BRANDS):
        return True
    if re.search(r"\b[a-z]{1,4}\d{2,5}[a-z0-9\-]*\b", t):
        return True
    return False


def clean_search_term(title):
    t = html.unescape(str(title or ""))
    t = re.sub(r"\$\d[\d,\.]*", " ", t)
    t = re.sub(r"\[[^\]]*\]|\([^\)]*\)", " ", t)
    t = re.sub(r"[^a-zA-Z0-9\s\-']", " ", t)
    words = [w for w in t.split() if len(w) > 1]
    return " ".join(words[:7])


def is_ip_brand(brand, title):
    b = str(brand or "").lower()
    t = str(title or "").lower()
    return any(ip in b or ip in t for ip in IP_BRANDS)


def is_hazmat(title, product=None):
    t = str(title or "").lower()
    if any(w in t for w in HAZMAT_WORDS):
        return True
    if product and product.get("isHazmat"):
        return True
    return False


def is_oversize_liquid(title, sell_price, fba_fee, max_buy_unit, weight_kg=0.5):
    t = str(title or "").lower()
    if sell_price > 0 and fba_fee > sell_price * 0.38:
        return True
    if max_buy_unit is not None and max_buy_unit < 3.0:
        return True
    if weight_kg and weight_kg > 3.5:
        return True
    m_oz = re.search(r"\b(\d+(?:\.\d+)?)\s*(?:fl\s*)?oz\b", t)
    if m_oz and float(m_oz.group(1)) >= 100:
        return True
    return False


def parse_keepa_product(p):
    if not isinstance(p, dict) or not p.get("asin"):
        return None
    stats = p.get("stats") or {}
    curr = stats.get("current") or []
    avg90 = stats.get("avg90") or []

    def cents_to_usd(val):
        if val is None or val <= 0:
            return None
        return round(val / 100.0, 2)

    amz_curr = cents_to_usd(curr[0] if len(curr) > 0 else None)
    new_curr = cents_to_usd(curr[1] if len(curr) > 1 else None)
    buybox_curr = cents_to_usd(curr[18] if len(curr) > 18 else None)
    new_avg90 = cents_to_usd(avg90[1] if len(avg90) > 1 else None)
    buybox_avg90 = cents_to_usd(avg90[18] if len(avg90) > 18 else None)

    sell = buybox_curr or new_curr or buybox_avg90 or new_avg90 or amz_curr
    if not sell or sell <= 0:
        return None

    bsr = None
    if len(curr) > 3 and curr[3] and curr[3] > 0:
        bsr = int(curr[3])
    elif len(avg90) > 3 and avg90[3] and avg90[3] > 0:
        bsr = int(avg90[3])

    drops30 = int(stats.get("salesRankDrops30") or 0)
    offers = int(stats.get("totalOfferCount") or (curr[11] if len(curr) > 11 and curr[11] and curr[11] > 0 else 0) or 0)
    amz_seller = bool(amz_curr is not None and amz_curr > 0)

    fba_fees = p.get("fbaFees") or {}
    pick_pack = fba_fees.get("pickAndPackFee")
    if pick_pack and pick_pack > 0:
        base_fba = round(pick_pack / 100.0, 2)
    else:
        base_fba = round(max(3.22, min(14.0, sell * 0.22)), 2)

    weight_g = p.get("packageWeight") or p.get("itemWeight") or 450
    weight_kg = round(max(0.1, weight_g / 1000.0), 2) if weight_g > 0 else 0.45

    imgs = str(p.get("imagesCSV") or "").split(",")
    img_url = f"https://images-na.ssl-images-amazon.com/images/I/{imgs[0]}" if imgs and imgs[0] else ""

    return {
        "asin": p.get("asin"),
        "title": p.get("title") or "",
        "brand": p.get("brand") or "",
        "sell": sell,
        "base_fba": base_fba,
        "bsr": bsr or 999999,
        "drops30": drops30,
        "offers": offers,
        "amz_seller": amz_seller,
        "weight_kg": weight_kg,
        "pack_qty": max(1, int(p.get("packageQuantity") or detect_pack_qty(p.get("title") or ""))),
        "image": img_url,
    }


def keepa_search(term, tokens_left):
    if not KEEPA_KEY or not term:
        return [], tokens_left
    url = (
        f"https://api.keepa.com/search?key={KEEPA_KEY}"
        f"&domain=1&type=product&term={urllib.parse.quote(term)}&stats=90"
    )
    res = http_get_json(url, timeout=25)
    if not isinstance(res, dict):
        return [], tokens_left
    tokens_left = res.get("tokensLeft", tokens_left)
    return res.get("products") or [], tokens_left


def keepa_product(asin, tokens_left):
    if not KEEPA_KEY or not asin:
        return None, tokens_left
    url = f"https://api.keepa.com/product?key={KEEPA_KEY}&domain=1&asin={asin}&stats=90"
    res = http_get_json(url, timeout=20)
    if not isinstance(res, dict):
        return None, tokens_left
    tokens_left = res.get("tokensLeft", tokens_left)
    prods = res.get("products") or []
    return (prods[0] if prods else None), tokens_left


def fetch_rss_items():
    items = []
    for source, url in RSS_FEEDS:
        try:
            raw = http_get_raw(url, timeout=15)
            root = ET.fromstring(raw)
            for node in root.findall(".//item")[:35]:
                title = (node.findtext("title") or "").strip()
                link = (node.findtext("link") or "").strip()
                desc = (node.findtext("description") or "").strip()
                if not title:
                    continue
                items.append({
                    "source": source,
                    "title": html.unescape(title),
                    "link": link,
                    "desc": html.unescape(desc),
                })
        except Exception as e:
            print(f"RSS error ({source}): {e}")
    return items


def fetch_reverse_leads(tokens_left, blocked):
    leads = []
    seen_asins = set()
    day_idx = datetime.now(timezone.utc).timetuple().tm_yday
    start = (day_idx * 7) % len(OA_BRANDS)
    rotated = OA_BRANDS[start:] + OA_BRANDS[:start]
    brands_to_check = rotated[:7]
    brands_checked = 0

    for brand in brands_to_check:
        if tokens_left is not None and tokens_left < 60:
            print(f"Stopping Reverse Leads early: tokens_left={tokens_left}")
            break
        products, tokens_left = keepa_search(brand, tokens_left)
        brands_checked += 1
        for p in products:
            kp = parse_keepa_product(p)
            if not kp or kp["asin"] in seen_asins:
                continue
            sell = kp["sell"]
            base_fba = kp["base_fba"]
            if not (20.0 <= sell <= 115.0):
                continue
            if base_fba > sell * 0.38:
                continue
            if kp["amz_seller"]:
                continue
            if not (3 <= kp["offers"] <= 26):
                continue
            if kp["drops30"] < 15:
                continue
            if is_ip_brand(kp["brand"], kp["title"]):
                blocked["ip"] += 1
                continue
            if is_hazmat(kp["title"], p):
                blocked["hazmat"] += 1
                continue

            referral = sell * 0.15
            prep_ship = 1.50
            min_profit = max(3.0, sell * 0.12)
            max_buy_unit = round(sell - referral - base_fba - prep_ship - min_profit, 2)
            if max_buy_unit < 3.50:
                continue
            if is_oversize_liquid(kp["title"], sell, base_fba, max_buy_unit, kp["weight_kg"]):
                blocked["oversize"] += 1
                continue

            seen_asins.add(kp["asin"])
            leads.append({
                "asin": kp["asin"],
                "title": kp["title"][:110],
                "brand": kp["brand"] or brand,
                "sell_price": sell,
                "fba_fee": base_fba,
                "max_buy_unit": max_buy_unit,
                "weight_kg": kp["weight_kg"],
                "bsr": kp["bsr"],
                "drops30": kp["drops30"],
                "offers": kp["offers"],
                "pack_qty": kp["pack_qty"],
                "image": kp["image"],
            })

    leads.sort(key=lambda x: (x["drops30"], x["max_buy_unit"]), reverse=True)
    return leads[:18], tokens_left, brands_checked


def main():
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    blocked = {
        "excluded": 0,
        "no_price": 0,
        "bad_price": 0,
        "no_keepa_match": 0,
        "ip": 0,
        "hazmat": 0,
        "oversize": 0,
        "low_profit": 0,
    }

    tokens_left = get_tokens_left()
    print(f"Initial Keepa tokens_left={tokens_left}")
    if tokens_left is not None and tokens_left < 50:
        print("Tokens < 50, sleeping 60s for Keepa refill...")
        time.sleep(60)
        tokens_left = get_tokens_left()
        print(f"After sleep tokens_left={tokens_left}")

    raw_items = fetch_rss_items()
    candidates = []
    for item in raw_items:
        t_low = item["title"].lower()
        if any(kw in t_low for kw in EXCLUDED_KEYWORDS):
            blocked["excluded"] += 1
            continue
        price = extract_price(item["title"]) or extract_price(item["desc"])
        if price is None:
            blocked["no_price"] += 1
            continue
        if not (6.0 <= price <= 85.0):
            blocked["bad_price"] += 1
            continue
        asin = extract_asin(item["link"]) or extract_asin(item["desc"]) or extract_asin(item["title"])
        score = (2 if asin else 0) + (1 if has_brand_or_model(item["title"]) else 0)
        if score == 0:
            continue
        candidates.append({**item, "buy_price": price, "asin": asin, "score": score})

    candidates.sort(key=lambda x: x["score"], reverse=True)

    green_deals = []
    watch_deals = []
    rss_checked = 0
    keepa_checked = 0
    seen_deal_asins = set()

    for c in candidates[:10]:
        if tokens_left is not None and tokens_left < 180:
            print(f"Stopping RSS Keepa checks early: tokens_left={tokens_left} < 180")
            break
        raw_prod = None
        if c["asin"]:
            raw_prod, tokens_left = keepa_product(c["asin"], tokens_left)
            rss_checked += 1
        else:
            term = clean_search_term(c["title"])
            if len(term) < 4:
                continue
            prods, tokens_left = keepa_search(term, tokens_left)
            rss_checked += 1
            if prods:
                raw_prod = prods[0]

        if not raw_prod:
            blocked["no_keepa_match"] += 1
            continue

        kp = parse_keepa_product(raw_prod)
        if not kp or kp["asin"] in seen_deal_asins:
            blocked["no_keepa_match"] += 1
            continue

        keepa_checked += 1
        if is_ip_brand(kp["brand"], kp["title"]):
            blocked["ip"] += 1
            continue
        if is_hazmat(kp["title"], raw_prod):
            blocked["hazmat"] += 1
            continue

        buy = c["buy_price"]
        sell = kp["sell"]
        referral = round(sell * 0.15, 2)
        fba = kp["base_fba"]
        prep_ship = 1.50
        profit = round(sell - buy - referral - fba - prep_ship, 2)
        roi = round((profit / buy) * 100.0, 1) if buy > 0 else 0.0

        if is_oversize_liquid(kp["title"], sell, fba, profit, kp["weight_kg"]):
            blocked["oversize"] += 1
            continue
        if profit < 2.50 or roi < 15.0:
            blocked["low_profit"] += 1
            continue

        seen_deal_asins.add(kp["asin"])
        deal_obj = {
            "source": c["source"],
            "title": kp["title"][:110],
            "url": c["link"],
            "asin": kp["asin"],
            "brand": kp["brand"],
            "buy_price": buy,
            "sell_price": sell,
            "fba_fee": fba,
            "profit": profit,
            "roi": roi,
            "bsr": kp["bsr"],
            "drops30": kp["drops30"],
            "offers": kp["offers"],
            "amz_seller": kp["amz_seller"],
            "image": kp["image"],
        }
        if profit >= 4.0 and roi >= 25.0 and not kp["amz_seller"] and kp["drops30"] >= 10:
            green_deals.append(deal_obj)
        else:
            watch_deals.append(deal_obj)

    reverse_leads, tokens_left, reverse_brands_checked = fetch_reverse_leads(tokens_left, blocked)

    out = {
        "updated_at": now_iso,
        "generated_at": now_iso,
        "rules": {
            "min_roi": 25,
            "min_profit": 4.0,
            "min_drops30": 15,
            "min_offers": 3,
            "max_offers": 26,
            "reverse_min_sell": 20,
            "reverse_max_sell": 115,
            "reverse_min_buy": 3.5,
        },
        "keepa": {
            "domain": 1,
            "stats_days": 90,
            "tokens_left": tokens_left,
        },
        "stats": {
            "scanned": len(raw_items),
            "candidates": len(candidates),
            "rss_checked": rss_checked,
            "keepa_checked": keepa_checked,
            "reverse_brands_checked": reverse_brands_checked,
            "green_count": len(green_deals),
            "watch_count": len(watch_deals),
            "reverse_count": len(reverse_leads),
            "tokens_left": tokens_left,
            "blocked": blocked,
        },
        "green_deals": green_deals,
        "watch_deals": watch_deals,
        "reverse_leads": reverse_leads,
    }

    with open("deals.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)

    with open("deals.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["type", "asin", "title", "buy_price", "sell_price", "profit", "roi", "bsr", "drops30"])
        for d in green_deals:
            w.writerow(["GREEN", d["asin"], d["title"], d["buy_price"], d["sell_price"], d["profit"], d["roi"], d["bsr"], d["drops30"]])
        for d in watch_deals:
            w.writerow(["WATCH", d["asin"], d["title"], d["buy_price"], d["sell_price"], d["profit"], d["roi"], d["bsr"], d["drops30"]])
        for r in reverse_leads:
            w.writerow(["REVERSE", r["asin"], r["title"], r["max_buy_unit"], r["sell_price"], "-", "-", r["bsr"], r["drops30"]])

    print(
        f"Done! green={len(green_deals)} watch={len(watch_deals)} "
        f"reverse={len(reverse_leads)} tokens_left={tokens_left}"
    )


if __name__ == "__main__":
    main()
