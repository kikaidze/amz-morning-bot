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
MAX_BUY_PRICE = 24.00  # >$24.30 ვერ აკმაყოფილებს 18% ROI-ს $4 ზღვრულ მოგებაზე

# 1. კატეგორიის, გაბარიტების, სეზონური, Hazmat/ბატარეის და მეორადი საქონლის მკაცრი ბლოკი
BLOCKED_KEYWORDS = [
    # მეორადი / ვიტრინის
    "refurbished", "renewed", "used", "pre-owned", "without tags", "open box", "scratch and dent",
    # ტანსაცმელი, ფეხსაცმელი, მოდა, ლიცენზირებული სპორტი
    "sunglasses", "t-shirt", "shirt", "sneakers", "jeans", "hoodie", "shoes", "boots", "sandals",
    "slippers", "crocs", "clog", "loafers", "heels", "jacket", "coat", "sweater", "pullover",
    "fleece", "cardigan", "pants", "trousers", "leggings", "joggers", "shorts", "socks",
    "underwear", "boxer", "briefs", "bra ", "bras ", "lingerie", "pajama", "robe", "dress",
    "skirt", "blouse", "jersey", "hat ", "cap ", "beanie", "gloves", "scarf", "belt", "wallet",
    "handbag", "purse", "backpack", "luggage", "suitcase", "watch", "jewelry", "necklace",
    "bracelet", "earrings", "ring ", "nfl ", "nba", "mlb", "nhl ", "ncaa",
    # Hazmat, ბატარეა, ელექტრონიკა
    "smartwatch", "smart watch", "lithium", "power bank", "powerbank", "battery", "batteries",
    "rechargeable", "charger", "charging", "usb-c", "usb c", "power strip", "surge protector",
    "earbuds", "headphones", "headset", "speaker", "soundbar", "bluetooth", "router", "modem",
    "monitor", "keyboard", "mouse", "webcam", "printer", "laptop", "tablet", "iphone", "ipad",
    "macbook", "airpods", "galaxy", "pixel", "ps5", "ps4", "xbox", "nintendo", "switch",
    "video game", "digital", "download", "steam", "pcdd",
    # საკვები, სასმელი, წამლები/ვიტამინები (Gated)
    "cereal", "snack", "candy", "chocolate", "soda", "coffee", "tea ", "chips", "cookies",
    "cracker", "oatmeal", "protein", "shake", "energy drink", "grocery", "mustard", "sauce",
    "ketchup", "mayo", "soup", "pasta", "rice", "nuts", "almond", "peanut", "jerky", "gum ",
    "vitamin", "supplement", "gummies", "probiotic", "melatonin", "medicine", "toothpaste",
    # Bulky / მძიმე / დიდგაბარიტიანი
    "toaster", "air fryer", "microwave", "refrigerator", "fridge", "freezer", "washer", "dryer",
    "dishwasher", "mattress", "sofa", "couch", "chair", "desk", "table", "bookshelf", "cabinet",
    "dresser", "bed frame", "patio", "grill", "griddle", "lawn mower", "snow blower", "generator",
    "pressure washer", "chainsaw", "leaf blower", "shop vac", "ladder", "wheelbarrow", "shelving",
    "blow mold", "inflatable", "tree ", "tv ", "television", "treadmill", "bike", "bicycle",
    "scooter", "stroller", "car seat", "litter-robot", "cat litter", "dog food", "cat food",
    # სეზონური / საშობაო ნაშთები და In-Store / YMMV ხაფანგები
    "christmas", "xmas", "ornament", "wreath", "holiday", "santa", "grinch", "advent",
    "stocking", "halloween", "easter", "valentine", "thanksgiving",
    "select stores", "select walmart", "select target", "in-store", "in store", "b&m",
    "brick and mortar", "pickup only", "local pickup", "ymmv", "gift card", "e-gift",
    "membership", "subscription", "free trial", "rebate", "trade-in"
]

