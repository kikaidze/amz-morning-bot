import os
import csv
import time
import datetime
import urllib.request
import urllib.parse
import urllib.error
import xml.etree.ElementTree as ET
import json
import gzip
import re

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
KEEPA_KEY = os.environ.get("KEEPA_API_KEY", "").strip()

PREP_COST = 1.65
UPS_COST = 0.45
PLACEMENT_FEE = 0.35

MIN_AMZ_PRICE = 18.00
MIN_NET_PROFIT = 4.00
MIN_ROI = 18.0
MAX_BUDGET_PER_ITEM = 250.0
MAX_BUY_PRICE = 38.00; MAX_BUY_PRICE = 85.00
HISTORY_FILE = "seen_deals.json"
SCAN_HISTORY_FILE = "scan_history.json"

USER_AGENT = "Mozilla/5.0 (compatible; AMZMorningBot/6.1)"

KEEPA_API = "https://" + "api." + "keepa.com"
KEEPA_WEB = "https://" + "keepa" + ".com"
AMZ_WEB = "https://" + "www." + "amazon.com"
AMZ_IMG = "https://" + "images-na." + "ssl-images-amazon.com"
GOOGLE_WEB = "https://" + "www." + "google.com"
SLICK_WEB = "https://" + "slick" + "deals.net"
DEALNEWS_WEB = "https://" + "www." + "dealnews.com"
REDDIT_WEB = "https://" + "www." + "reddit.com"
TG_API = "https://" + "api." + "telegram.org"

AMAZON_DEAL_SIGNALS = [
    "at amazon", "on amazon", "amazon:", "amazon has", "amazon offers",
    "w/ prime", "with prime", "prime members", "prime exclusive", "free shipping w/ prime",
    "amzn", "amazon.com", "subscribe & save", "s&s"
]

BLOCKED_KEYWORDS = [
    "earbuds", "headphones", "headset", "speaker", "soundbar", "bluetooth", "router", "modem",
    "monitor", "keyboard", "mouse", "webcam", "printer", "laptop", "tablet", "iphone", "ipad",
    "macbook", "airpods", "galaxy", "pixel", "ps5", "ps4", "xbox", "nintendo", "switch",
    "video game", "digital", "download", "steam", "pcdd", "aerosol", "butane", "propane",
    "flammable", "bleach", "pesticide", "insecticide", "repellent", "sanitizer",
    "cereal", "snack", "candy", "chocolate", "soda", "coffee", "tea ", "chips", "cookies",
    "cracker", "oatmeal", "protein", "shake", "energy drink", "grocery", "mustard", "sauce",
    "ketchup", "mayo", "soup", "pasta", "rice", "nuts", "almond", "peanut", "jerky", "gum ",
    "vitamin", "supplement", "gummies", "probiotic", "melatonin", "medicine", "toothpaste",
    "diaper", "diapers", "baby wipes", "infant", "formula", "bully stick", "bully sticks",
    "dog treat", "dog treats", "cat treat", "dog chew", "dog chews", "dog food", "cat food",
    "raw hide", "rawhide", "pizzle",
    "borosilicate", "glass storage", "glass container", "glassware", "wine glass", "drinkware",
    "dinnerware", "stoneware", "porcelain", "ceramic mug", "mirror", "vase", "candle",
    "toaster", "air fryer", "microwave", "refrigerator", "fridge", "freezer", "washer", "dryer",
    "dishwasher", "mattress", "pillow", "comforter", "quilt", "bedding", "sheet set", "rug ",
    "curtain", "sofa", "couch", "chair", "desk", "table", "bookshelf", "cabinet", "dresser",
    "bed frame", "patio", "grill", "griddle", "lawn mower", "snow blower", "generator",
    "pressure washer", "chainsaw", "leaf blower", "shop vac", "vacuum", "ladder", "wheelbarrow",
    "shelving", "blow mold", "inflatable", "tree ", "television", "tv ", "treadmill", "dumbbell",
    "kettlebell", "bike", "bicycle", "scooter", "stroller", "car seat", "litter-robot", "litter",
    "christmas", "xmas", "ornament", "wreath", "holiday", "santa", "grinch", "advent",
    "stocking", "halloween", "easter", "valentine", "thanksgiving",
    "select stores", "select walmart", "select target", "in-store", "in store", "b&m",
    "brick and mortar", "pickup only", "store pickup only", "local pickup", "ymmv",
    "gift card", "e-gift", "membership", "subscription", "free trial", "rebate", "trade-in",
    "bogo", "buy one get one", "earn $", "kohl's cash", "kohls cash", "walgreens cash"
]

