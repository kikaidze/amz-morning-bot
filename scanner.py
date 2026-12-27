import os
import csv
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
import json
import gzip
import re

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
KEEPA_KEY = os.environ.get("KEEPA_API_KEY", "")

PREP_COST = 1.25
UPS_COST = 0.45
MIN_AMZ_PRICE = 18.00
MIN_NET_PROFIT = 4.00
MIN_ROI = 18.0
MAX_BUDGET_PER_ITEM = 250.0
MAX_BUY_PRICE = 24.00
HISTORY_FILE = "seen_deals.json"

# 1. Amazon-ის საკუთარი აქციების მკაცრი ბლოკი (Amazon-იდან Amazon FBA-ზე გადაყიდვა აკრძალულია!)
AMAZON_DEAL_SIGNALS = [
    "at amazon", "on amazon", "amazon:", "amazon has", "amazon offers",
    "w/ prime", "with prime", "prime members", "prime exclusive", "free shipping w/ prime",
    "subscribe & save", "subscribe &amp; save", "subscribe and save", "w/ s&s", "w/ s&amp;s",
    "via s&s", "s&s", "clipped coupon", "clip coupon", "alexa shopping", "amazon haul",
    "amazon basics", "amazonbasics", "amazon resale", "amazon warehouse", "whole foods", "woot"
]

# 2. კატეგორიის, გაბარიტების, სითხე/მინის, სეზონური, Hazmat/ბატარეის და მეორადი საქონლის ბლოკი
BLOCKED_KEYWORDS = [
    # მეორადი / ვიტრინის
    "refurbished", "renewed", "used", "pre-owned", "without tags", "open box", "scratch and dent",
    "blemished", "factory reconditioned", "reconditioned",
    # ტანსაცმელი, ფეხსაცმელი, მოდა, ლიცენზირებული სპორტი
    "sunglasses", "t-shirt", "shirt", "sneakers", "jeans", "hoodie", "shoes", "boots", "sandals",
    "slippers", "crocs", "clog", "loafers", "heels", "jacket", "coat", "sweater", "pullover",
    "fleece", "cardigan", "pants", "trousers", "leggings", "joggers", "shorts", "socks",
    "underwear", "boxer", "briefs", "bra ", "bras ", "lingerie", "pajama", "robe", "dress",
    "skirt", "blouse", "jersey", "hat ", "cap ", "beanie", "gloves", "scarf", "belt", "wallet",
    "handbag", "purse", "backpack", "luggage", "suitcase", "watch", "jewelry", "necklace",
    "bracelet", "earrings", "ring ", "nfl ", "nba ", "mlb ", "nhl ", "ncaa", "apparel",
    # Hazmat, ბატარეა, ელექტრონიკა, აეროზოლი/აალებადი
    "smartwatch", "smart watch", "lithium", "power bank", "powerbank", "battery", "batteries",
    "rechargeable", "charger", "charging", "usb-c", "usb c", "power strip", "surge protector",
    "earbuds", "headphones", "headset", "speaker", "soundbar", "bluetooth", "router", "modem",
    "monitor", "keyboard", "mouse", "webcam", "printer", "laptop", "tablet", "iphone", "ipad",
    "macbook", "airpods", "galaxy", "pixel", "ps5", "ps4", "xbox", "nintendo", "switch",
    "video game", "digital", "download", "steam", "pcdd", "aerosol", "butane", "propane",
    "flammable", "bleach", "pesticide", "insecticide", "repellent", "sanitizer",
    # საკვები, სასმელი, ბავშვის კვება/საფენები, წამლები/ვიტამინები, ცხოველის საკვები (Gated)
    "cereal", "snack", "candy", "chocolate", "soda", "coffee", "tea ", "chips", "cookies",
    "cracker", "oatmeal", "protein", "shake", "energy drink", "grocery", "mustard", "sauce",
    "ketchup", "mayo", "soup", "pasta", "rice", "nuts", "almond", "peanut", "jerky", "gum ",
    "vitamin", "supplement", "gummies", "probiotic", "melatonin", "medicine", "toothpaste",
    "diaper", "diapers", "baby wipes", "infant", "formula", "bully stick", "bully sticks",
    "dog treat", "dog treats", "cat treat", "dog chew", "dog chews", "dog food", "cat food",
    "raw hide", "rawhide", "pizzle",
    # მსხვრევადი მინა / კერამიკა და Bulky / მძიმე
    "borosilicate", "glass storage", "glass container", "glassware", "wine glass", "drinkware",
    "dinnerware", "stoneware", "porcelain", "ceramic mug", "mirror", "vase", "candle",
    "toaster", "air fryer", "microwave", "refrigerator", "fridge", "freezer", "washer", "dryer",
    "dishwasher", "mattress", "pillow", "comforter", "quilt", "bedding", "sheet set", "rug ",
    "curtain", "sofa", "couch", "chair", "desk", "table", "bookshelf", "cabinet", "dresser",
    "bed frame", "patio", "grill", "griddle", "lawn mower", "snow blower", "generator",
    "pressure washer", "chainsaw", "leaf blower", "shop vac", "vacuum", "ladder", "wheelbarrow",
    "shelving", "blow mold", "inflatable", "tree ", "tv ", "television", "treadmill", "dumbbell",
    "kettlebell", "bike", "bicycle", "scooter", "stroller", "car seat", "litter-robot", "litter",
    # სეზონური ნაშთები და In-Store / YMMV / Rebate ხაფანგები
    "christmas", "xmas", "ornament", "wreath", "holiday", "santa", "grinch", "advent",
    "stocking", "halloween", "easter", "valentine", "thanksgiving",
    "select stores", "select walmart", "select target", "in-store", "in store", "b&m",
    "brick and mortar", "pickup only", "store pickup only", "local pickup", "ymmv",
    "gift card", "e-gift", "membership", "subscription", "free trial", "rebate", "trade-in",
    "bogo", "buy one get one", "earn $", "kohl's cash", "kohls cash", "walgreens cash"
]