# 2. მაღაზიების საკუთარი ექსკლუზიური (House/Store) და მკაცრი Gated/IP Private Label ბრენდების ბლოკი
BLOCKED_BRANDS = [
    # Best Buy
    "insignia", "rocketfish", "modal", "dynex", "platinum", "bella pro",
    # Walmart
    "mainstays", "great value", "equate", "onn.", "onn ", "ozark trail", "hyper tough",
    "hart ", "pen+gear", "parent's choice", "ol' roy", "special kitty", "time and tru",
    "terra & sky", "wonder nation", "athletic works", "george ", "no boundaries", "scoop ",
    "free assembly", "better homes & gardens", "holiday time", "way to celebrate",
    # Target
    "up & up", "good & gather", "market pantry", "threshold", "room essentials", "hearth & hand",
    "opalhouse", "project 62", "brightroom", "heyday", "cat & jack", "all in motion",
    "a new day", "universal thread", "wild fable", "goodfellow", "dealworthy", "mondo llama",
    "boots & barkley", "favorite day", "everspring", "smartly",
    # Home Depot & Lowe's
    "husky", "hdx", "defiant", "commercial electric", "hampton bay", "glacier bay", "vigoro",
    "ecosmart", "stylewell", "home decorators", "ryobi", "ridgid", "kobalt", "project source",
    "utilitech", "harbor breeze", "allen + roth", "reliabilt", "holiday living", "craftsman",
    # Kohl's, Macy's, Staples, Walgreens/CVS, Petco/PetSmart
    "sonoma", "croft & barrow", "apt. 9", "tek gear", "the big one", "food network",
    "tru red", "nxt technologies", "perk ", "nice!", "cvs health", "kirkland", "member's mark",
    "top paw", "authority", "everyyay", "wholehearted",
    # მკაცრად Gated / IP Complaint ბრენდები ახალ ანგარიშზე
    "milwaukee", "dewalt", "makita", "bosch", "dyson", "shark", "ninja", "keurig", "vitamix",
    "kitchenaid", "cuisinart", "breville", "nespresso", "apple", "sony", "bose", "jbl",
    "beats", "garmin", "gopro", "canon", "nikon", "lego", "funko", "pokemon", "barbie",
    "hot wheels", "disney", "marvel", "star wars", "harry potter", "nike", "adidas", "puma",
    "reebok", "under armour", "new balance", "converse", "vans", "skechers", "levi", "dkny",
    "calvin klein", "tommy hilfiger", "ralph lauren", "michael kors", "coach", "oakley",
    "ray-ban", "yeti", "stanley", "hydro flask", "workpro", "anker", "ugreen", "baseus",
    "ecoflow", "bluetti", "jackery", "peloton", "theragun"
]

# 3. დამწყებისთვის მეგობრული, მსუბუქი საოჯახო/სახარჯი ბრენდები და ტიპები (პრიორიტეტული ქულისთვის)
FRIENDLY_SIGNALS = [
    "3m", "scotch", "command", "post-it", "oxo", "rubbermaid", "pyrex", "corelle", "anchor hocking",
    "ziploc", "glad", "hefty", "swiffer", "febreze", "dawn", "cascade", "finish", "lysol",
    "clorox", "scrub daddy", "mr. clean", "method", "mrs. meyer", "seventh generation", "arm & hammer",
    "oxiclean", "bissell", "brita", "pur ", "zerowater", "filtrete", "rain-x", "meguiar",
    "chemical guys", "armor all", "turtle wax", "wd-40", "gorilla", "loctite", "jb weld",
    "sharpie", "expo", "bic", "pilot", "papermate", "pentel", "elmer", "fiskars", "swingline",
    "avery", "contigo", "coleman", "thermos", "sistema", "locknlock", "chef'n", "farberware",
    "trudeau", "wilton", "nordic ware", "lodge", "t-fal", "calphalon", "conair", "revlon",
    "remington", "oral-b", "philips", "waterpik", "gillette", "schick", "dove", "olay",
    "neutrogena", "aveeno", "cerave", "cetaphil", "eucerin", "nivea", "garnier", "l'oreal",
    "maybelline", "nyx", "sally hansen", "kong", "nylabone", "chuckit", "furminator", "armarkat",
    "filter", "refill", "replacement", "sponge", "pack", "set", "kit", "organizer", "storage",
    "container", "brush", "blade", "tape", "adhesive", "cleaner", "towel", "cloth"
]

