import os
import sys
import json
import re
import time
import csv
import datetime
import types
import urllib.request as _ur
import urllib.parse as _up
import xml.etree.ElementTree as ET


class _Resp:
    def __init__(self, code, content):
        self.status_code = code
        self.content = content
        self.text = content.decode("utf-8", "replace")

    def json(self):
        return json.loads(self.text)


def _req(method, url, headers=None, params=None, json_body=None, timeout=20):
    if params:
        url += ("&" if "?" in url else "?") + _up.urlencode(params)
    data = json.dumps(json_body).encode("utf-8") if json_body is not None else None
    hdrs = dict(headers or {})
    if json_body is not None:
        hdrs.setdefault("Content-Type", "application/json")
    req = _ur.Request(url, data=data, headers=hdrs, method=method)
    with _ur.urlopen(req, timeout=timeout) as r:
        return _Resp(r.status, r.read())


requests = types.SimpleNamespace(
    get=lambda url, **kw: _req("GET", url, headers=kw.get("headers"), params=kw.get("params"), timeout=kw.get("timeout", 20)),
    post=lambda url, **kw: _req("POST", url, headers=kw.get("headers"), params=kw.get("params"), json_body=kw.get("json"), timeout=kw.get("timeout", 20)),
)

KEEPA_KEY = os.environ.get("KEEPA_API_KEY", "").strip()
TG_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TG_CHAT = os.environ.get("TELEGRAM_CHAT_ID", "").strip()

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "application/rss+xml, application/xml, text/xml, */*;q=0.8",
}

FEED_SPECS = [
    ("Slickdeals Frontpage", "slickdeals.net", "/newsearch.php?mode=frontpage&searcharea=deals&searchin=first&rss=1"),
    ("Slickdeals Popular", "slickdeals.net", "/newsearch.php?mode=popdeals&searcharea=deals&searchin=first&rss=1"),
    ("Slickdeals Hot Deals", "slickdeals.net", "/newsearch.php?src=SearchBarV2&q=&searcharea=deals&searchin=first&rss=1"),
    ("DealNews Main", "www.dealnews.com", "/?rss=1"),
    ("DealNews Home", "www.dealnews.com", "/c142/Home-Garden/?rss=1"),
    ("DealNews Health", "www.dealnews.com", "/c196/Health-Beauty/?rss=1"),
    ("DealNews Tech", "www.dealnews.com", "/c142/Electronics/?rss=1"),
    ("BensBargains", "bensbargains.com", "/feed/"),
]

RSS_FEEDS = [(name, f"https://{host}{path}") for name, host, path in FEED_SPECS]

IP_RISK_BRANDS = {
    "apple", "nike", "lego", "sony", "nintendo", "dyson", "bose", "beats",
    "samsung", "canon", "nikon", "gopro", "rolex", "gucci", "prada", "chanel",
    "louis vuitton", "ray-ban", "oakley", "yeti", "patagonia", "north face",
    "lululemon", "dewalt", "milwaukee", "makita", "weber", "kitchenaid",
    "vitamix", "keurig", "nespresso", "microsoft", "xbox", "playstation",
}

EXCLUDED_KEYWORDS = [
    "gift card", "egift", "digital code", "subscription", "membership",
    "streaming", "airline", "hotel", "flight", "voucher", "freebie",
]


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


def is_oversize_liquid(title, sell_price, fba_fee, max_buy_unit, weight_kg=0.5):
    t = str(title or "").lower()
    if sell_price > 0 and fba_fee > sell_price * 0.38:
        return True
    if max_buy_unit is not None and max_buy_unit < 3.0:
        return True
    if weight_kg > 3.5:
        return True
    m_oz = re.search(r"\b(\d+(?:\.\d+)?)\s*(?:fl\s*)?oz\b", t)
    if m_oz and float(m_oz.group(1)) >= 100:
        return True
    return False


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
    m = re.search(r"/(?:dp|gp/product)/([A-Z0-9]{10})", str(text))
    return m.group(1) if m else None