# 3. 200+ მაღაზიების საკუთარი ექსკლუზიური (Store Brands) და მკაცრი Gated/IP Private Label ბრენდები
BLOCKED_BRANDS = [
    # Macy's Private/House Brands (Sedona და სხვ.)
    "sedona", "sedona kitchen", "tools of the trade", "cellar", "the cellar", "martha stewart",
    "hotel collection", "charter club", "style & co", "inc international", "alfani", "club room",
    "karen scott", "jennifer Moore", "created for macy", "belgian", "culinary science",
    # Best Buy
    "insignia", "rocketfish", "modal", "dynex", "platinum", "bella pro",
    # Walmart
    "mainstays", "great value", "equate", "onn.", "onn ", "ozark trail", "hyper tough",
    "hart ", "pen+gear", "parent's choice", "ol' roy", "special kitty", "time and tru",
    "terra & sky", "wonder nation", "athletic works", "george ", "no boundaries", "scoop ",
    "free assembly", "better homes & gardens", "holiday time", "way to celebrate", "vibrant life",
    "thyme & table", "expert grill", "your zone", "protege", "tal ",
    # Target
    "up & up", "good & gather", "market pantry", "threshold", "room essentials", "hearth & hand",
    "opalhouse", "project 62", "brightroom", "heyday", "cat & jack", "all in motion",
    "a new day", "universal thread", "wild fable", "goodfellow", "dealworthy", "mondo llama",
    "boots & barkley", "favorite day", "everspring", "smartly", "figmint", "casaluna", "embark",
    # Home Depot & Lowe's
    "husky", "hdx", "defiant", "commercial electric", "hampton bay", "glacier bay", "vigoro",
    "ecosmart", "stylewell", "home decorators", "ryobi", "ridgid", "kobalt", "project source",
    "utilitech", "harbor breeze", "allen + roth", "reliabilt", "holiday living", "craftsman",
    "firm grip", "anvil", "feit electric",
    # Kohl's, Staples, Walgreens/CVS, Petco/PetSmart, Bed/Home
    "sonoma", "croft & barrow", "apt. 9", "tek gear", "the big one", "food network", "lc lauren",
    "simply vera", "jumping beans", "nine west",
    "tru red", "nxt technologies", "perk ", "union & scale", "coastwide",
    "nice!", "walgreens", "cvs health", "beauty 360", "gold emblem", "kirkland", "member's mark",
    "top paw", "authority", "everyyay", "wholehearted", "arcadia trail", "you & me",
    # მკაცრად Gated / IP Complaint / Private Label ბრენდები ახალ ანგარიშზე
    "pampers", "huggies", "luv ", "luvs", "natural farm", "blue buffalo", "purina", "royal canin",
    "milwaukee", "dewalt", "makita", "bosch", "dyson", "shark", "ninja", "keurig", "vitamix",
    "kitchenaid", "cuisinart", "breville", "nespresso", "apple", "sony", "bose", "jbl",
    "beats", "garmin", "gopro", "canon", "nikon", "lego", "funko", "pokemon", "barbie",
    "hot wheels", "NERF", "nerf", "hasbro", "mattel", "fisher-price", "melissa & doug",
    "disney", "marvel", "star wars", "harry potter", "nike", "adidas", "puma",
    "reebok", "under armour", "new balance", "converse", "vans", "skechers", "levi", "dkny",
    "calvin klein", "tommy hilfiger", "ralph lauren", "michael kors", "coach", "oakley",
    "ray-ban", "yeti", "stanley", "hydro flask", "owala", "workpro", "anker", "ugreen", "baseus",
    "ecoflow", "bluetti", "jackery", "peloton", "theragun", "cerave", "la roche-posay",
    "neutrogena", "olaplex", "ordinary"
]

