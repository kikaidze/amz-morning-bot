import os
import csv
import time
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
MAX_BUY_PRICE = 28.00
HISTORY_FILE = "seen_deals.json"

AMAZON_DEAL_SIGNALS = [
    "at amazon", "on amazon", "amazon:", "amazon has", "amazon offers",
    "w/ prime", "with prime", "prime members", "prime exclusive", "free shipping w/ prime",
    "subscribe & save", "subscribe &amp; save", "subscribe and save", "w/ s&s", "w/ s&amp;s",
    "via s&s", "s&s", "clipped coupon", "clip coupon", "alexa shopping", "amazon haul",
    "amazon basics", "amazonbasics", "amazon resale", "amazon warehouse", "whole foods", "woot"
]

BLOCKED_KEYWORDS = [
    "booties", "bootie", "doordash", "uber eats", "instacart", "grubhub", "amex",
    "american express", "chase offer", "statement credit", "spend $", "off $", "cash back", "cashback",
    "refurbished", "renewed", "used", "pre-owned", "without tags", "open box", "scratch and dent",
    "blemished", "factory reconditioned", "reconditioned",
    "sunglasses", "t-shirt", "shirt", "sneakers", "jeans", "hoodie", "shoes", "boots", "sandals",
    "slippers", "crocs", "clog", "loafers", "heels", "jacket", "coat", "sweater", "pullover",
    "fleece", "cardigan", "pants", "trousers", "leggings", "joggers", "shorts", "socks",
    "underwear", "boxer", "briefs", "bra ", "bras ", "lingerie", "pajama", "robe", "dress",
    "skirt", "blouse", "jersey", "hat ", "cap ", "beanie", "gloves", "scarf", "belt", "wallet",
    "handbag", "purse", "backpack", "luggage", "suitcase", "watch", "jewelry", "necklace",
    "bracelet", "earrings", "ring ", "nfl ", "nba ", "mlb ", "nhl ", "ncaa", "apparel",
    "smartwatch", "smart watch", "lithium", "power bank", "powerbank", "battery", "batteries",
    "rechargeable", "charger", "charging", "usb-c", "usb c", "power strip", "surge protector",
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
    "shelving", "blow mold", "inflatable", "tree ", "tv ", "television", "treadmill", "dumbbell",
    "kettlebell", "bike", "bicycle", "scooter", "stroller", "car seat", "litter-robot", "litter",
    "christmas", "xmas", "ornament", "wreath", "holiday", "santa", "grinch", "advent",
    "stocking", "halloween", "easter", "valentine", "thanksgiving",
    "select stores", "select walmart", "select target", "in-store", "in store", "b&m",
    "brick and mortar", "pickup only", "store pickup only", "local pickup", "ymmv",
    "gift card", "e-gift", "membership", "subscription", "free trial", "rebate", "trade-in",
    "bogo", "buy one get one", "earn $", "kohl's cash", "kohls cash", "walgreens cash"
]