def clean_search_term(title):
    t = re.sub(r"\$\d+(?:,\d{3})*(?:\.\d{2})?", "", str(title or ""))
    t = re.sub(r"\b(free shipping|w/|coupon|off|save \d+%?|deal|hot)\b", "", t, flags=re.IGNORECASE)
    t = re.sub(r"[^a-zA-Z0-9\s\-]", " ", t)
    words = [w for w in t.split() if len(w) > 1]
    return " ".join(words[:7])


def fetch_rss_deals():
    deals = []
    seen_links = set()
    for name, url in RSS_FEEDS:
        try:
            resp = requests.get(url, headers=HEADERS, timeout=20)
            if resp.status_code != 200 or not resp.text:
                continue
            root = ET.fromstring(resp.content)
            items = root.findall(".//item")
            if not items:
                items = root.findall(".//{http://www.w3.org/2005/Atom}entry")
            for item in items:
                title_el = item.find("title")
                if title_el is None:
                    title_el = item.find("{http://www.w3.org/2005/Atom}title")
                link_el = item.find("link")
                if link_el is None:
                    link_el = item.find("{http://www.w3.org/2005/Atom}link")
                desc_el = item.find("description")
                if desc_el is None:
                    desc_el = item.find("{http://www.w3.org/2005/Atom}summary")

                title = (title_el.text or "").strip() if title_el is not None else ""
                link = ""
                if link_el is not None:
                    link = (link_el.text or link_el.attrib.get("href") or "").strip()
                desc = (desc_el.text or "").strip() if desc_el is not None else ""

                if not title or not link or link in seen_links:
                    continue
                seen_links.add(link)
                price = extract_price(title) or extract_price(desc)
                asin = extract_asin(link) or extract_asin(desc)
                deals.append({
                    "source": name,
                    "title": title,
                    "url": link,
                    "buy_price": price,
                    "asin": asin,
                })
        except Exception as e:
            print(f"RSS error {name}: {e}")
    return deals


def keepa_get_products(asins):
    if not KEEPA_KEY or not asins:
        return [], None
    url = "https://api.keepa.com/product"
    params = {
        "key": KEEPA_KEY,
        "domain": 1,
        "asin": ",".join(asins[:50]),
        "stats": 90,
        "buybox": 1,
    }
    try:
        r = requests.get(url, params=params, timeout=30)
        if r.status_code == 200:
            data = r.json()
            return data.get("products", []), data.get("tokensLeft")
    except Exception as e:
        print(f"Keepa product error: {e}")
    return [], None


def keepa_search_asin(term):
    if not KEEPA_KEY or not term:
        return None
    try:
        r = requests.get(
            "https://api.keepa.com/search",
            params={"key": KEEPA_KEY, "domain": 1, "type": "product", "term": term},
            timeout=20,
        )
        if r.status_code == 200:
            prods = r.json().get("products", [])
            if prods:
                return prods[0].get("asin")
    except Exception:
        pass
    return None


def parse_keepa_product(p):
    asin = p.get("asin", "")
    title = p.get("title") or ""
    brand = p.get("brand") or ""
    stats = p.get("stats") or {}
    cur = stats.get("current") or []

    def cents_to_usd(idx):
        if idx < len(cur) and cur[idx] and cur[idx] > 0:
            return round(cur[idx] / 100.0, 2)
        return None

    sell = cents_to_usd(18) or cents_to_usd(1) or cents_to_usd(0) or 0.0
    if sell <= 0:
        avg90 = stats.get("avg90") or []
        if len(avg90) > 1 and avg90[1] and avg90[1] > 0:
            sell = round(avg90[1] / 100.0, 2)

    bsr = None
    if len(cur) > 3 and cur[3] and cur[3] > 0:
        bsr = int(cur[3])

    fba_obj = p.get("fbaFees") or {}
    pick_pack = (fba_obj.get("pickAndPackFee") or 0) / 100.0
    ref_fee = round(sell * 0.15, 2) if sell > 0 else 0.0
    fba_fee = round(pick_pack + ref_fee, 2) if pick_pack > 0 else round(sell * 0.15 + 4.5, 2)

    pkg_weight_g = p.get("packageWeight") or 0
    weight_kg = round(pkg_weight_g / 1000.0, 2) if pkg_weight_g and pkg_weight_g > 0 else 0.5

    imgs = (p.get("imagesCSV") or "").split(",")
    img_url = f"https://images-na.ssl-images-amazon.com/images/I/{imgs[0]}" if imgs and imgs[0] else ""

    return {
        "asin": asin,
        "amz_title": title,
        "brand": brand,
        "sell_price": sell,
        "fba_fee": fba_fee,
        "weight_kg": weight_kg,
        "bsr": bsr or 0,
        "image": img_url,
        "pack_qty": detect_pack_qty(title),
    }