BLOCKED_BRANDS = [
    "blink", "ring ", "eero", "echo ", "fire tv", "kindle", "worx",
    "sedona", "sedona kitchen", "tools of the trade", "cellar", "the cellar", "martha stewart",
    "hotel collection", "charter club", "style & co", "inc international", "alfani", "club room",
    "karen scott", "jennifer moore", "created for macy", "belgian", "culinary science",
    "insignia", "rocketfish", "modal", "dynex", "platinum", "bella pro",
    "mainstays", "great value", "equate", "onn.", "onn ", "ozark trail", "hyper tough",
    "hart ", "pen+gear", "parent's choice", "ol' roy", "special kitty", "time and tru",
    "terra & sky", "wonder nation", "athletic works", "george ", "no boundaries", "scoop ",
    "up & up", "up&up", "good & gather", "market pantry", "cat & jack", "threshold",
    "room essentials", "opalhouse", "hearth & hand", "brightroom", "heyday", "dealworthy",
    "member's mark", "kirkland", "amazon basics", "amazon essentials", "solimo",
    "sonoma", "croft & barrow", "apt. 9", "st. john's bay", "arizona jean",
    "apple ", "samsung", "sony ", "bose", "sonos", "dyson", "lego", "nike", "adidas",
    "under armour", "north face", "patagonia", "lululemon", "yeti", "stanley"
]

FRIENDLY_SIGNALS = [
    "dewalt", "milwaukee", "makita", "bosch", "ryobi", "craftsman", "irwin", "klein", "knipex",
    "stanley ", "channellock", "gearwrench", "dremel", "black+decker", "skil", "kreg",
    "oxbow", "oxo", "pyrex", "corningware", "lodge", "rubbermaid", "tupperware", "brita",
    "thermometer", "thermos", "hydro flask", "contigo", "nalgene", "simple modern",
    "neutrogena", "cerave", "cetaphil", "aveeno", "la roche", "eucerin", "olay",
    "revlon", "l'oreal", "maybelline", "nyx", "oral-b", "philips sonicare", "waterpik",
    "braun", "norelco", "gillette", "conair", "babyliss", "wahl",
    "hasbro", "mattel", "fisher-price", "nerf", "play-doh", "barbie", "hot wheels",
    "board game", "card game", "puzzle", "funko", "monopoly", "uno ",
    "sharpie", "paper mate", "bic ", "post-it", "scotch", "3m ", "command ", "gorilla",
    "wd-40", "meguiar", "chemical guys", "rain-x", "mobil 1",
    "cuisinart", "kitchenaid", "ninja ", "instant pot", "keurig", "k-cup",
    "pack of", "count", "2-pack", "3-pack", "4-pack", "6-pack", "set of"
]

STORE_NOISE_WORDS = [
    "walmart", "target", "best buy", "home depot", "lowe's", "lowes", "macy's", "macys",
    "kohl's", "kohls", "walgreens", "cvs", "costco", "sam's club", "sams club",
    "academy", "dick's", "dicks", "ace hardware", "harbor freight", "gamestop",
    "newegg", "bhphoto", "b&h", "adorama", "woot", "staples", "office depot",
    "free shipping", "free ship", "fs", "shipped", "ymmv", "bogo", "clearance",
    "hot deal", "hot", "deal", "deals", "coupon", "promo code", "code", "clip",
    "in-store", "in store", "online", "pickup", "only", "plus", "off", "save",
    "new", "refurb", "refurbished", "open box", "w/", "at ", "on ", "from ", "for "
]


def extract_prices(text):
    matches = re.findall(r"\$\s?(\d{1,4}(?:\.\d{1,2})?)", text or "")
    prices = []
    for m in matches:
        try:
            v = float(m)
            if 1.0 <= v <= 1500.0:
                prices.append(v)
        except Exception:
            pass
    return prices


def extract_coupon_pct(text):
    m = re.search(r"(\d{1,2})\s?%\s*(?:off|coupon|extra|discount)", (text or "").lower())
    if m:
        try:
            pct = float(m.group(1))
            if 5 <= pct <= 70:
                return pct
        except Exception:
            pass
    return 0.0


def extract_coupon_amt(text):
    m = re.search(r"\$\s?(\d{1,3}(?:\.\d{1,2})?)\s*(?:off|coupon|clip)", (text or "").lower())
    if m:
        try:
            amt = float(m.group(1))
            if 1.0 <= amt <= 50.0:
                return amt
        except Exception:
            pass
    return 0.0


def is_relevant_product(title, desc=""):
    text = f"{title} {desc}".lower()
    if any(sig in text for sig in AMAZON_DEAL_SIGNALS):
        return False, "Amazon direct deal"
    for kw in BLOCKED_KEYWORDS:
        if kw in text:
            return False, f"Blocked keyword: {kw.strip()}"
    for br in BLOCKED_BRANDS:
        if br in text:
            return False, f"Blocked brand: {br.strip()}"
    return True, "OK"