BLOCKED_BRANDS = [
    "sedona", "sedona kitchen", "tools of the trade", "cellar", "the cellar", "martha stewart",
    "hotel collection", "charter club", "style & co", "inc international", "alfani", "club room",
    "karen scott", "jennifer moore", "created for macy", "belgian", "culinary science",
    "insignia", "rocketfish", "modal", "dynex", "platinum", "bella pro",
    "mainstays", "great value", "equate", "onn.", "onn ", "ozark trail", "hyper tough",
    "hart ", "pen+gear", "parent's choice", "ol' roy", "special kitty", "time and tru",
    "terra & sky", "wonder nation", "athletic works", "george ", "no boundaries", "scoop ",
    "free assembly", "better homes & gardens", "holiday time", "way to celebrate", "vibrant life",
    "thyme & table", "expert grill", "your zone", "protege", "tal ",
    "up & up", "good & gather", "market pantry", "threshold", "room essentials", "hearth & hand",
    "opalhouse", "project 62", "brightroom", "heyday", "cat & jack", "all in motion",
    "a new day", "universal thread", "wild fable", "goodfellow", "dealworthy", "mondo llama",
    "boots & barkley", "favorite day", "everspring", "smartly", "figmint", "casaluna", "embark",
    "husky", "hdx", "defiant", "commercial electric", "hampton bay", "glacier bay", "vigoro",
    "ecosmart", "stylewell", "home decorators", "ryobi", "ridgid", "kobalt", "project source",
    "utilitech", "harbor breeze", "allen + roth", "reliabilt", "holiday living", "craftsman",
    "firm grip", "anvil", "feit electric",
    "sonoma", "croft & barrow", "apt. 9", "tek gear", "the big one", "food network", "lc lauren",
    "simply vera", "jumping beans", "nine west",
    "tru red", "nxt technologies", "perk ", "union & scale", "coastwide",
    "nice!", "walgreens", "cvs health", "beauty 360", "gold emblem", "kirkland", "member's mark",
    "top paw", "authority", "everyyay", "wholehearted", "arcadia trail", "you & me",
    "pampers", "huggies", "luvs", "natural farm", "blue buffalo", "purina", "royal canin",
    "milwaukee", "dewalt", "makita", "bosch", "dyson", "shark", "ninja", "keurig", "vitamix",
    "kitchenaid", "cuisinart", "breville", "nespresso", "apple", "sony", "bose", "jbl",
    "beats", "garmin", "gopro", "canon", "nikon", "lego", "funko", "pokemon", "barbie",
    "hot wheels", "nerf", "hasbro", "mattel", "fisher-price", "melissa & doug",
    "disney", "marvel", "star wars", "harry potter", "nike", "adidas", "puma",
    "reebok", "under armour", "new balance", "converse", "vans", "skechers", "levi", "dkny",
    "calvin klein", "tommy hilfiger", "ralph lauren", "michael kors", "coach", "oakley",
    "ray-ban", "yeti", "stanley", "hydro flask", "owala", "workpro", "anker", "ugreen", "baseus",
    "ecoflow", "bluetti", "jackery", "peloton", "theragun", "cerave", "la roche-posay",
    "neutrogena", "olaplex", "ordinary"
]

RETAIL_STORES = {
    "Walmart": ["walmart", "wm "],
    "Target": ["target"],
    "Home Depot": ["home depot", "homedepot"],
    "Lowe's": ["lowe's", "lowes"],
    "Kohl's": ["kohl's", "kohls"],
    "Walgreens": ["walgreens"],
    "CVS": ["cvs"],
    "Staples": ["staples"],
    "Office Depot": ["office depot", "officedepot"],
    "Ace Hardware": ["ace hardware"],
    "Menards": ["menards"],
    "Tractor Supply": ["tractor supply"],
    "PetSmart": ["petsmart"],
    "Petco": ["petco"],
    "Chewy": ["chewy"],
    "Ulta": ["ulta"],
    "Macy's": ["macy's", "macys"],
    "Wayfair": ["wayfair"],
    "Farm & Fleet": ["blain's", "farm & fleet", "fleet farm"]
}

FRIENDLY_SIGNALS = [
    "3m", "scotch", "command", "post-it", "oxo", "rubbermaid", "ziploc", "glad", "hefty",
    "swiffer", "febreze", "dawn", "cascade", "finish", "scrub daddy", "mr. clean", "method",
    "seventh generation", "arm & hammer", "oxiclean", "bissell", "brita", "pur ", "zerowater",
    "filtrete", "rain-x", "meguiar", "chemical guys", "armor all", "turtle wax", "wd-40",
    "gorilla", "loctite", "jb weld", "sharpie", "expo", "bic", "pilot", "papermate", "pentel",
    "elmer", "fiskars", "swingline", "avery", "contigo", "coleman", "thermos", "sistema",
    "locknlock", "chef'n", "farberware", "trudeau", "wilton", "nordic ware", "t-fal",
    "calphalon", "conair", "revlon", "remington", "oral-b", "waterpik", "gillette", "schick",
    "sally hansen", "kong", "nylabone", "chuckit", "furminator", "irwin", "channellock",
    "klein", "gearwrench", "tekton", "bessey", "estwing", "olfa", "x-acto",
    "filter", "refill", "replacement", "cartridge", "sponge", "pack", "organizer", "blade",
    "tape", "adhesive", "brush", "cloth", "microfiber"
]