def fetch_reverse_leads(blocked_reasons):
    if not KEEPA_KEY:
        return []
    categories = [1055398, 1064954, 228013, 3760911, 3375251, 165793011, 2619533011]
    candidate_asins = []
    for cat in categories:
        if len(candidate_asins) >= 45:
            break
        try:
            r = requests.get(
                "https://api.keepa.com/bestsellers",
                params={"key": KEEPA_KEY, "domain": 1, "category": cat, "range": 0},
                timeout=20,
            )
            if r.status_code == 200:
                best = r.json().get("bestSellersList", {}).get("asinList", [])
                candidate_asins.extend(best[15:25])
        except Exception as e:
            print(f"Bestsellers error {cat}: {e}")

    seen = set()
    uniq_asins = []
    for a in candidate_asins:
        if a not in seen:
            seen.add(a)
            uniq_asins.append(a)

    leads = []
    for i in range(0, len(uniq_asins), 25):
        if len(leads) >= 20:
            break
        prods, _ = keepa_get_products(uniq_asins[i:i + 25])
        for p in prods:
            info = parse_keepa_product(p)
            sell = info["sell_price"]
            if sell < 16.0 or sell > 150.0:
                continue
            brand_l = info["brand"].lower()
            if any(b in brand_l for b in IP_RISK_BRANDS):
                blocked_reasons["ip_risk"] += 1
                continue
            ship_cost = round(info["weight_kg"] * 9.0, 2)
            max_buy_unit = round(sell - info["fba_fee"] - ship_cost - max(3.0, sell * 0.15), 2)
            if is_oversize_liquid(info["amz_title"], sell, info["fba_fee"], max_buy_unit, info["weight_kg"]):
                blocked_reasons["oversize_liquid"] += 1
                continue
            leads.append({
                "asin": info["asin"],
                "title": info["amz_title"],
                "brand": info["brand"],
                "sell_price": sell,
                "fba_fee": info["fba_fee"],
                "max_buy_unit": max_buy_unit,
                "weight_kg": info["weight_kg"],
                "bsr": info["bsr"],
                "pack_qty": info["pack_qty"],
                "image": info["image"],
            })
            if len(leads) >= 20:
                break
    return leads[:20]


