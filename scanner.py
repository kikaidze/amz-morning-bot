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
MAX_BUY_PRICE = 38.00
HISTORY_FILE = "seen_deals.json"

AMAZON_DEAL_SIGNALS = [
    "at amazon", "on amazon", "amazon:", "amazon has", "amazon offers",
    "w/ prime", "with prime", "prime members", "prime exclusive", "free shipping w/ prime",
    "subscribe & save", "subscribe &amp; save", "subscribe and save", "w/ s&s", "w/ s&amp;s",
    "via s&s", "s&s", "clipped coupon", "clip coupon", "alexa shopping", "amazon haul",
    "amazon basics", "amazonbasics", "amazon resale", "amazon warehouse", "whole foods", "woot"
]

BLOCKED_KEYWORDS = [
    "cordless", "custom photo", "personalized", "monogram", "muk luks",
    "booties", "bootie", "boot", "doordash", "uber eats", "instacart", "grubhub", "amex",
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
    "blink", "ring ", "eero", "echo ", "fire tv", "kindle", "worx",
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
    "Best Buy": ["best buy", "bestbuy"],
    "Northern Tool": ["northern tool"],
    "Zoro": ["at zoro", "@ zoro"],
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
                    return data[-350:]
        except Exception:
            pass
    return []


def save_seen_history(keys):
    try:
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(keys[-350:], f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"History save note: {e}")


def detect_retail_store(title_low, link_low, first_sentence_low, fallback_store=None):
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

    lead = first_sentence_low[:140]
    if "amazon" not in lead:
        for store_name, tokens in RETAIL_STORES.items():
            for tok in tokens:
                if tok in lead:
                    return store_name

    if fallback_store and "amazon" not in check_zone:
        return fallback_store
    return None


def check_blocks(title_low, desc_low):
    combined = title_low + " " + desc_low[:220]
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
        if int(m) >= 16:
            return True, f"{m}in-bulky"

    lb_matches = re.findall(r'\b([1-9][0-9]?)\s*(?:lb|lbs|pound|pounds)\b', title_low)
    for m in lb_matches:
        if int(m) >= 4:
            return True, f"{m}lb-heavy"

    pack_m = re.search(r'\b([2-9]|1[0-9])\s*-\s*(?:pack|pk|ct|count)\b', title_low)
    oz_m = re.search(r'\b([1-9][0-9](?:\.[0-9])?)\s*-?\s*(?:fl\.?\s*oz|oz|ounce)\b', title_low)
    if pack_m and oz_m:
        total_oz = int(pack_m.group(1)) * float(oz_m.group(1))
        if total_oz >= 38.0:
            return True, f"{int(total_oz)}oz-heavy-liquid"
    elif oz_m and float(oz_m.group(1)) >= 42.0:
        return True, f"{oz_m.group(1)}oz-heavy"

    return False, ""


def extract_prices(title, desc):
    cleaned_title = re.sub(r"(?i)(?:on|over|w/|with|orders\s+of)\s*\$\s*(?:25|35|49|50)\+?", " ", title)
    t_matches = re.findall(r"\$([0-9]+(?:\.[0-9]{1,2})?)", cleaned_title)
    t_prices = [float(m) for m in t_matches if 3.25 <= float(m) <= MAX_BUY_PRICE]
    if not t_prices:
        d_matches = re.findall(r"(?i)(?:now|only|for|sale|price)\s*\$([0-9]+(?:\.[0-9]{1,2})?)", desc[:220])
        t_prices = [float(m) for m in d_matches if 3.25 <= float(m) <= MAX_BUY_PRICE]
    if not t_prices:
        return None, None

    buy_price = min(t_prices)

    ref_zone = title + " " + desc[:300]
    orig_matches = re.findall(r"(?i)(?:was|reg\.?|regular|originally|list|msrp|value)\s*:?\s*\$([0-9]+(?:\.[0-9]{1,2})?)", ref_zone)
    orig_prices = [float(x) for x in orig_matches if float(x) > buy_price * 1.35]
    orig_price = max(orig_prices) if orig_prices else None
    return buy_price, orig_price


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
        r"(?i)\b(walmart|wm|target|home depot|homedepot|lowe's|lowes|kohl's|kohls|walgreens|cvs|staples|office depot|macy's|macys|ulta|chewy|petsmart|petco|ace hardware|menards|tractor supply|wayfair|best buy|bestbuy|zoro|northern tool|free shipping|free s&h|free store pickup|clearance|sale|deal|off|w/|with|coupon|select|various|more options)\b",
        " ",
        t
    )
    t = re.sub(r"[^A-Za-z0-9\-\s]", " ", t)
    words = [w for w in t.split() if len(w) > 1][:8]
    return " ".join(words) if words else title[:40]