# 4. რეალური საცალო მაღაზიების იდენტიფიკატორები (მოწმდება მკაცრად სათაურში ან ბმულში — არა ზოგად აღწერაში!)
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
    "Blain's Farm & Fleet": ["blain's", "farm & fleet"],
    "Fleet Farm": ["fleet farm"]
}

# 5. დამწყებისთვის მეგობრული, მსუბუქი საოჯახო/სახარჯი ბრენდები და ტიპები (პრიორიტეტული ქულისთვის)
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
    "klein", "gearwrench", "tekton", "bessey", "estwing", " Vaughan", "olfa", "x-acto",
    "filter", "refill", "replacement", "cartridge", "sponge", "pack", "organizer", "blade",
    "tape", "adhesive", "brush", "cloth", "microfiber"
]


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
    """ამოწმებს, რომ აქცია ნამდვილად გარე საცალო ქსელშია და არა Amazon.com-ზე"""
    # თუ სათაურში ან პირველივე წინადადებაში Amazon-ის აქციის სიგნალია — მკაცრი ბლოკი!
    check_zone = title_low + " " + first_sentence_low
    for amz_sig in AMAZON_DEAL_SIGNALS:
        if amz_sig in check_zone:
            return None
    if "amazon.com" in link_low or "amzn.to" in link_low:
        return None

    # ჯერ სათაურში და URL-ის სლაგში ვეძებთ მაღაზიას
    primary_zone = title_low + " " + link_low
    for store_name, tokens in RETAIL_STORES.items():
        for tok in tokens:
            if tok in primary_zone:
                return store_name

    # თუ სათაურში არ ეწერა, ვამოწმებთ მხოლოდ პირველ 90 სიმბოლოს ("Walmart has...", "Target offers...")
    lead = first_sentence_low[:95]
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

    # გაბარიტის ბლოკი (>= 15 დუიმი)
    inch_matches = re.findall(r'\b([1-9][0-9])\s*(?:in\b|inch|inches|")', title_low)
    for m in inch_matches:
        if int(m) >= 15:
            return True, f"{m}in-bulky"

    # მძიმე წონის ბლოკი (>= 4 lb ან >= 40 oz სითხე)
    lb_matches = re.findall(r'\b([1-9][0-9]?)\s*(?:lb|lbs|pound|pounds)\b', title_low)
    for m in lb_matches:
        if int(m) >= 4:
            return True, f"{m}lb-heavy"

    # მძიმე მრავალბოთლიანი სითხეების ბლოკი (მაგ: 3-Pack 16-Oz = 48 oz = 3+ lb სითხე)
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
    """იღებს შესასყიდ ფასს და თუ მითითებულია ძველი/საცალო ფასი (Was/Reg/List $XX), ითვლის რეალურ ფასდაკლებას"""
    # ამოვიღოთ "on $35+" ან "w/ $35" მიტანის ზღვარი, რომ ფასში არ აერიოს
    cleaned_title = re.sub(r"(?i)(?:on|over|w/|with|orders\s+of)\s*\$\s*35\+?", " ", title)
    t_matches = re.findall(r"\$([0-9]+(?:\.[0-9]{1,2})?)", cleaned_title)
    t_prices = [float(m) for m in t_matches if 3.50 <= float(m) <= MAX_BUY_PRICE]
    if not t_prices:
        return None, None

    buy_price = min(t_prices)

    # ვეძებთ ძველ ფასს ("was $29.99", "reg. $34", "list $28", "($40 value)")
    ref_zone = title + " " + desc[:300]
    orig_matches = re.findall(r"(?i)(?:was|reg\.?|regular|originally|list|msrp|value)\s*:?\s*\$([0-9]+(?:\.[0-9]{1,2})?)", ref_zone)
    orig_prices = [float(x) for x in orig_matches if float(x) > buy_price * 1.35]
    orig_price = max(orig_prices) if orig_prices else None
    return buy_price, orig_price