ALLOWED_RETAIL_SIGNALS = [
    "walmart", "target", "home depot", "homedepot", "kohl", "lowe", "walgreens",
    "cvs", "staples", "office depot", "macy", "ace hardware", "ulta",
    "wayfair", "chewy", "petco", "petsmart", "menards", "tractor supply"
]


def calc_fba_metrics(buy_price, est_amz_price, base_fba=4.45):
    fba_eff = base_fba * 1.035  # 2026 +3.5% FBA surcharge
    referral = est_amz_price * 0.15
    landed = buy_price + PREP_COST + UPS_COST
    net_profit = est_amz_price - referral - fba_eff - landed
    roi = (net_profit / landed) * 100 if landed > 0 else 0
    safe_qty = min(15, max(1, int(MAX_BUDGET_PER_ITEM // buy_price))) if buy_price > 0 else 1
    return round(net_profit, 2), round(roi, 1), safe_qty


def check_blocks(text_low):
    for kw in BLOCKED_KEYWORDS:
        if kw in text_low:
            return True, kw
    for br in BLOCKED_BRANDS:
        if br in text_low:
            return True, br
    # ზომის/გაბარიტის შემოწმება: >= 16 დუიმიანი (16", 20in, 24-inch) ან მძიმე (>= 5 lb) ყუთების ბლოკი
    inch_matches = re.findall(r'\b([1-9][0-9])\s*(?:in\b|inch|inches|")', text_low)
    for m in inch_matches:
        if int(m) >= 16:
            return True, f"{m}in-bulky"
    lb_matches = re.findall(r'\b([1-9][0-9]?)\s*(?:lb|lbs|pound|pounds)\b', text_low)
    for m in lb_matches:
        if int(m) >= 5:
            return True, f"{m}lb-heavy"
    return False, ""


def extract_price(text):
    matches = re.findall(r"\$([0-9]+(?:\.[0-9]{1,2})?)", text)
    prices = [float(m) for m in matches if 3.50 <= float(m) <= MAX_BUY_PRICE]
    return min(prices) if prices else None


def make_clean_amz_query(title):
    t = re.sub(r"\$[0-9]+(?:\.[0-9]{1,2})?.*", "", title)
    t = re.sub(r"(?i)\b(walmart|target|home depot|homedepot|lowe's|lowes|kohl's|kohls|walgreens|cvs|staples|macy's|ulta|chewy|free shipping|free s&h|clearance|sale|deal|off|w/|with coupon|select|various)\b", " ", t)
    t = re.sub(r"[^A-Za-z0-9\-\s]", " ", t)
    words = [w for w in t.split() if len(w) > 1][:8]
    return " ".join(words) if words else title[:40]


def score_candidate(title_low, roi):
    score = roi
    for sig in FRIENDLY_SIGNALS:
        if sig in title_low:
            score += 25
    if any(k in title_low for k in ["pack", "count", "pk", "set", "refill", "filter"]):
        score += 15
    return score


def query_keepa_live(search_term):
    """როცა ქეთოს ანგარიშის გახსნის შემდეგ KEEPA_API_KEY ჩაირთვება, ამოწმებს ნამდვილ Amazon ფასს და Amazon.com-ის არყოფნას"""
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
            # Keepa index 0 = Amazon price, index 1 = New 3rd-party, index 18 = Buy Box
            amz_direct = current[0] if len(current) > 0 else -1
            new_3p = current[1] if len(current) > 1 else -1
            buy_box = current[18] if len(current) > 18 else -1
            if amz_direct and amz_direct > 0:
                continue  # Amazon.com თავად ზის ლისტინგზე -> გამოვტოვოთ
            real_cents = buy_box if (buy_box and buy_box > 0) else new_3p
            if real_cents and real_cents >= int(MIN_AMZ_PRICE * 100):
                return {"asin": asin, "amz_price": round(real_cents / 100.0, 2)}
    except Exception as e:
        print(f"Keepa lookup note: {e}")
    return None


def build_feed_urls():
    sd = "https://" + "slickdeals.net/newsearch.php?"
    dn = "https://" + "www.dealnews.com/"
    rd = "https://" + "www.reddit.com/"
    return [
        sd + "mode=frontpage&searcharea=deals&searchin=first&rss=1",
        sd + "mode=popdeals&searcharea=deals&searchin=first&rss=1",
        sd + "q=walmart+clearance&searcharea=deals&searchin=first&rss=1",
        sd + "q=target+clearance&searcharea=deals&searchin=first&rss=1",
        sd + "q=walgreens+OR+cvs+OR+staples&searcharea=deals&searchin=first&rss=1",
        sd + "q=filter+OR+refill+OR+sponge+OR+pack&searcharea=deals&searchin=first&rss=1",
        sd + "q=oxo+OR+rubbermaid+OR+3m+OR+scotch+OR+bissell+OR+brita&searcharea=deals&searchin=first&rss=1",
        sd + "q=kitchen+OR+household+OR+cleaning+OR+pet&searcharea=deals&searchin=first&rss=1",
        dn + "c196/Home-Garden/?rss=1",
        rd + "r/deals/.rss"
    ]


def fetch_rss_deals():
    candidates = []
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

    for url in build_feed_urls():
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=15) as resp:
                xml_data = resp.read()
            root = ET.fromstring(xml_data)
            items = root.findall(".//item") + root.findall(".//{http://www.w3.org/2005/Atom}entry")
            for item in items:
                title_el = item.find("title")
                if title_el is None:
                    title_el = item.find("{http://www.w3.org/2005/Atom}title")
                link_el = item.find("link")
                if link_el is None:
                    link_el = item.find("{http://www.w3.org/2005/Atom}link")
                desc_el = item.find("description")

                title = title_el.text.strip() if (title_el is not None and title_el.text) else ""
                desc = desc_el.text.strip() if (desc_el is not None and desc_el.text) else ""
                link = ""
                if link_el is not None:
                    link = link_el.text.strip() if link_el.text else link_el.attrib.get("href", "")

                if not title:
                    continue

                combined_low = (title + " " + desc[:350]).lower()
                blocked, _ = check_blocks(combined_low)
                if blocked:
                    continue

                if not any(store in combined_low for store in ALLOWED_RETAIL_SIGNALS):
                    continue

                buy_price = extract_price(title)
                if buy_price is None:
                    continue

                clean_q = make_clean_amz_query(title)
                amz_search_url = "https://www.amazon.com/s?k=" + urllib.parse.quote_plus(clean_q)

                # თუ Keepa ჩართულია — ამოწმებს ნამდვილ Amazon ფასს; თუ არა — ითვლის ზუსტ სამიზნე ზღვარს (მინ. 18% ROI და $4 მოგება)
                live_data = query_keepa_live(clean_q) if KEEPA_KEY else None
                if KEEPA_KEY and not live_data:
                    continue

                if live_data:
                    amz_price = live_data["amz_price"]
                    asin = live_data["asin"]
                    amz_search_url = f"https://www.amazon.com/dp/{asin}"
                else:
                    landed = buy_price + PREP_COST + UPS_COST
                    req_profit = max(MIN_NET_PROFIT, round(landed * (MIN_ROI / 100.0), 2))
                    amz_price = max(MIN_AMZ_PRICE, round((landed + 4.61 + req_profit) / 0.85, 2))
                    asin = "CHECK"

                net, roi, qty = calc_fba_metrics(buy_price, amz_price)
                if net < MIN_NET_PROFIT or roi < MIN_ROI:
                    continue

                prio = score_candidate(title.lower(), roi)
                candidates.append({
                    "title": title[:90],
                    "asin": asin,
                    "buy": buy_price,
                    "target_amz": amz_price,
                    "net": net,
                    "roi": roi,
                    "qty": qty,
                    "link": link,
                    "amz_url": amz_search_url,
                    "score": prio
                })
        except Exception as e:
            print(f"Feed warning: {e}")

    candidates.sort(key=lambda x: x["score"], reverse=True)

    seen = set()
    unique = []
    for c in candidates:
        clean_key = re.sub(r"[^a-z0-9]", "", c["title"].lower())[:32]
        if clean_key not in seen:
            seen.add(clean_key)
            unique.append(c)
    return unique[:10]


def save_csv_for_desktop_app(deals):
    with open("daily_deals.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["title", "asin", "buy", "amz", "fba", "sales", "amzSeller"])
        for i, d in enumerate(deals, 1):
            asin_val = d["asin"] if d["asin"] != "CHECK" else f"CHECK-{i}"
            writer.writerow([d["title"], asin_val, d["buy"], d["target_amz"], 4.45, 200, "false"])


def send_telegram_report(deals):
    mode_label = "🟢 Keepa API Live" if KEEPA_KEY else "🟡 Smart Pre-Launch v3 (10 არხი + Brand/ROI ფილტრი)"
    price_col_label = "Amz ფასი" if KEEPA_KEY else "საჭირო Amz"
    lines = [
        "🌅 <b>AMZ დილის ავტო-სკანერი v3 Pro</b>",
        f"რეჟიმი: {mode_label}",
        f"მკაცრი ზღვარი: შესყიდვა &lt;= ${MAX_BUY_PRICE:.0f} | Amz &gt;= ${MIN_AMZ_PRICE:.0f} | მოგება &gt;= ${MIN_NET_PROFIT:.0f} | ROI &gt;= {MIN_ROI:.0f}%",
        "🛡️ გაფილტრულია: 160+ დახურული/მაღაზიის ბრენდი, Hazmat, Bulky (&gt;=16\"), სეზონური &amp; In-Store",
        "──────────────────"
    ]

    if not deals:
        lines.append("დღეს ყველა საეჭვო/დახურული პოზიცია დაიბლოკა — ახალი სუფთა კანდიდატი ამ საათში არ დევს.")
    else:
        for idx, d in enumerate(deals, 1):
            safe_title = d["title"].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            safe_link = d["link"].replace("&", "&amp;")
            safe_amz = d["amz_url"].replace("&", "&amp;")
            lines.append(
                f"<b>{idx}. {safe_title}</b>\n"
                f"🛒 შესყიდვა: <code>${d['buy']:.2f}</code> | 🎯 {price_col_label}: <code>${d['target_amz']:.2f}+</code>\n"
                f"💵 მოგება: <code>${d['net']:.2f}</code> (<code>{d['roi']}%</code> ROI) | 📦 სატესტო: <code>{d['qty']} ც</code>\n"
                f"🔗 <a href=\"{safe_link}\">მაღაზიის აქცია</a>  |  🔎 <a href=\"{safe_amz}\">Amazon-ზე შემოწმება</a>\n"
            )

    lines.append("✅ <i>დააჭირე „Amazon-ზე შემოწმებას“ — სუფთა საძიებო ბმული პირდაპირ მოდელზე გადაგიყვანს.</i>")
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
    found_deals = fetch_rss_deals()
    print(f"Found {len(found_deals)} v3 deals")
    save_csv_for_desktop_app(found_deals)
    if BOT_TOKEN and CHAT_ID:
        send_telegram_report(found_deals)
    else:
        print("Missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID")