def score_candidate(title_low, roi, orig_price, buy_price, is_new, drops30=0):
    score = roi + min(45, drops30 * 0.3)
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
    return round(score, 1)


def extract_pack_count(text_low):
    m = re.search(r'\b([2-9]|1[0-9]|2[0-4])\s*-?\s*(?:pack|pk|ct|count)\b', text_low or "")
    return int(m.group(1)) if m else 1


def extract_model_tokens(text_low):
    """პოულობს კონკრეტულ მოდელის კოდებს (მაგ: wx252l, dw2166), რომ სხვა მოდელზე არ შეცდეს."""
    ignore_units = {"10oz", "12oz", "16oz", "20oz", "22oz", "24oz", "32oz", "2pack", "3pack", "4pack", "6pack", "12pack"}
    tokens = re.findall(r'\b([a-z]{1,4}[0-9]{2,5}[a-z0-9]{0,3})\b', text_low or "")
    return [t for t in tokens if len(t) >= 5 and t not in ignore_units]


def query_keepa_live(search_term, deal_title_low, buy_price, keepa_stats):
    if not KEEPA_KEY or not search_term:
        return None, None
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

        if tokens_left is not None and tokens_left < 25:
            time.sleep(3.5)

        deal_pack = extract_pack_count(deal_title_low)
        deal_models = extract_model_tokens(deal_title_low)
        products = data.get("products") or []
        best_watch = None

        for p in products[:4]:
            asin = p.get("asin", "")
            amz_title = (p.get("title") or "").strip()
            amz_title_low = amz_title.lower()
            if not asin or not amz_title:
                continue

            # თუ მაღაზიის სათაურში მოდელის კოდი წერია (მაგ. WX252L), Amazon-ის სათაურში ან მოდელშიც იგივე უნდა ეწეროს!
            p_model_low = (p.get("model") or "").lower()
            if deal_models:
                if not any((m in amz_title_low or m in p_model_low) for m in deal_models):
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
            amz_on_listing = (amz_now is not None and amz_now > 0) or (amz_oos90 is not None and 0 <= amz_oos90 < 65)

            drops30 = stats.get("salesRankDrops30", 0) or 0
            offers_now = current[11] if len(current) > 11 else -1

            bb_now = current[18] if (len(current) > 18 and current[18] and current[18] > 0) else (current[1] if len(current) > 1 else -1)
            bb_avg90 = avg90[18] if (len(avg90) > 18 and avg90[18] and avg90[18] > 0) else (avg90[1] if len(avg90) > 1 else bb_now)
            if not bb_now or bb_now <= 0:
                keepa_stats["rejected_price"] += 1
                continue

            safe_cents = min(bb_now, bb_avg90) if (bb_avg90 and bb_avg90 > 0) else bb_now
            safe_amz_price = round(safe_cents / 100.0, 2)
            now_amz_price = round(bb_now / 100.0, 2)
            avg90_amz_price = round(bb_avg90 / 100.0, 2) if (bb_avg90 and bb_avg90 > 0) else now_amz_price

            pkg_grams = p.get("packageWeight") or 0
            pkg_lb = round(pkg_grams / 453.59, 2) if pkg_grams > 0 else 1.15
            if pkg_lb > 3.8:
                continue
            if pkg_lb <= 1.0:
                real_base_fba, tier_label = 4.35, f"{pkg_lb:.1f} lb მსუბუქი"
            elif pkg_lb <= 2.0:
                real_base_fba, tier_label = 4.95, f"{pkg_lb:.1f} lb სტანდარტ."
            else:
                real_base_fba, tier_label = 5.65, f"{pkg_lb:.1f} lb საშუალო"

            net, roi, qty = calc_fba_metrics(buy_price, safe_amz_price, base_fba=real_base_fba)

            item_payload = {
                "asin": asin,
                "amz_title": amz_title[:85],
                "amz_price": safe_amz_price,
                "now_price": now_amz_price,
                "avg90_price": avg90_amz_price,
                "drops30": drops30,
                "offers": offers_now if (offers_now and offers_now > 0) else 1,
                "amz_seller": bool(amz_on_listing),
                "base_fba": real_base_fba,
                "weight_lb": pkg_lb,
                "tier_label": tier_label,
                "net": net,
                "roi": roi,
                "qty": qty
            }

            if amz_on_listing:
                keepa_stats["rejected_amz_seller"] += 1
                item_payload["note"] = "Amazon.com ზის ლისტინგზე"
                if net > 1.0 and best_watch is None:
                    best_watch = item_payload
                continue

            if drops30 < 25:
                keepa_stats["rejected_slow"] += 1
                item_payload["note"] = f"ნელი ბრუნვა ({drops30} გაყ./30დღ)"
                if net >= 1.5 and drops30 >= 5 and best_watch is None:
                    best_watch = item_payload
                continue

            if offers_now is not None and offers_now != -1 and (offers_now < 3 or offers_now > 28):
                keepa_stats["rejected_offers"] += 1
                item_payload["note"] = f"სელერების რისკი ({offers_now} სელერი)"
                if net >= 2.0 and best_watch is None:
                    best_watch = item_payload
                continue

            if safe_amz_price >= MIN_AMZ_PRICE and net >= MIN_NET_PROFIT and roi >= MIN_ROI:
                item_payload["note"] = "5/5 მწვანე — ყველა ფილტრი გავლილია"
                return "GREEN", item_payload
            else:
                keepa_stats["rejected_price"] += 1
                item_payload["note"] = f"მარჟა ზღვარზე დაბალია (${net:.2f} / {roi:.1f}%)"
                if net >= 0.50 and best_watch is None:
                    best_watch = item_payload

        if best_watch:
            return "WATCH", best_watch
    except Exception as e:
        print(f"Keepa lookup note ({search_term}): {e}")
    return None, None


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