def estimate_weight_tier(title_low):
    """სავარაუდო FBA ტარიფი წონის კატეგორიის მიხედვით (მცირე <1 lb vs სტანდარტული 1-2 lb)"""
    oz_m = re.search(r'\b([1-9][0-9]?)\s*-?\s*(?:oz|ounce)\b', title_low)
    if oz_m and int(oz_m.group(1)) >= 14:
        return 5.15, "1-2 lb სტანდარტული"
    if any(w in title_low for w in ["set", "3-pack", "4-pack", "6-pack", "kit", "chopper", "container"]):
        return 4.95, "1-1.5 lb სტანდარტული"
    return 4.35, "<1 lb მსუბუქი"


def calc_fba_metrics(buy_price, est_amz_price, base_fba=4.45):
    fba_eff = base_fba * 1.035  # 2026 +3.5% FBA surcharge
    referral = est_amz_price * 0.15
    landed = buy_price + PREP_COST + UPS_COST
    net_profit = est_amz_price - referral - fba_eff - landed
    roi = (net_profit / landed) * 100 if landed > 0 else 0
    safe_qty = min(15, max(1, int(MAX_BUDGET_PER_ITEM // buy_price))) if buy_price > 0 else 1
    return round(net_profit, 2), round(roi, 1), safe_qty


def make_clean_amz_query(title):
    t = re.sub(r"\$[0-9]+(?:\.[0-9]{1,2})?.*", "", title)
    t = re.sub(
        r"(?i)\b(walmart|wm|target|home depot|homedepot|lowe's|lowes|kohl's|kohls|walgreens|cvs|staples|office depot|macy's|macys|ulta|chewy|petsmart|petco|ace hardware|menards|free shipping|free s&h|free store pickup|clearance|sale|deal|off|w/|with|coupon|select|various|more options)\b",
        " ",
        t
    )
    t = re.sub(r"[^A-Za-z0-9\-\s]", " ", t)
    words = [w for w in t.split() if len(w) > 1][:8]
    return " ".join(words) if words else title[:40]


def score_candidate(title_low, roi, orig_price, buy_price, is_new):
    score = roi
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


def query_keepa_live(search_term):
    if not KEEPA_KEY or not search_term:
        return None
    try:
        q = urllib.parse.quote(search_term)
        url = f"https://api.keepa.com/search?key={KEEPA_KEY}&domain=1&type=product&term={q}&stats=90"
        req = urllib.request.Request(url, headers={"Accept-Encoding": "gzip"})
        with urllib.request.urlopen(req, timeout=12) as resp:
            raw = resp.read()
            if resp.info().get("Content-Encoding") == "gzip":
                raw = gzip.decompress(raw)
        data = json.loads(raw.decode("utf-8"))
        products = data.get("products") or []
        for p in products[:3]:
            asin = p.get("asin", "")
            stats = p.get("stats") or {}
            current = stats.get("current") or []
            amz_direct = current[0] if len(current) > 0 else -1
            new_3p = current[1] if len(current) > 1 else -1
            buy_box = current[18] if len(current) > 18 else -1
            sales_drops = stats.get("salesRankDrops30", 0)
            if amz_direct and amz_direct > 0:
                continue  # Amazon.com თავად ზის ლისტინგზე -> გამოვტოვოთ
            real_cents = buy_box if (buy_box and buy_box > 0) else new_3p
            if real_cents and real_cents >= int(MIN_AMZ_PRICE * 100):
                return {
                    "asin": asin,
                    "amz_price": round(real_cents / 100.0, 2),
                    "drops30": sales_drops
                }
    except Exception as e:
        print(f"Keepa lookup note: {e}")
    return None


def build_feed_urls():
    sd = "https://" + "slickdeals.net/newsearch.php?"
    dn = "https://" + "www.dealnews.com/"
    hm = "https://" + "hip2save.com/"
    kb = "https://" + "www.krazycouponlady.com/"
    return [
        sd + "q=walmart+clearance+-amazon&searcharea=deals&searchin=first&rss=1",
        sd + "q=target+clearance+-amazon&searcharea=deals&searchin=first&rss=1",
        sd + "q=walgreens+OR+cvs+clearance+-amazon&searcharea=deals&searchin=first&rss=1",
        sd + "q=kohls+OR+staples+clearance+-amazon&searcharea=deals&searchin=first&rss=1",
        sd + "q=homedepot+OR+lowes+clearance+-amazon&searcharea=deals&searchin=first&rss=1",
        sd + "q=filter+OR+refill+OR+cartridge+OR+replacement+-amazon&searcharea=deals&searchin=first&rss=1",
        sd + "q=3m+OR+scotch+OR+command+OR+oxo+OR+rubbermaid+OR+brita+OR+bissell+-amazon&searcharea=deals&searchin=first&rss=1",
        sd + "q=gillette+OR+oral-b+OR+swiffer+OR+scrub+OR+sharpie+OR+gorilla+-amazon&searcharea=deals&searchin=first&rss=1",
        sd + "mode=popdeals&searcharea=deals&searchin=first&rss=1",
        sd + "mode=frontpage&searcharea=deals&searchin=first&rss=1",
        dn + "c196/Home-Garden/?rss=1",
        hm + "deals/walmart/feed/",
        hm + "deals/target/feed/",
        kb + "coupons-for/walmart/feed"
    ]


def strip_html(raw_html):
    text = re.sub(r"<[^>]+>", " ", raw_html or "")
    return re.sub(r"\s+", " ", text).strip()


def fetch_rss_deals():
    seen_history = set(load_seen_history())
    candidates = []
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

                if not title:
                    continue

                title_low = title.lower()
                desc_low = desc.lower()
                link_low = link.lower()

                # ნაბიჯი 1: მკაცრი საცალო მაღაზიის იდენტიფიკაცია (ბლოკავს Amazon.com-ის საკუთარ აქციებს!)
                store_name = detect_retail_store(title_low, link_low, desc_low[:160])
                if not store_name:
                    stats["amz_blocked"] += 1
                    continue

                # ნაბიჯი 2: ბრენდების, კატეგორიების, სითხეებისა და გაბარიტების ფილტრი
                blocked, _ = check_blocks(title_low, desc_low)
                if blocked:
                    stats["rule_blocked"] += 1
                    continue

                # ნაბიჯი 3: ფასისა და ძველი საცალო ფასის ამოღება
                buy_price, orig_price = extract_prices(title, desc)
                if buy_price is None:
                    continue

                base_fba, weight_label = estimate_weight_tier(title_low)
                clean_q = make_clean_amz_query(title)
                amz_search_url = "https://www.amazon.com/s?k=" + urllib.parse.quote_plus(clean_q)
                google_upc_url = "https://www.google.com/search?q=" + urllib.parse.quote_plus(clean_q + " amazon")

                live_data = query_keepa_live(clean_q) if KEEPA_KEY else None
                if KEEPA_KEY and not live_data:
                    continue

                if live_data:
                    amz_price = live_data["amz_price"]
                    asin = live_data["asin"]
                    amz_search_url = f"https://www.amazon.com/dp/{asin}"
                else:
                    landed = buy_price + PREP_COST + UPS_COST
                    fba_eff = base_fba * 1.035
                    req_profit = max(MIN_NET_PROFIT, round(landed * (MIN_ROI / 100.0), 2))
                    amz_price = max(MIN_AMZ_PRICE, round((landed + fba_eff + req_profit) / 0.85, 2))
                    asin = "CHECK"

                # თუ ძველი საცალო ფასი ცნობილია და ისიც კი საჭირო Amazon ფასზე ბევრად დაბალია -> ხაფანგია, ვყრით!
                if orig_price and orig_price < (amz_price * 0.82):
                    stats["rule_blocked"] += 1
                    continue

                net, roi, qty = calc_fba_metrics(buy_price, amz_price, base_fba=base_fba)
                if net < MIN_NET_PROFIT or roi < MIN_ROI:
                    continue

                clean_key = re.sub(r"[^a-z0-9]", "", title_low)[:34]
                is_new = clean_key not in seen_history
                prio = score_candidate(title_low, roi, orig_price, buy_price, is_new)

                candidates.append({
                    "key": clean_key,
                    "is_new": is_new,
                    "store": store_name,
                    "title": title[:92],
                    "clean_q": clean_q,
                    "asin": asin,
                    "buy": buy_price,
                    "orig": orig_price,
                    "target_amz": amz_price,
                    "fba_tier": weight_label,
                    "net": net,
                    "roi": roi,
                    "qty": qty,
                    "link": link,
                    "amz_url": amz_search_url,
                    "g_url": google_upc_url,
                    "score": prio
                })
        except Exception as e:
            print(f"Feed warning: {e}")

    # ჯერ ახალი (უნიკალური) კანდიდატები მაღალი ქულით, შემდეგ უკვე ნანახი აქტიური კანდიდატები
    candidates.sort(key=lambda x: (1 if x["is_new"] else 0, x["score"]), reverse=True)

    seen_now = set()
    unique = []
    for c in candidates:
        if c["key"] not in seen_now:
            seen_now.add(c["key"])
            unique.append(c)

    top_deals = unique[:8]
    stats["passed"] = len(top_deals)

    updated_history = list(seen_history) + [d["key"] for d in top_deals if d["key"] not in seen_history]
    save_seen_history(updated_history)
    return top_deals, stats


def save_csv_for_desktop_app(deals):
    with open("daily_deals.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["store", "title", "asin", "buy", "amz", "fba", "sales", "amzSeller", "clean_query"])
        for i, d in enumerate(deals, 1):
            asin_val = d["asin"] if d["asin"] != "CHECK" else f"CHECK-{i}"
            writer.writerow([d["store"], d["title"], asin_val, d["buy"], d["target_amz"], 4.50, 200, "false", d["clean_q"]])


def send_telegram_report(deals, stats):
    mode_label = "🟢 Keepa API Live" if KEEPA_KEY else "🟡 Smart Pre-Launch v4 Ultra (14 არხი)"
    price_col_label = "Amz ფასი" if KEEPA_KEY else "საჭირო Amz"
    lines = [
        "🌅 <b>AMZ დილის ავტო-სკანერი v4 Ultra</b>",
        f"რეჟიმი: {mode_label}",
        f"📊 სკანირდა: <code>{stats['scanned']}</code> პოსტი | გაიცხრილა: <code>{stats['scanned'] - stats['passed']}</code> ხაფანგი",
        "🛡️ <b>ახალი დაცვა:</b> დაბლოკილია Amazon-ის საკუთარი აქციები, Macy's/Store ბრენდები (Sedona/Insignia), მძიმე სითხეები (&gt;=36oz), მინა &amp; Pampers",
        "──────────────────"
    ]

    if not deals:
        lines.append(
            "📭 ამ საათში ყველა Amazon-ის შიდა აქცია და მაღაზიის კერძო ბრენდი დაიბლოკა — "
            "სუფთა საცალო არბიტრაჟის ახალი პოზიცია მომდევნო სკანირებაზე დაემატება."
        )
    else:
        for idx, d in enumerate(deals, 1):
            safe_title = d["title"].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            safe_link = d["link"].replace("&", "&amp;")
            safe_amz = d["amz_url"].replace("&", "&amp;")
            new_badge = "🆕 " if d["is_new"] else ""
            orig_badge = ""
            if d["orig"]:
                off_pct = int(((d["orig"] - d["buy"]) / d["orig"]) * 100)
                orig_badge = f" (ძველი: ${d['orig']:.2f}, -{off_pct}%)"

            lines.append(
                f"<b>{idx}. {new_badge}[{d['store']}] {safe_title}</b>\n"
                f"🛒 ყიდვა: <code>${d['buy']:.2f}</code>{orig_badge} | 🎯 {price_col_label}: <code>${d['target_amz']:.2f}+</code>\n"
                f"💵 მოგება: <code>${d['net']:.2f}</code> (<code>{d['roi']}%</code> ROI) | ⚖️ <i>{d['fba_tier']}</i> | 📦 <code>{d['qty']} ც</code>\n"
                f"🔗 <a href=\"{safe_link}\">{d['store']}-ის აქცია</a>  |  🔎 <a href=\"{safe_amz}\">Amazon-ზე შემოწმება</a>\n"
            )

    lines.append("✅ <i>3-წამიანი ტესტი: Amazon-ის ფასი >= საჭირო Amz და Sold by არ არის Amazon.com.</i>")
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
    found_deals, scan_stats = fetch_rss_deals()
    print(f"Scanned {scan_stats['scanned']} -> Passed {len(found_deals)} v4 deals")
    save_csv_for_desktop_app(found_deals)
    if BOT_TOKEN and CHAT_ID:
        send_telegram_report(found_deals, scan_stats)
    else:
        print("Missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID")