def html_escape(s):
    return str(s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def decompress_if_gzip(raw_bytes):
    if raw_bytes and len(raw_bytes) >= 2 and raw_bytes[0] == 0x1F and raw_bytes[1] == 0x8B:
        return gzip.decompress(raw_bytes)
    return raw_bytes


def load_seen_history():
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    return data[-300:]
        except Exception:
            pass
    return []


def save_seen_history(keys):
    try:
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(keys[-300:], f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"History save note: {e}")


def detect_retail_store(title_low, link_low, first_sentence_low):
    check_zone = title_low + " " + first_sentence_low
    for amz_sig in AMAZON_DEAL_SIGNALS:
        if amz_sig in check_zone:
            return None
    if "amazon.com" in link_low or "amzn.to" in link_low:
        return None

    primary_zone = title_low + " " + link_low
    for store_name, tokens in RETAIL_STORES.items():
        for tok in tokens:
            if tok in primary_zone:
                return store_name

    lead = first_sentence_low[:110]
    if "amazon" not in lead:
        for store_name, tokens in RETAIL_STORES.items():
            for tok in tokens:
                if tok in lead:
                    return store_name
    return None


def check_blocks(title_low, desc_low):
    combined = title_low + " " + desc_low[:260]
    for amz_sig in AMAZON_DEAL_SIGNALS:
        if amz_sig in title_low:
            return True, f"amz-deal:{amz_sig}"
    for kw in BLOCKED_KEYWORDS:
        if kw in combined:
            return True, kw
    for br in BLOCKED_BRANDS:
        if br in title_low:
            return True, f"brand:{br}"

    inch_matches = re.findall(r'\b([1-9][0-9])\s*(?:in\b|inch|inches|")', title_low)
    for m in inch_matches:
        if int(m) >= 15:
            return True, f"{m}in-bulky"

    lb_matches = re.findall(r'\b([1-9][0-9]?)\s*(?:lb|lbs|pound|pounds)\b', title_low)
    for m in lb_matches:
        if int(m) >= 4:
            return True, f"{m}lb-heavy"

    pack_m = re.search(r'\b([2-9]|1[0-9])\s*-\s*(?:pack|pk|ct|count)\b', title_low)
    oz_m = re.search(r'\b([1-9][0-9](?:\.[0-9])?)\s*-?\s*(?:fl\.?\s*oz|oz|ounce)\b', title_low)
    if pack_m and oz_m:
        total_oz = int(pack_m.group(1)) * float(oz_m.group(1))
        if total_oz >= 36.0:
            return True, f"{int(total_oz)}oz-heavy-liquid"
    elif oz_m and float(oz_m.group(1)) >= 40.0:
        return True, f"{oz_m.group(1)}oz-heavy"

    return False, ""


def extract_prices(title, desc):
    cleaned_title = re.sub(r"(?i)(?:on|over|w/|with|orders\s+of)\s*\$\s*35\+?", " ", title)
    t_matches = re.findall(r"\$([0-9]+(?:\.[0-9]{1,2})?)", cleaned_title)
    t_prices = [float(m) for m in t_matches if 3.50 <= float(m) <= MAX_BUY_PRICE]
    if not t_prices:
        return None, None

    buy_price = min(t_prices)

    ref_zone = title + " " + desc[:300]
    orig_matches = re.findall(r"(?i)(?:was|reg\.?|regular|originally|list|msrp|value)\s*:?\s*\$([0-9]+(?:\.[0-9]{1,2})?)", ref_zone)
    orig_prices = [float(x) for x in orig_matches if float(x) > buy_price * 1.35]
    orig_price = max(orig_prices) if orig_prices else None
    return buy_price, orig_price


def estimate_weight_tier(title_low):
    oz_m = re.search(r'\b([1-9][0-9]?)\s*-?\s*(?:oz|ounce)\b', title_low)
    if oz_m and int(oz_m.group(1)) >= 14:
        return 5.15, "1-2 lb სტანდარტული"
    if any(w in title_low for w in ["set", "3-pack", "4-pack", "6-pack", "kit", "chopper", "container"]):
        return 4.95, "1-1.5 lb სტანდარტული"
    return 4.35, "1 lb-მდე მსუბუქი"


def calc_fba_metrics(buy_price, est_amz_price, base_fba=4.45):
    fba_eff = base_fba * 1.035
    referral = est_amz_price * 0.15
    landed = buy_price + PREP_COST + UPS_COST + PLACEMENT_FEE
    net_profit = est_amz_price - referral - fba_eff - landed
    roi = (net_profit / landed) * 100 if landed > 0 else 0
    safe_qty = min(12, max(3, int(MAX_BUDGET_PER_ITEM // buy_price))) if buy_price > 0 else 3
    return round(net_profit, 2), round(roi, 1), safe_qty


def make_clean_amz_query(title):
    t = re.sub(r"\$[0-9]+(?:\.[0-9]{1,2})?.*", "", title)
    t = re.sub(
        r"(?i)\b(walmart|wm|target|home depot|homedepot|lowe's|lowes|kohl's|kohls|walgreens|cvs|staples|office depot|macy's|macys|ulta|chewy|petsmart|petco|ace hardware|menards|tractor supply|wayfair|free shipping|free s&h|free store pickup|clearance|sale|deal|off|w/|with|coupon|select|various|more options)\b",
        " ",
        t
    )
    t = re.sub(r"[^A-Za-z0-9\-\s]", " ", t)
    words = [w for w in t.split() if len(w) > 1][:8]
    return " ".join(words) if words else title[:40]


def score_candidate(title_low, roi, orig_price, buy_price, is_new, drops30=0):
    score = roi + min(40, drops30 * 0.3)
    for sig in FRIENDLY_SIGNALS:
        if sig in title_low:
            score += 28
    if any(k in title_low for k in ["filter", "refill", "cartridge", "replacement", "blade", "sponge", "tape"]):
        score += 22
    if orig_price and orig_price >= max(MIN_AMZ_PRICE, buy_price * 1.8):
        discount_pct = int(((orig_price - buy_price) / orig_price) * 100)
        score += min(45, discount_pct)
    if is_new:
        score += 20
    return score


def extract_pack_count(text_low):
    m = re.search(r'\b([2-9]|1[0-9]|2[0-4])\s*-?\s*(?:pack|pk|ct|count)\b', text_low or "")
    return int(m.group(1)) if m else 1


def query_keepa_live(search_term, deal_title_low, buy_price, keepa_stats):
    if not KEEPA_KEY or not search_term:
        return None
    try:
        q = urllib.parse.quote(search_term)
        url = f"https://api.keepa.com/search?key={KEEPA_KEY}&domain=1&type=product&term={q}&stats=90"
        req = urllib.request.Request(url, headers={"Accept-Encoding": "gzip"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = decompress_if_gzip(resp.read())
        data = json.loads(raw.decode("utf-8"))
        tokens_left = data.get("tokensLeft", 0)
        keepa_stats["queries"] += 1
        keepa_stats["tokens_left"] = tokens_left

        if tokens_left is not None and tokens_left < 15:
            time.sleep(3.5)

        deal_pack = extract_pack_count(deal_title_low)
        products = data.get("products") or []

        for p in products[:4]:
            asin = p.get("asin", "")
            amz_title = (p.get("title") or "").strip()
            amz_title_low = amz_title.lower()
            if not asin or not amz_title:
                continue

            amz_pack = p.get("packageQuantity") or extract_pack_count(amz_title_low)
            try:
                amz_pack = int(amz_pack) if int(amz_pack) > 0 else 1
            except Exception:
                amz_pack = 1
            if amz_pack > deal_pack and deal_pack == 1:
                continue

            stats = p.get("stats") or {}
            current = stats.get("current") or []
            avg90 = stats.get("avg90") or []
            oos_pct = stats.get("outOfStockPercentageInInterval") or []

            amz_now = current[0] if len(current) > 0 else -1
            amz_oos90 = oos_pct[0] if len(oos_pct) > 0 else 100
            if (amz_now is not None and amz_now > 0) or (amz_oos90 is not None and 0 <= amz_oos90 < 65):
                keepa_stats["rejected_amz_seller"] += 1
                continue

            drops30 = stats.get("salesRankDrops30", 0) or 0
            if drops30 < 25:
                keepa_stats["rejected_slow"] += 1
                continue

            offers_now = current[11] if len(current) > 11 else -1
            if offers_now is not None and offers_now != -1 and (offers_now < 3 or offers_now > 26):
                keepa_stats["rejected_offers"] += 1
                continue

            bb_now = current[18] if (len(current) > 18 and current[18] and current[18] > 0) else (current[1] if len(current) > 1 else -1)
            bb_avg90 = avg90[18] if (len(avg90) > 18 and avg90[18] and avg90[18] > 0) else (avg90[1] if len(avg90) > 1 else bb_now)
            if not bb_now or bb_now <= 0:
                keepa_stats["rejected_price"] += 1
                continue

            safe_cents = min(bb_now, bb_avg90) if (bb_avg90 and bb_avg90 > 0) else bb_now
            safe_amz_price = round(safe_cents / 100.0, 2)
            now_amz_price = round(bb_now / 100.0, 2)
            avg90_amz_price = round(bb_avg90 / 100.0, 2) if (bb_avg90 and bb_avg90 > 0) else now_amz_price

            if safe_amz_price < MIN_AMZ_PRICE:
                keepa_stats["rejected_price"] += 1
                continue

            pkg_grams = p.get("packageWeight") or 0
            pkg_lb = round(pkg_grams / 453.59, 2) if pkg_grams > 0 else 1.15
            if pkg_lb > 3.5:
                continue
            if pkg_lb <= 1.0:
                real_base_fba, tier_label = 4.35, f"{pkg_lb:.1f} lb მსუბუქი"
            elif pkg_lb <= 2.0:
                real_base_fba, tier_label = 4.95, f"{pkg_lb:.1f} lb სტანდარტ."
            else:
                real_base_fba, tier_label = 5.65, f"{pkg_lb:.1f} lb საშუალო"

            net, roi, qty = calc_fba_metrics(buy_price, safe_amz_price, base_fba=real_base_fba)
            if net >= MIN_NET_PROFIT and roi >= MIN_ROI:
                return {
                    "asin": asin,
                    "amz_title": amz_title[:80],
                    "amz_price": safe_amz_price,
                    "now_price": now_amz_price,
                    "avg90_price": avg90_amz_price,
                    "drops30": drops30,
                    "offers": offers_now if (offers_now and offers_now > 0) else 3,
                    "base_fba": real_base_fba,
                    "tier_label": tier_label
                }
            else:
                keepa_stats["rejected_price"] += 1
    except Exception as e:
        print(f"Keepa lookup note ({search_term}): {e}")
    return None


def verify_keepa_connection():
    if not KEEPA_KEY:
        return False, 0
    try:
        url = f"https://api.keepa.com/token?key={KEEPA_KEY}"
        req = urllib.request.Request(url, headers={"Accept-Encoding": "gzip"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            raw = decompress_if_gzip(resp.read())
        info = json.loads(raw.decode("utf-8"))
        return True, info.get("tokensLeft", 0)
    except Exception as e:
        print(f"Keepa token check error: {e}")
        return False, 0


def build_feed_urls():
    sd = "https://" + "slickdeals.net/newsearch.php?"
    dn = "https://" + "www.dealnews.com/"
    hm = "https://" + "hip2save.com/"
    return [
        sd + "q=walmart+-amazon&searcharea=deals&searchin=first&rss=1",
        sd + "q=target+-amazon&searcharea=deals&searchin=first&rss=1",
        sd + "q=walgreens+OR+cvs+-amazon&searcharea=deals&searchin=first&rss=1",
        sd + "q=kohls+OR+staples+OR+officedepot+-amazon&searcharea=deals&searchin=first&rss=1",
        sd + "q=homedepot+OR+lowes+OR+menards+OR+ace+-amazon&searcharea=deals&searchin=first&rss=1",
        sd + "q=petsmart+OR+petco+OR+chewy+OR+ulta+OR+macys+-amazon&searcharea=deals&searchin=first&rss=1",
        sd + "q=filter+OR+refill+OR+cartridge+OR+replacement+-amazon&searcharea=deals&searchin=first&rss=1",
        sd + "q=3m+OR+scotch+OR+command+OR+oxo+OR+rubbermaid+OR+brita+OR+bissell+-amazon&searcharea=deals&searchin=first&rss=1",
        sd + "q=gillette+OR+oral-b+OR+swiffer+OR+scrub+OR+sharpie+OR+gorilla+-amazon&searcharea=deals&searchin=first&rss=1",
        sd + "mode=popdeals&searcharea=deals&searchin=first&rss=1",
        sd + "mode=frontpage&searcharea=deals&searchin=first&rss=1",
        dn + "c196/Home-Garden/?rss=1",
        hm + "deals/walmart/feed/",
        hm + "deals/target/feed/"
    ]


def strip_html(raw_html):
    text = re.sub(r"<[^>]+>", " ", raw_html or "")
    return re.sub(r"\s+", " ", text).strip()


def fetch_rss_deals():
    seen_history = set(load_seen_history())
    keepa_ok, start_tokens = verify_keepa_connection()
    keepa_stats = {
        "active": keepa_ok,
        "start_tokens": start_tokens,
        "tokens_left": start_tokens,
        "queries": 0,
        "rejected_price": 0,
        "rejected_amz_seller": 0,
        "rejected_slow": 0,
        "rejected_offers": 0
    }

    raw_leads = []
    seen_raw_keys = set()
    stats = {"scanned": 0, "amz_blocked": 0, "rule_blocked": 0, "passed": 0}
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

    for url in build_feed_urls():
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=14) as resp:
                xml_data = resp.read()
            root = ET.fromstring(xml_data)
            items = root.findall(".//item") + root.findall(".//{http://www.w3.org/2005/Atom}entry")
            for item in items:
                stats["scanned"] += 1
                title_el = item.find("title")
                if title_el is None:
                    title_el = item.find("{http://www.w3.org/2005/Atom}title")
                link_el = item.find("link")
                if link_el is None:
                    link_el = item.find("{http://www.w3.org/2005/Atom}link")
                desc_el = item.find("description")
                if desc_el is None:
                    desc_el = item.find("{http://www.w3.org/2005/Atom}summary")

                title = strip_html(title_el.text) if (title_el is not None and title_el.text) else ""
                desc = strip_html(desc_el.text) if (desc_el is not None and desc_el.text) else ""
                link = ""
                if link_el is not None:
                    link = link_el.text.strip() if link_el.text else link_el.attrib.get("href", "")

                if not title or not link.startswith("http"):
                    continue

                title_low = title.lower()
                desc_low = desc.lower()
                link_low = link.lower()

                store_name = detect_retail_store(title_low, link_low, desc_low[:160])
                if not store_name:
                    stats["amz_blocked"] += 1
                    continue

                blocked, _ = check_blocks(title_low, desc_low)
                if blocked:
                    stats["rule_blocked"] += 1
                    continue

                buy_price, orig_price = extract_prices(title, desc)
                if buy_price is None:
                    continue

                clean_key = re.sub(r"[^a-z0-9]", "", title_low)[:34]
                if clean_key in seen_raw_keys:
                    continue
                seen_raw_keys.add(clean_key)

                raw_leads.append({
                    "key": clean_key,
                    "store": store_name,
                    "title": title[:92],
                    "title_low": title_low,
                    "buy": buy_price,
                    "orig": orig_price,
                    "link": link
                })
        except Exception as e:
            print(f"Feed warning: {e}")

    candidates = []
    for lead in raw_leads[:40]:
        title = lead["title"]
        title_low = lead["title_low"]
        buy_price = lead["buy"]
        orig_price = lead["orig"]
        clean_q = make_clean_amz_query(title)

        if keepa_ok:
            live_data = query_keepa_live(clean_q, title_low, buy_price, keepa_stats)
            if not live_data:
                continue
            amz_price = live_data["amz_price"]
            asin = live_data["asin"]
            base_fba = live_data["base_fba"]
            weight_label = live_data["tier_label"]
            drops30 = live_data["drops30"]
            offers = live_data["offers"]
            now_price = live_data["now_price"]
            avg90_price = live_data["avg90_price"]
            amz_title = live_data["amz_title"]
            amz_search_url = f"https://www.amazon.com/dp/{asin}"
        else:
            base_fba, weight_label = estimate_weight_tier(title_low)
            landed = buy_price + PREP_COST + UPS_COST + PLACEMENT_FEE
            fba_eff = base_fba * 1.035
            req_profit = max(MIN_NET_PROFIT, round(landed * (MIN_ROI / 100.0), 2))
            amz_price = max(MIN_AMZ_PRICE, round((landed + fba_eff + req_profit) / 0.85, 2))
            if orig_price and orig_price < (amz_price * 0.82):
                continue
            asin = "CHECK"
            drops30 = 0
            offers = 0
            now_price = amz_price
            avg90_price = amz_price
            amz_title = ""
            amz_search_url = "https://www.amazon.com/s?k=" + urllib.parse.quote_plus(clean_q)

        net, roi, qty = calc_fba_metrics(buy_price, amz_price, base_fba=base_fba)
        if net < MIN_NET_PROFIT or roi < MIN_ROI:
            continue

        is_new = lead["key"] not in seen_history
        prio = score_candidate(title_low, roi, orig_price, buy_price, is_new, drops30=drops30)

        candidates.append({
            "key": lead["key"],
            "is_new": is_new,
            "store": lead["store"],
            "title": title,
            "amz_title": amz_title,
            "clean_q": clean_q,
            "asin": asin,
            "buy": buy_price,
            "orig": orig_price,
            "target_amz": amz_price,
            "now_price": now_price,
            "avg90_price": avg90_price,
            "drops30": drops30,
            "offers": offers,
            "fba_tier": weight_label,
            "net": net,
            "roi": roi,
            "qty": qty,
            "link": lead["link"],
            "amz_url": amz_search_url,
            "score": prio
        })

    candidates.sort(key=lambda x: (1 if x["is_new"] else 0, x["score"]), reverse=True)
    top_deals = candidates[:8]
    stats["passed"] = len(top_deals)

    updated_history = list(seen_history) + [d["key"] for d in top_deals if d["key"] not in seen_history]
    save_seen_history(updated_history)
    return top_deals, stats, keepa_stats


def save_csv_for_desktop_app(deals):
    with open("daily_deals.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["store", "title", "asin", "buy", "amz", "fba", "sales30", "offers", "clean_query"])
        for i, d in enumerate(deals, 1):
            asin_val = d["asin"] if d["asin"] != "CHECK" else f"CHECK-{i}"
            writer.writerow([d["store"], d["title"], asin_val, d["buy"], d["target_amz"], 4.95, d["drops30"], d["offers"], d["clean_q"]])


def send_telegram_report(deals, stats, keepa_stats):
    if keepa_stats["active"]:
        mode_label = f"🟢 Keepa API LIVE (5-დონიანი ფილტრი | ტოკენი: {keepa_stats['tokens_left']})"
    else:
        mode_label = "🟡 Pre-Launch Fallback (ჩასვი KEEPA_API_KEY GitHub Secrets-ში)"

    lines = [
        "🌅 <b>AMZ დილის ავტო-სკანერი v5 Keepa LIVE</b>",
        f"რეჟიმი: {html_escape(mode_label)}",
        f"📊 RSS სკანირდა: <code>{stats['scanned']}</code> | Keepa-ში გადამოწმდა: <code>{keepa_stats['queries']}</code> ფიზიკური ლიდი",
        f"🛡️ <b>Keepa-მ დაბლოკა:</b> დაბალი ფასი/მარჟა: <code>{keepa_stats['rejected_price']}</code> | Amazon ზის: <code>{keepa_stats['rejected_amz_seller']}</code> | ნელი (&lt;25 გაყ./თვე): <code>{keepa_stats['rejected_slow']}</code> | IP/კონკურენცია: <code>{keepa_stats['rejected_offers']}</code>",
        "──────────────────"
    ]

    if not deals:
        lines.append(
            "✅ <b>სრული სიმკაცრის შედეგი:</b> ამ საათში მაღაზიების აქციებიდან არცერთმა ნივთმა არ დააკმაყოფილა ხუთივე პირობა "
            "(რეალური მოგება &gt;= $4.00, ROI &gt;= 18%, გაყიდვები &gt;= 25/თვე, 3-26 სელერი, No Amazon, Prep $1.65 + UPS $0.45 + Placement $0.35).\n\n"
            "⏱️ <i>არცერთი ტყუილი ლინკი აღარ გამოგეგზავნება — ბოტი ავტომატურად დაიჭერს პირველივე ნამდვილ მომგებიან პარტიას 08:00 და 14:30 სკანირებებზე!</i>"
        )
    else:
        for idx, d in enumerate(deals, 1):
            safe_store = html_escape(d["store"])
            safe_title = html_escape(d["title"])
            safe_amz_title = html_escape(d["amz_title"])
            safe_tier = html_escape(d["fba_tier"])
            safe_link = html_escape(d["link"])
            safe_amz = html_escape(d["amz_url"])
            safe_asin = html_escape(d["asin"])
            new_badge = "🆕 " if d["is_new"] else ""

            lines.append(
                f"<b>{idx}. {new_badge}[{safe_store}] {safe_title}</b>\n"
                f"📦 Amz (<code>{safe_asin}</code>): <i>{safe_amz_title}</i>\n"
                f"🛒 ყიდვა: <code>${d['buy']:.2f}</code> | 🎯 Amz ახლა: <code>${d['now_price']:.2f}</code> (90დღ საშ: <code>${d['avg90_price']:.2f}</code>)\n"
                f"💵 სუფთა მოგება: <code>${d['net']:.2f}</code> (<code>{d['roi']}%</code> ROI) | 📈 გაყიდვა/30დღ: <code>{d['drops30']}+</code> | 👥 სელერი: <code>{d['offers']}</code>\n"
                f"⚖️ <i>{safe_tier}</i> | სატესტო პარტია: <code>{d['qty']} ც</code>\n"
                f"🔗 <a href=\"{safe_link}\">{safe_store}-ის ლინკი</a>  |  🔎 <a href=\"{safe_amz}\">Amazon ASIN</a>\n"
            )

    lines.append("🔒 <i>ყიდვამდე 5-წამიანი კონტროლი: შეამოწმე ფოტოს იდენტურობა (1-Pack vs 1-Pack) და Ungated სტატუსი.</i>")
    text = "\n".join(lines)

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = urllib.parse.urlencode({
        "chat_id": CHAT_ID,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": "true"
    }).encode("utf-8")

    try:
        req = urllib.request.Request(url, data=payload)
        with urllib.request.urlopen(req, timeout=15) as resp:
            print("Telegram status:", resp.status)
    except urllib.error.HTTPError as err:
        err_body = err.read().decode("utf-8", errors="replace")
        print("Telegram HTTPError:", err.code, err_body)
        raise


if __name__ == "__main__":
    found_deals, scan_stats, k_stats = fetch_rss_deals()
    print(f"Scanned {scan_stats['scanned']} | Keepa Active={k_stats['active']} Queries={k_stats['queries']} -> Passed {len(found_deals)} deals")
    save_csv_for_desktop_app(found_deals)
    if BOT_TOKEN and CHAT_ID:
        send_telegram_report(found_deals, scan_stats, k_stats)
    else:
        print("Missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID")