def build_feed_sources():
    sd = "https://" + "slickdeals.net/newsearch.php?"
    hm = "https://" + "hip2save.com/"
    return [
        (sd + "q=walmart+-amazon&searcharea=deals&searchin=first&rss=1", "Walmart"),
        (sd + "q=walmart+clearance+-amazon&searcharea=deals&searchin=first&rss=1", "Walmart"),
        (sd + "q=walmart+rollback+-amazon&searcharea=deals&searchin=first&rss=1", "Walmart"),
        (sd + "q=target+-amazon&searcharea=deals&searchin=first&rss=1", "Target"),
        (sd + "q=target+clearance+-amazon&searcharea=deals&searchin=first&rss=1", "Target"),
        (sd + "q=walgreens+-amazon&searcharea=deals&searchin=first&rss=1", "Walgreens"),
        (sd + "q=cvs+-amazon&searcharea=deals&searchin=first&rss=1", "CVS"),
        (sd + "q=kohls+-amazon&searcharea=deals&searchin=first&rss=1", "Kohl's"),
        (sd + "q=staples+OR+officedepot+-amazon&searcharea=deals&searchin=first&rss=1", None),
        (sd + "q=homedepot+OR+lowes+-amazon&searcharea=deals&searchin=first&rss=1", None),
        (sd + "q=menards+OR+ace+OR+zoro+-amazon&searcharea=deals&searchin=first&rss=1", None),
        (sd + "q=petsmart+OR+petco+OR+chewy+-amazon&searcharea=deals&searchin=first&rss=1", None),
        (sd + "q=ulta+OR+macys+OR+wayfair+-amazon&searcharea=deals&searchin=first&rss=1", None),
        (sd + "q=bestbuy+clearance+-amazon&searcharea=deals&searchin=first&rss=1", "Best Buy"),
        (sd + "q=tractor+supply+OR+northern+tool+-amazon&searcharea=deals&searchin=first&rss=1", None),
        (sd + "q=filter+OR+refill+OR+cartridge+OR+replacement+-amazon&searcharea=deals&searchin=first&rss=1", None),
        (sd + "q=3m+OR+scotch+OR+command+OR+oxo+OR+rubbermaid+-amazon&searcharea=deals&searchin=first&rss=1", None),
        (sd + "q=brita+OR+bissell+OR+swiffer+OR+scrub+OR+febreze+-amazon&searcharea=deals&searchin=first&rss=1", None),
        (sd + "q=gillette+OR+oral-b+OR+waterpik+OR+conair+OR+revlon+-amazon&searcharea=deals&searchin=first&rss=1", None),
        (sd + "q=sharpie+OR+gorilla+OR+loctite+OR+wd-40+OR+meguiar+-amazon&searcharea=deals&searchin=first&rss=1", None),
        (sd + "q=irwin+OR+klein+OR+fiskars+OR+channellock+OR+tekton+-amazon&searcharea=deals&searchin=first&rss=1", None),
        (sd + "q=kong+OR+nylabone+OR+furminator+OR+chuckit+-amazon&searcharea=deals&searchin=first&rss=1", None),
        (sd + "mode=popdeals&searcharea=deals&searchin=first&rss=1", None),
        (sd + "mode=frontpage&searcharea=deals&searchin=first&rss=1", None),
        (hm + "deals/walmart/feed/", "Walmart"),
        (hm + "deals/target/feed/", "Target")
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
    stats = {"scanned": 0, "amz_blocked": 0, "rule_blocked": 0, "passed": 0, "watchlist": 0}
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

    for url, fallback_store in build_feed_sources():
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

                store_name = detect_retail_store(title_low, link_low, desc_low[:160], fallback_store=fallback_store)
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

                lead_prio = score_candidate(title_low, 20.0, orig_price, buy_price, clean_key not in seen_history)
                raw_leads.append({
                    "key": clean_key,
                    "store": store_name,
                    "title": title[:95],
                    "title_low": title_low,
                    "buy": buy_price,
                    "orig": orig_price,
                    "link": link,
                    "lead_prio": lead_prio
                })
        except Exception as e:
            print(f"Feed warning: {e}")

    raw_leads.sort(key=lambda x: x["lead_prio"], reverse=True)

    green_deals = []
    watch_deals = []

    for lead in raw_leads[:55]:
        title = lead["title"]
        title_low = lead["title_low"]
        buy_price = lead["buy"]
        orig_price = lead["orig"]
        clean_q = make_clean_amz_query(title)
        is_new = lead["key"] not in seen_history

        if keepa_ok:
            verdict, live_data = query_keepa_live(clean_q, title_low, buy_price, keepa_stats)
            if not verdict or not live_data:
                continue

            entry = {
                "key": lead["key"],
                "status": verdict,
                "note": live_data.get("note", ""),
                "is_new": is_new,
                "store": lead["store"],
                "title": title,
                "amz_title": live_data["amz_title"],
                "clean_q": clean_q,
                "asin": live_data["asin"],
                "buy": buy_price,
                "orig": orig_price,
                "target_amz": live_data["amz_price"],
                "now_price": live_data["now_price"],
                "avg90_price": live_data["avg90_price"],
                "drops30": live_data["drops30"],
                "offers": live_data["offers"],
                "amz_seller": live_data["amz_seller"],
                "base_fba": live_data["base_fba"],
                "weight_lb": live_data["weight_lb"],
                "fba_tier": live_data["tier_label"],
                "net": live_data["net"],
                "roi": live_data["roi"],
                "qty": live_data["qty"],
                "link": lead["link"],
                "amz_url": f"https://www.amazon.com/dp/{live_data['asin']}",
                "keepa_url": f"https://keepa.com/#!product/1-{live_data['asin']}",
                "score": score_candidate(title_low, live_data["roi"], orig_price, buy_price, is_new, drops30=live_data["drops30"])
            }
            if verdict == "GREEN":
                green_deals.append(entry)
            else:
                watch_deals.append(entry)

    green_deals.sort(key=lambda x: (1 if x["is_new"] else 0, x["score"]), reverse=True)
    watch_deals.sort(key=lambda x: x["net"], reverse=True)

    top_green = green_deals[:12]
    top_watch = watch_deals[:18]
    stats["passed"] = len(top_green)
    stats["watchlist"] = len(top_watch)

    updated_history = list(seen_history) + [d["key"] for d in top_green if d["key"] not in seen_history]
    save_seen_history(updated_history)
    return top_green, top_watch, stats, keepa_stats


def save_outputs(green_deals, watch_deals, stats, keepa_stats):
    all_for_csv = green_deals + watch_deals
    with open("daily_deals.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["status", "store", "title", "asin", "buy", "amz_safe", "amz_now", "amz_avg90", "fba_base", "sales30", "offers", "amzSeller", "net", "roi", "link"])
        for d in all_for_csv:
            writer.writerow([
                d["status"], d["store"], d["title"], d["asin"], d["buy"], d["target_amz"],
                d["now_price"], d["avg90_price"], d["base_fba"], d["drops30"], d["offers"],
                str(d["amz_seller"]).lower(), d["net"], d["roi"], d["link"]
            ])

    now_utc = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    payload = {
        "updated_at": now_utc,
        "rules": {
            "prep_cost": PREP_COST,
            "ups_cost": UPS_COST,
            "placement_fee": PLACEMENT_FEE,
            "min_amz": MIN_AMZ_PRICE,
            "min_net": MIN_NET_PROFIT,
            "min_roi": MIN_ROI
        },
        "stats": stats,
        "keepa": keepa_stats,
        "green_deals": green_deals,
        "watch_deals": watch_deals
    }
    with open("deals.json", "w", encoding="utf-8") as jf:
        json.dump(payload, jf, ensure_ascii=False, indent=2)


def send_telegram_report(green_deals, watch_deals, stats, keepa_stats):
    if keepa_stats["active"]:
        mode_label = f"🟢 Keepa API LIVE (ტოკენი: {keepa_stats['tokens_left']})"
    else:
        mode_label = "🟡 Pre-Launch Fallback"

    lines = [
        "🌅 <b>AMZ Command Center v6.1 — Keepa LIVE</b>",
        f"რეჟიმი: {html_escape(mode_label)}",
        f"📊 RSS სკანირდა: <code>{stats['scanned']}</code> | Keepa-ში გადამოწმდა: <code>{keepa_stats['queries']}</code> პროდუქტი",
        f"🛡️ <b>Keepa ფილტრი:</b> მწვანე: <code>{len(green_deals)}</code> | სათვალთვალო: <code>{len(watch_deals)}</code> | დაბალი მარჟა: <code>{keepa_stats['rejected_price']}</code> | Amz ზის: <code>{keepa_stats['rejected_amz_seller']}</code> | ნელი: <code>{keepa_stats['rejected_slow']}</code>",
        "──────────────────"
    ]

    if not green_deals:
        lines.append(
            "✅ <b>მკაცრი 5/5 მწვანე სია ცარიელია</b> — ამ საათში არცერთმა აქციამ არ გადალახა ხუთივე ზღვარი ერთდროულად "
            "($4.00+ სუფთა მოგება ყველა ხარჯის შემდეგ, 18%+ ROI, 25+ გაყიდვა/თვე, ზუსტი მოდელის კოდი, No Amazon).\n"
        )
        if watch_deals:
            top_w = watch_deals[0]
            lines.append(
                f"👀 <b>ყველაზე ახლო კანდიდატი აპლიკაციის Watchlist-ში:</b>\n"
                f"[{html_escape(top_w['store'])}] {html_escape(top_w['title'][:70])}\n"
                f"ყიდვა: <code>${top_w['buy']:.2f}</code> | Amz: <code>${top_w['now_price']:.2f}</code> (<code>{top_w['asin']}</code>) | მოგება: <code>${top_w['net']:.2f}</code> (<i>{html_escape(top_w['note'])}</i>)\n"
            )
    else:
        for idx, d in enumerate(green_deals[:8], 1):
            safe_store = html_escape(d["store"])
            safe_title = html_escape(d["title"])
            safe_amz_title = html_escape(d["amz_title"])
            safe_tier = html_escape(d["fba_tier"])
            safe_link = html_escape(d["link"])
            safe_amz = html_escape(d["amz_url"])
            safe_keepa = html_escape(d["keepa_url"])
            safe_asin = html_escape(d["asin"])
            new_badge = "🆕 " if d["is_new"] else ""

            lines.append(
                f"<b>{idx}. {new_badge}[{safe_store}] {safe_title}</b>\n"
                f"📦 Amz (<code>{safe_asin}</code>): <i>{safe_amz_title}</i>\n"
                f"🛒 ყიდვა: <code>${d['buy']:.2f}</code> | 🎯 Amz ახლა: <code>${d['now_price']:.2f}</code> (90დღ: <code>${d['avg90_price']:.2f}</code>)\n"
                f"💵 სუფთა მოგება: <code>${d['net']:.2f}</code> (<code>{d['roi']}%</code> ROI) | 📈 გაყ./30დღ: <code>{d['drops30']}+</code> | 👥 სელერი: <code>{d['offers']}</code>\n"
                f"⚖️ <i>{safe_tier}</i> | პარტია: <code>{d['qty']} ც</code>\n"
                f"🔗 <a href=\"{safe_link}\">{safe_store}</a>  |  🔎 <a href=\"{safe_amz}\">Amazon</a>  |  📉 <a href=\"{safe_keepa}\">Keepa</a>\n"
            )

    lines.append("📂 <i>განახლებული deals.json და daily_deals.csv მზადაა შენს Command Center აპლიკაციაში!</i>")
    text = "\n".join(lines)

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = urllib.parse.urlencode({
        "chat_id": CHAT_ID,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": "true"
    }).encode("utf-8")

    req = urllib.request.Request(url, data=payload)
    with urllib.request.urlopen(req, timeout=15) as resp:
        print("Telegram status:", resp.status)


if __name__ == "__main__":
    greens, watches, scan_stats, k_stats = fetch_rss_deals()
    print(f"Scanned {scan_stats['scanned']} | Keepa Active={k_stats['active']} Queries={k_stats['queries']} -> Green={len(greens)} Watch={len(watches)}")
    save_outputs(greens, watches, scan_stats, k_stats)
    if BOT_TOKEN and CHAT_ID:
        send_telegram_report(greens, watches, scan_stats, k_stats)