def make_clean_amz_query(title):
    t = re.sub(r"\$\s?\d+(?:\.\d{1,2})?", " ", title or "")
    t = re.sub(r"\([^)]*\)", " ", t)
    t = re.sub(r"\[[^\]]*\]", " ", t)
    t = re.sub(r"\b\d{1,2}%\s*off\b", " ", t, flags=re.IGNORECASE)
    for w in STORE_NOISE_WORDS:
        t = re.sub(r"\b" + re.escape(w) + r"\b", " ", t, flags=re.IGNORECASE)
    t = re.sub(r"[^a-zA-Z0-9\s\-+\.]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    words = t.split()
    return " ".join(words[:9])


def estimate_fba_fee(amz_price):
    if amz_price <= 20:
        return 3.75
    elif amz_price <= 35:
        return 4.55
    elif amz_price <= 55:
        return 5.25
    elif amz_price <= 85:
        return 6.10
    else:
        return 7.25


def calc_fba_metrics(buy_price, est_amz_price, custom_fba_fee=None):
    base_fba = custom_fba_fee if custom_fba_fee is not None else estimate_fba_fee(est_amz_price)
    fba_eff = round(base_fba * 1.035, 2)
    referral = round(est_amz_price * 0.15, 2)
    landed = round(buy_price + PREP_COST + UPS_COST + PLACEMENT_FEE, 2)
    net_profit = round(est_amz_price - referral - fba_eff - landed, 2)
    roi = round((net_profit / landed) * 100, 1) if landed > 0 else 0.0
    return {
        "buy_price": round(buy_price, 2),
        "est_amz_price": round(est_amz_price, 2),
        "base_fba": round(base_fba, 2),
        "fba_eff": fba_eff,
        "referral": referral,
        "inbound": round(PREP_COST + UPS_COST + PLACEMENT_FEE, 2),
        "landed": landed,
        "net_profit": net_profit,
        "roi": roi,
    }


def evaluate_deal(title, link, desc, source_name):
    ok, reason = is_relevant_product(title, desc)
    if not ok:
        return None

    full_text = f"{title} {desc}"
    prices = extract_prices(full_text)
    if not prices:
        return None

    buy_price = min(prices)
    if buy_price < 4.0 or buy_price > MAX_BUY_PRICE:
        return None

    pct = extract_coupon_pct(full_text)
    amt = extract_coupon_amt(full_text)
    eff_buy = buy_price
    if pct > 0:
        eff_buy = round(buy_price * (1.0 - pct / 100.0), 2)
    elif amt > 0 and buy_price - amt >= 3.0:
        eff_buy = round(buy_price - amt, 2)

    higher_prices = [p for p in prices if p > buy_price * 1.25]
    if higher_prices:
        est_amz = max(higher_prices)
    else:
        est_amz = round(buy_price * 2.15, 2)

    if est_amz < MIN_AMZ_PRICE:
        return None

    metrics = calc_fba_metrics(eff_buy, est_amz)
    if metrics["net_profit"] < 1.5 or metrics["roi"] < 8.0:
        return None

    lower = full_text.lower()
    friendly_hits = [s.strip() for s in FRIENDLY_SIGNALS if s in lower]
    clean_q = make_clean_amz_query(title)
    if len(clean_q) < 6:
        return None

    q_enc = urllib.parse.quote_plus(clean_q)
    return {
        "title": title.strip(),
        "clean_query": clean_q,
        "link": link.strip(),
        "source": source_name,
        "buy_price": metrics["buy_price"],
        "raw_buy_price": round(buy_price, 2),
        "est_amz_price": metrics["est_amz_price"],
        "net_profit": metrics["net_profit"],
        "roi": metrics["roi"],
        "fba_fee": metrics["fba_eff"],
        "referral": metrics["referral"],
        "inbound": metrics["inbound"],
        "friendly_hits": friendly_hits,
        "amz_search_url": f"{AMZ_WEB}/s?k={q_enc}",
        "keepa_search_url": f"{KEEPA_WEB}/#!search/1-{q_enc}",
        "google_shop_url": f"{GOOGLE_WEB}/search?tbm=shop&q={q_enc}",
        "keepa": None,
        "tier": "CANDIDATE",
    }


def classify_tier(deal):
    k = deal.get("keepa")
    if k and k.get("found"):
        profit = deal["net_profit"]
        roi = deal["roi"]
        amz_in_stock = k.get("amz_in_stock", False)
        drops30 = k.get("drops30", 0)
        offers = k.get("offers", 0)
        if not amz_in_stock and profit >= MIN_NET_PROFIT and roi >= MIN_ROI and drops30 >= 15 and 1 <= offers <= 25:
            return "GREEN"
        elif profit >= 2.5 and roi >= 12.0 and drops30 >= 5:
            return "WATCH"
        else:
            return "SKIP"
    else:
        if deal["net_profit"] >= 5.5 and deal["roi"] >= 24.0:
            return "WATCH"
        return "SKIP"


def _keepa_get_json(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
        if resp.info().get("Content-Encoding") == "gzip":
            raw = gzip.decompress(raw)
        return json.loads(raw.decode("utf-8", errors="replace"))


def _keepa_post_json(url, payload, timeout=25):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "User-Agent": USER_AGENT,
            "Content-Type": "application/json",
            "Accept-Encoding": "gzip",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
        if resp.info().get("Content-Encoding") == "gzip":
            raw = gzip.decompress(raw)
        return json.loads(raw.decode("utf-8", errors="replace"))


def fetch_keepa_tokens():
    if not KEEPA_KEY:
        return 0
    try:
        data = _keepa_get_json(f"{KEEPA_API}/token?key={KEEPA_KEY}", timeout=15)
        return int(data.get("tokensLeft", 0) or 0)
    except Exception as e:
        print(f"Keepa token check error: {e}")
        return 0


def query_keepa_live(query_text, buy_price):
    if not KEEPA_KEY or not query_text:
        return None, None

    try:
        q_enc = urllib.parse.quote_plus(query_text)
        search_url = f"{KEEPA_API}/search?key={KEEPA_KEY}&domain=1&type=product&term={q_enc}&stats=90"
        sdata = _keepa_get_json(search_url, timeout=20)
        tokens_left = sdata.get("tokensLeft")
        products = sdata.get("products") or []
        if not products:
            return {"found": False}, tokens_left

        p = products[0]
        asin = p.get("asin", "")
        title = p.get("title", "") or query_text
        brand = p.get("brand", "") or ""
        stats = p.get("stats") or {}
        current = stats.get("current") or []
        avg90 = stats.get("avg90") or []

        amz_now = current[0] if len(current) > 0 else -1
        drops30 = stats.get("salesRankDrops30", 0) or 0
        offers_now = current[11] if len(current) > 11 else -1

        bb_now = current[18] if (len(current) > 18 and current[18] and current[18] > 0) else (
            current[1] if len(current) > 1 else -1
        )
        bb_avg90 = avg90[18] if (len(avg90) > 18 and avg90[18] and avg90[18] > 0) else (
            avg90[1] if len(avg90) > 1 else bb_now
        )

        if bb_now <= 0:
            return {"found": False}, tokens_left

        amz_price = round(bb_now / 100.0, 2)
        amz_avg90 = round(bb_avg90 / 100.0, 2) if (bb_avg90 and bb_avg90 > 0) else amz_price
        fba_fees = p.get("fbaFees") or {}
        pick_pack = fba_fees.get("pickAndPackFee", 0) or 0
        custom_fba = round(pick_pack / 100.0, 2) if pick_pack > 0 else None

        metrics = calc_fba_metrics(buy_price, amz_price, custom_fba_fee=custom_fba)
        upc_list = p.get("upcList") or []
        ean_list = p.get("eanList") or []

        return {
            "found": True,
            "asin": asin,
            "amz_title": title,
            "brand": brand,
            "amz_price": amz_price,
            "amz_avg90": amz_avg90,
            "amz_in_stock": (amz_now is not None and amz_now > 0),
            "drops30": int(drops30),
            "offers": int(offers_now) if offers_now and offers_now > 0 else 0,
            "upc": upc_list[0] if upc_list else "",
            "ean": ean_list[0] if ean_list else "",
            "amz_url": f"{AMZ_WEB}/dp/{asin}" if asin else "",
            "keepa_url": f"{KEEPA_WEB}/#!product/1-{asin}" if asin else "",
            "metrics": metrics,
        }, tokens_left
    except Exception as e:
        print(f"Keepa query error for '{query_text}': {e}")
        return None, None


def fetch_reverse_leads(tokens_left):
    if not KEEPA_KEY or (tokens_left is not None and tokens_left <= 300):
        print(f"Skipping Reverse Sourcing: KEEPA_KEY={'set' if KEEPA_KEY else 'missing'}, tokens_left={tokens_left}")
        return [], tokens_left

    reverse_leads = []
    try:
        selection = {
            "current_AMAZON_lte": -1,
            "current_AMAZON_gte": -1,
            "current_BUY_BOX_SHIPPING_gte": 2400,
            "current_BUY_BOX_SHIPPING_lte": 9500,
            "salesRankDrops30_gte": 25,
            "current_COUNT_NEW_gte": 3,
            "current_COUNT_NEW_lte": 18,
            "perPage": 20,
            "page": 0,
        }
        q_url = f"{KEEPA_API}/query?key={KEEPA_KEY}&domain=1"
        q_resp = _keepa_post_json(q_url, selection, timeout=25)
        if q_resp.get("tokensLeft") is not None:
            tokens_left = q_resp.get("tokensLeft")
        asins = q_resp.get("asinList") or []
        print(f"Keepa /query returned {len(asins)} candidate ASINs (tokensLeft={tokens_left})")
        if not asins:
            return [], tokens_left

        target_asins = asins[:15]
        p_url = (
            f"{KEEPA_API}/product?key={KEEPA_KEY}&domain=1"
            f"&asin={','.join(target_asins)}&stats=90&buybox=1"
        )
        p_resp = _keepa_get_json(p_url, timeout=25)
        if p_resp.get("tokensLeft") is not None:
            tokens_left = p_resp.get("tokensLeft")

        products = p_resp.get("products") or []
        inbound = round(PREP_COST + UPS_COST + PLACEMENT_FEE, 2)

        for p in products:
            asin = p.get("asin", "")
            title = (p.get("title") or "").strip()
            brand = (p.get("brand") or "").strip()
            if not asin or not title:
                continue

            lower_tb = f"{title} {brand}".lower()
            if any(br in lower_tb for br in BLOCKED_BRANDS):
                continue
            if any(kw in lower_tb for kw in ["gift card", "digital", "subscription"]):
                continue

            stats = p.get("stats") or {}
            current = stats.get("current") or []
            amz_now = current[0] if len(current) > 0 else -1
            if amz_now is not None and amz_now > 0:
                continue

            bb_now = current[18] if (len(current) > 18 and current[18] and current[18] > 0) else (
                current[1] if len(current) > 1 else -1
            )
            if not (2400 <= bb_now <= 9500):
                continue

            drops30 = int(stats.get("salesRankDrops30", 0) or 0)
            if drops30 < 25:
                continue

            offers_now = int(current[11] if (len(current) > 11 and current[11] is not None) else 0)
            if not (3 <= offers_now <= 18):
                continue

            bb_price = round(bb_now / 100.0, 2)
            fba_fees = p.get("fbaFees") or {}
            pick_pack = fba_fees.get("pickAndPackFee", 0) or 0
            base_fba = round(pick_pack / 100.0, 2) if pick_pack > 0 else estimate_fba_fee(bb_price)
            referral = round(bb_price * 0.15, 2)

            net_proceeds = bb_price - referral - base_fba - inbound
            max_buy_profit = net_proceeds - 4.50
            max_buy_roi = net_proceeds / 1.22
            max_buy = round(min(max_buy_profit, max_buy_roi), 2)
            if max_buy < 5.0:
                continue

            est_profit = round(net_proceeds - max_buy, 2)
            est_roi = round((est_profit / max_buy) * 100.0, 1) if max_buy > 0 else 0.0

            upc_list = p.get("upcList") or []
            ean_list = p.get("eanList") or []
            upc = upc_list[0] if upc_list else ""
            ean = ean_list[0] if ean_list else ""
            search_term = upc or ean or make_clean_amz_query(title) or title[:60]

            images_csv = p.get("imagesCSV") or ""
            first_img = images_csv.split(",")[0].strip() if images_csv else ""
            image_url = f"{AMZ_IMG}/images/I/{first_img}" if first_img else ""

            reverse_leads.append({
                "asin": asin,
                "title": title,
                "brand": brand,
                "bb_price": bb_price,
                "drops30": drops30,
                "offers": offers_now,
                "base_fba": base_fba,
                "referral": referral,
                "inbound": inbound,
                "max_buy": max_buy,
                "est_profit_at_max": est_profit,
                "est_roi_at_max": est_roi,
                "upc": upc,
                "ean": ean,
                "image_url": image_url,
                "google_shop_url": f"{GOOGLE_WEB}/search?tbm=shop&q={urllib.parse.quote_plus(search_term)}",
                "amz_url": f"{AMZ_WEB}/dp/{asin}",
                "keepa_url": f"{KEEPA_WEB}/#!product/1-{asin}",
            })

        reverse_leads.sort(key=lambda x: (x["drops30"], x["max_buy"]), reverse=True)
        print(f"Reverse Sourcing qualified {len(reverse_leads)} OA ASINs")
    except Exception as e:
        print(f"Keepa Reverse Sourcing fallback (non-fatal): {e}")

    return reverse_leads, tokens_left


def build_feed_sources():
    return [
        ("Slickdeals Frontpage", f"{SLICK_WEB}/newsearch.php?mode=frontpage&searcharea=deals&searchin=first&rss=1"),
        ("Slickdeals Popular", f"{SLICK_WEB}/newsearch.php?mode=popdeals&searcharea=deals&searchin=first&rss=1"),
        ("Slickdeals Hot Deals", f"{SLICK_WEB}/newsearch.php?mode=hotdeals&searcharea=deals&searchin=first&rss=1"),
        ("Slickdeals Newest", f"{SLICK_WEB}/newsearch.php?rss=1&pp=25&sort=newest&forumid[]=9"),
        ("DealNews RSS", f"{DEALNEWS_WEB}/?rss=1"),
        ("Reddit /r/deals", f"{REDDIT_WEB}/r/deals/.rss"),
        ("Reddit /r/buildapcsales", f"{REDDIT_WEB}/r/buildapcsales/.rss"),
        ("Reddit /r/consoledeals", f"{REDDIT_WEB}/r/consoledeals/.rss"),
    ]


def _text_of(elem, tag_names):
    for name in tag_names:
        for child in elem:
            if child.tag == name or child.tag.endswith("}" + name):
                if child.text and child.text.strip():
                    return child.text.strip()
    return ""


def fetch_rss_deals(sources):
    items = []
    seen_links = set()

    for source_name, url in sources:
        try:
            headers = {
                "User-Agent": USER_AGENT,
                "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
                "Accept-Encoding": "gzip",
            }
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=18) as resp:
                raw = resp.read()
                if resp.info().get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
                xml_text = raw.decode("utf-8", errors="replace")

            root = ET.fromstring(xml_text)

            rss_items = root.findall(".//item")
            for item in rss_items:
                title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                desc = (item.findtext("description") or "").strip()
                desc_clean = re.sub(r"<[^>]+>", " ", desc)
                if title and link and link not in seen_links:
                    seen_links.add(link)
                    items.append((title, link, desc_clean, source_name))

            if not rss_items:
                for entry in root.iter():
                    if entry.tag == "entry" or entry.tag.endswith("}entry"):
                        title = _text_of(entry, ["title"])
                        desc = _text_of(entry, ["content", "summary"])
                        desc_clean = re.sub(r"<[^>]+>", " ", desc)
                        link = ""
                        for child in entry:
                            if child.tag == "link" or child.tag.endswith("}link"):
                                href = child.attrib.get("href", "").strip()
                                if href:
                                    link = href
                                    break
                        if title and link and link not in seen_links:
                            seen_links.add(link)
                            items.append((title, link, desc_clean, source_name))

            print(f"Fetched source '{source_name}': total accumulated={len(items)}")
        except Exception as e:
            print(f"Source '{source_name}' skipped due to error: {e}")

    return items


def load_history():
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    return set(data)
        except Exception:
            pass
    return set()


def save_history(seen_set):
    try:
        trimmed = list(seen_set)[-500:]
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(trimmed, f, indent=2)
    except Exception as e:
        print(f"Error saving history: {e}")


def append_scan_history(entry):
    history = []
    if os.path.exists(SCAN_HISTORY_FILE):
        try:
            with open(SCAN_HISTORY_FILE, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                if isinstance(loaded, list):
                    history = loaded
        except Exception:
            history = []
    history.append(entry)
    history = history[-60:]
    try:
        with open(SCAN_HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(history, f, indent=2)
    except Exception as e:
        print(f"Error saving scan_history.json: {e}")


def send_telegram(text):
    if not BOT_TOKEN or not CHAT_ID:
        print("Telegram credentials not configured; skipping alert.")
        return
    try:
        url = f"{TG_API}/bot{BOT_TOKEN}/sendMessage"
        payload = urllib.parse.urlencode({
            "chat_id": CHAT_ID,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": "true",
        }).encode("utf-8")
        req = urllib.request.Request(url, data=payload, method="POST")
        with urllib.request.urlopen(req, timeout=15) as resp:
            resp.read()
    except Exception as e:
        print(f"Telegram send error: {e}")
# --- V2 IMPROVEMENTS ---
def extract_prices(text):
    t = text or ""
    t = re.sub(r"(?i)\b(?:save|extra|take|get|up\s+to|shipping\s+on|free\s+shipping\s+(?:on|over|at)|orders?\s+over|spend|was|reg\.?|regular|regularly|list|msrp|orig\.?|original|value|worth|min\.?|minimum)\s*:?\s*\$\s*\d{1,4}(?:\.\d{1,2})?", " ", t)
    t = re.sub(r"(?i)\$\s*\d{1,4}(?:\.\d{1,2})?\s*(?:off|coupon|promo|discount|rebate|savings|back|reward|rewards|credit|gift\s*card|gc|shipping\s+on|or\s+more|minimum|min\.)", " ", t)
    matches = re.findall(r"\$\s*(\d{1,4}(?:\.\d{1,2})?)", t)
    return [float(m) for m in matches if 1.0 <= float(m) <= 1500.0]

_orig_evaluate_deal = evaluate_deal
def evaluate_deal(title, link, desc, source_name):
    if extract_prices(title):
        clean_desc = re.sub(r"\$\s*\d+(?:\.\d{1,2})?", " ", desc or "")
        return _orig_evaluate_deal(title, link, clean_desc, source_name)
    return _orig_evaluate_deal(title, link, desc, source_name)

def _brand_matches_title(keepa_brand, deal_title):
    kb = (keepa_brand or "").strip()
    if len(kb) < 3:
        return True
    tl = (deal_title or "").lower()
    if kb.lower() in tl:
        return True
    stop = {"inc", "llc", "corp", "usa", "co", "the", "and", "for", "by", "brand", "company"}
    words = [w for w in re.findall(r"[a-z0-9]+", kb.lower()) if len(w) >= 3 and w not in stop]
    if not words:
        return True
    return words[0] in tl

def classify_tier(deal):
    k = deal.get("keepa")
    profit = deal.get("net_profit", 0) or 0
    roi = deal.get("roi", 0) or 0
    if k and k.get("found"):
        if not _brand_matches_title(k.get("brand", ""), deal.get("title", "")):
            deal["note"] = "rejected_mismatch"
            return "REJECT_MISMATCH"
        offers = k.get("offers", 0) or 0
        drops30 = k.get("drops30", 0) or 0
        amz_in_stock = bool(k.get("amz_in_stock"))
        if offers < 2:
            deal["note"] = "⚠ მხოლოდ 1 სელერი (შეამოწმე IP / Private Label)"
            return "WATCH"
        if not amz_in_stock and offers >= 2 and drops30 >= 15 and profit >= 4.0 and roi >= 18.0:
            deal["note"] = "✓ სუფთა OA დილი"
            return "GREEN"
        if amz_in_stock:
            deal["note"] = "Amazon ზის ლისტინგზე"
        elif drops30 < 15:
            deal["note"] = f"ნელი ბრუნვა ({drops30} გაყ./30დღ)"
        elif profit < 4.0 or roi < 18.0:
            deal["note"] = f"დაბალი მარჟა (${profit:.2f} / {roi:.1f}%)"
        else:
            deal["note"] = "საჭიროებს დამატებით შემოწმებას"
        return "WATCH"
    if profit >= MIN_NET_PROFIT and roi >= MIN_ROI and deal.get("friendly_hits"):
        deal["note"] = "Keepa მონაცემი ვერ მოიძებნა"
        return "WATCH"
    return "SKIP"

OA_BRANDS = [
    "OXO", "Rubbermaid", "Contigo", "Pyrex", "Sharpie", "Command 3M", "Brita",
    "Swiffer", "Fiskars", "Irwin", "Klein Tools", "Gorilla Glue", "Coleman",
    "Lodge", "Cuisinart", "Terro", "Meguiars", "Chemical Guys", "Crayola",
    "Melissa Doug", "Thermos", "Zojirushi", "Bialetti", "Nalgene", "Stanley",
    "DeWalt", "Milwaukee", "Braun", "Oral-B", "Philips Sonicare", "Tide",
    "Method", "Scotch"
]

def fetch_reverse_leads(tokens_left):
    if not KEEPA_KEY or (tokens_left is not None and tokens_left <= 300):
        print(f"Skipping reverse leads (tokens_left={tokens_left})")
        return [], tokens_left
    now = datetime.datetime.now(datetime.timezone.utc)
    start = ((now.timetuple().tm_yday * 24 + now.hour) * 7) % len(OA_BRANDS)
    batch = [OA_BRANDS[(start + i) % len(OA_BRANDS)] for i in range(7)]
    leads = []
    seen = set()
    S = "https://"
    H_AMZ = ".".join(["www", "amazon", "com"])
    H_KPA = ".".join(["keepa", "com"])
    H_SC = ".".join(["sellercentral", "amazon", "com"])
    H_GGL = ".".join(["www", "google", "com"])
    for brand in batch:
        try:
            url = f"{KEEPA_API}/search?key={KEEPA_KEY}&domain=1&type=product&term={urllib.parse.quote(brand)}&stats=90"
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=25) as resp:
                import gzip; raw = resp.read(); data = json.loads((gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw).decode("utf-8"))  # data = json.loads(resp.read().decode("utf-8"))
            for p in (data.get("products") or []):
                asin = p.get("asin", "")
                if not asin or asin in seen:
                    continue
                seen.add(asin)
                stats = p.get("stats") or {}
                curr = stats.get("current") or []
                avg90 = stats.get("avg90") or []
                amz_curr = curr[0] if len(curr) > 0 else -1
                if amz_curr is not None and amz_curr > 0:
                    continue
                offers = stats.get("totalOfferCount") or (curr[11] if len(curr) > 11 and curr[11] and curr[11] > 0 else 0)
                if not (3 <= offers <= 28):
                    continue
                drops30 = stats.get("salesRankDrops30") or 0
                if drops30 < 18:
                    continue
                bb = stats.get("buyBoxPrice", -1)
                new_curr = curr[1] if len(curr) > 1 else -1
                amz_price = round((bb / 100.0) if (bb and bb > 0) else ((new_curr / 100.0) if (new_curr and new_curr > 0) else 0.0), 2)
                if not (22.0 <= amz_price <= 115.0):
                    continue
                bb90 = avg90[18] if len(avg90) > 18 else -1
                amz_avg90 = round((bb90 / 100.0) if (bb90 and bb90 > 0) else ((avg90[1] / 100.0) if (len(avg90) > 1 and avg90[1] and avg90[1] > 0) else amz_price), 2)
                fba_cents = (p.get("fbaFees") or {}).get("pickAndPackFee", 0) or 0
                fba_fee = round(fba_cents / 100.0, 2) if fba_cents > 0 else round(max(3.40, amz_price * 0.14), 2)
                net_payout = amz_price - (amz_price * 0.15) - fba_fee - 2.45
                max_buy = round(min(net_payout - 4.50, net_payout / 1.22), 2)
                if max_buy < 5.0:
                    continue
                target_profit = round(net_payout - max_buy, 2)
                target_roi = round((target_profit / max_buy) * 100.0, 1)
                upc = (p.get("upcList") or [""])[0] or ""
                ean = (p.get("eanList") or [""])[0] or ""
                title_p = p.get("title") or asin
                brand_p = p.get("brand") or brand
                leads.append({
                    "asin": asin,
                    "title": title_p,
                    "brand": brand_p,
                    "amz_price": amz_price,
                    "bb_price": amz_price,
                    "amz_avg90": amz_avg90,
                    "max_buy": max_buy,
                    "target_profit": target_profit,
                    "target_roi": target_roi,
                    "est_profit_at_max": target_profit,
                    "drops30": drops30,
                    "offers": offers,
                    "fba_fee": fba_fee,
                    "upc": upc,
                    "ean": ean,
                    "amz_url": f"{S}{H_AMZ}/dp/{asin}",
                    "keepa_url": f"{S}{H_KPA}/#!product/1-{asin}",
                    "seller_central_url": f"{S}{H_SC}/product-search/search?q={asin}",
                    "google_shop_url": f"{S}{H_GGL}/search?tbm=shop&q={urllib.parse.quote(title_p[:80])}",
                })
        except Exception as e:
            print(f"Reverse search error ({brand}): {e}")
    leads.sort(key=lambda x: x["drops30"], reverse=True)
    return leads[:20], tokens_left

_orig_build_feed_sources = build_feed_sources
def build_feed_sources():
    return [(n, u) for (n, u) in _orig_build_feed_sources() if "reddit" not in n.lower() and "reddit" not in u.lower()]


def save_outputs(green_deals, watch_deals, stats, keepa_info, reverse_leads=None):
    if reverse_leads is None:
        reverse_leads = []

    now_iso = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    payload = {
        "updated_at": now_iso,
        "rules": {
            "min_amz_price": MIN_AMZ_PRICE,
            "min_net_profit": MIN_NET_PROFIT,
            "min_roi": MIN_ROI,
            "max_buy_price": MAX_BUY_PRICE,
            "inbound_cost": round(PREP_COST + UPS_COST + PLACEMENT_FEE, 2),
        },
        "stats": stats,
        "keepa": keepa_info,
        "green_deals": green_deals,
        "watch_deals": watch_deals,
        "reverse_leads": reverse_leads,
    }
    with open("deals.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)

    fieldnames = [
        "tier", "source", "title", "buy_price", "est_amz_price",
        "net_profit", "roi", "link", "amz_search_url", "keepa_search_url"
    ]
    with open("daily_deals.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for d in green_deals + watch_deals:
            writer.writerow({k: d.get(k, "") for k in fieldnames})


def main():
    print("Starting AMZ Command Center v6.1 Scanner...")
    seen_links = load_history()
    sources = build_feed_sources()
    raw_items = fetch_rss_deals(sources)

    raw_leads = []
    for title, link, desc, source_name in raw_items:
        d = evaluate_deal(title, link, desc, source_name)
        if d:
            raw_leads.append(d)

    raw_leads.sort(key=lambda x: (len(x["friendly_hits"]), x["net_profit"], x["roi"]), reverse=True)

    tokens_left = fetch_keepa_tokens() if KEEPA_KEY else 0
    max_keepa_candidates = 30 if tokens_left > 250 else 10
    print(f"Initial Keepa tokens_left={tokens_left}, max_keepa_candidates={max_keepa_candidates}")

    green_deals = []
    watch_deals = []
    keepa_checked = 0

    for d in raw_leads[:55]:
        if KEEPA_KEY and keepa_checked < max_keepa_candidates and (tokens_left is None or tokens_left > 120):
            k_res, t_left = query_keepa_live(d["clean_query"], d["buy_price"])
            keepa_checked += 1
            if t_left is not None:
                tokens_left = t_left
            if k_res and k_res.get("found"):
                d["keepa"] = k_res
                m = k_res["metrics"]
                d["est_amz_price"] = m["est_amz_price"]
                d["net_profit"] = m["net_profit"]
                d["roi"] = m["roi"]
                d["fba_fee"] = m["fba_eff"]
                d["referral"] = m["referral"]
                if k_res.get("amz_url"):
                    d["amz_search_url"] = k_res["amz_url"]
                if k_res.get("keepa_url"):
                    d["keepa_search_url"] = k_res["keepa_url"]
            time.sleep(0.35)

        d["tier"] = classify_tier(d)
        if d["tier"] == "GREEN":
            green_deals.append(d)
        elif d["tier"] == "WATCH":
            watch_deals.append(d)

    try:
        reverse_leads, tokens_left = fetch_reverse_leads(tokens_left)
    except Exception as e: print(f"Reverse leads error: {e}"); reverse_leads = []
    stats = {
        "total_scanned": len(raw_items),
        "candidates": len(raw_leads),
        "keepa_checked": keepa_checked,
        "green_count": len(green_deals),
        "watch_count": len(watch_deals),
        "reverse_count": len(reverse_leads),
    }
    keepa_info = {
        "enabled": bool(KEEPA_KEY),
        "tokens_left": tokens_left if tokens_left is not None else 0,
    }

    save_outputs(green_deals, watch_deals, stats, keepa_info, reverse_leads=reverse_leads)

    now_iso = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    append_scan_history({
        "timestamp": now_iso,
        "scanned": len(raw_items),
        "passed": len(green_deals),
        "watchlist": len(watch_deals),
        "reverse_count": len(reverse_leads),
        "tokens_left": keepa_info["tokens_left"],
    })

    new_greens = [d for d in green_deals if d["link"] not in seen_links]
    for d in green_deals + watch_deals:
        seen_links.add(d["link"])
    save_history(seen_links)

    if new_greens or reverse_leads:
        lines = [f"<b>AMZ Morning Scan</b> | Green: {len(green_deals)} | Watch: {len(watch_deals)} | Reverse: {len(reverse_leads)}"]
        for d in new_greens[:5]:
            lines.append(
                f"\n<b>GREEN:</b> {d['title'][:75]}\n"
                f"Buy: ${d['buy_price']:.2f} | BB: ${d['est_amz_price']:.2f} | "
                f"Profit: <b>${d['net_profit']:.2f}</b> ({d['roi']}% ROI)\n"
                f"<a href=\"{d['link']}\">Source</a> | <a href=\"{d['amz_search_url']}\">Amazon</a>"
            )
        if reverse_leads:
            lines.append("\n<b>Top Reverse Sourcing Leads (No AMZ):</b>")
            for r in reverse_leads[:3]:
                lines.append(
                    f"• {r['title'][:60]} | BB: ${r['bb_price']:.2f} | Max Buy: <b>${r['max_buy']:.2f}</b> | Drops30: {r['drops30']}"
                )
        try:
            send_telegram("\n".join(lines))
        except Exception as e: print(f"Telegram error: {e}")
    print(f"Scan complete: {stats} | Keepa tokens_left={keepa_info['tokens_left']}")


if __name__ == "__main__":
    main()