def main():
    blocked_reasons = {
        "ip_risk": 0,
        "no_price": 0,
        "digital_or_excluded": 0,
        "oversize_liquid": 0,
        "no_keepa_match": 0,
        "low_roi": 0,
    }

    raw_deals = fetch_rss_deals()
    candidates = []
    for d in raw_deals:
        tl = d["title"].lower()
        if any(k in tl for k in EXCLUDED_KEYWORDS):
            blocked_reasons["digital_or_excluded"] += 1
            continue
        if any(b in tl for b in IP_RISK_BRANDS):
            blocked_reasons["ip_risk"] += 1
            continue
        if not d["buy_price"] or d["buy_price"] < 3.0:
            blocked_reasons["no_price"] += 1
            continue
        candidates.append(d)

    asin_map = {}
    for d in candidates[:40]:
        asin = d.get("asin") or keepa_search_asin(clean_search_term(d["title"]))
        if asin:
            asin_map[asin] = d
        else:
            blocked_reasons["no_keepa_match"] += 1
        if len(asin_map) >= 25:
            break

    green_deals = []
    watch_deals = []
    tokens_left = None

    if asin_map:
        prods, tokens_left = keepa_get_products(list(asin_map.keys()))
        for p in prods:
            info = parse_keepa_product(p)
            d = asin_map.get(info["asin"])
            if not d:
                continue
            buy = d["buy_price"]
            sell = info["sell_price"]
            if sell <= 0:
                blocked_reasons["no_keepa_match"] += 1
                continue
            ship = round(info["weight_kg"] * 9.0, 2)
            net_profit = round(sell - info["fba_fee"] - ship - buy, 2)
            roi = round((net_profit / buy) * 100.0, 1) if buy > 0 else 0.0
            if is_oversize_liquid(info["amz_title"] or d["title"], sell, info["fba_fee"], buy, info["weight_kg"]):
                blocked_reasons["oversize_liquid"] += 1
                continue

            item = {
                "asin": info["asin"],
                "title": d["title"],
                "amz_title": info["amz_title"],
                "brand": info["brand"],
                "source": d["source"],
                "url": d["url"],
                "deal_url": d["url"],
                "buy_price": buy,
                "amz_price": sell,
                "sell_price": sell,
                "fba_fee": info["fba_fee"],
                "weight_kg": info["weight_kg"],
                "net_profit": net_profit,
                "roi": roi,
                "bsr": info["bsr"],
                "pack_qty": detect_pack_qty(d["title"]) or info["pack_qty"],
                "image": info["image"],
            }
            if net_profit >= 3.0 and roi >= 15.0:
                green_deals.append(item)
            elif net_profit >= 0.5 and roi >= 5.0:
                watch_deals.append(item)
            else:
                blocked_reasons["low_roi"] += 1

    green_deals.sort(key=lambda x: x["net_profit"], reverse=True)
    watch_deals.sort(key=lambda x: x["net_profit"], reverse=True)
    reverse_leads = fetch_reverse_leads(blocked_reasons)

    now_str = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
    out = {
        "updated_at": now_str,
        "stats": {
            "scanned": len(raw_deals),
            "candidates": len(candidates),
            "keepa_checked": len(asin_map),
            "green_count": len(green_deals),
            "watch_count": len(watch_deals),
            "reverse_count": len(reverse_leads),
            "blocked": blocked_reasons,
            "tokens_left": tokens_left,
        },
        "green_deals": green_deals,
        "watch_deals": watch_deals,
        "reverse_leads": reverse_leads,
    }

    with open("deals.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    with open("daily_deals.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["type", "asin", "title", "buy_price", "sell_price", "fba_fee", "net_profit", "roi", "bsr", "pack_qty", "url"])
        for x in green_deals:
            w.writerow(["GREEN", x["asin"], x["title"], x["buy_price"], x["sell_price"], x["fba_fee"], x["net_profit"], x["roi"], x["bsr"], x["pack_qty"], x["url"]])
        for x in watch_deals:
            w.writerow(["WATCH", x["asin"], x["title"], x["buy_price"], x["sell_price"], x["fba_fee"], x["net_profit"], x["roi"], x["bsr"], x["pack_qty"], x["url"]])

    if TG_TOKEN and TG_CHAT:
        msg = (
            f"AMZ Morning Scan ({now_str})\n"
            f"Scanned: {len(raw_deals)} | Green: {len(green_deals)} | Watch: {len(watch_deals)} | Reverse: {len(reverse_leads)}"
        )
        try:
            requests.post(f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage", json={"chat_id": TG_CHAT, "text": msg}, timeout=15)
        except Exception:
            pass

    print(f"Done: scanned={len(raw_deals)}, green={len(green_deals)}, watch={len(watch_deals)}, reverse={len(reverse_leads)}")


if __name__ == "__main__":
    main()
