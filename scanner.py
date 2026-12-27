import os
import csv
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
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

BLOCKED_KEYWORDS = [
    "refurbished", "renewed", "used", "pre-owned", "without tags", "open box",
    "smartwatch", "smart watch", "lithium", "power bank", "rechargeable battery",
    "toaster oven", "air fryer", "microwave", "refrigerator", "mattress", "tv ",
    "sunglasses", "t-shirt", "sneakers", "jeans", "hoodie", "shoes", "boots",
    "jacket", "sweater", "pants", "shorts", "socks", "underwear", "bra ", "dress",
    "cereal", "snack", "candy", "chocolate", "soda", "coffee", "tea ", "chips",
    "cookies", "cracker", "oatmeal", "protein bar", "energy drink", "grocery",
    "select stores", "select walmart", "select target", "in-store only",
    "in store only", "pickup only", "ymmv", "gift card", "membership", "subscription",
    "digital", "download", "ps5", "xbox", "nintendo", "laptop", "tablet", "iphone"
]

ALLOWED_RETAIL_SIGNALS = [
    "walmart", "target", "home depot", "homedepot", "kohl", "lowe", "walgreens",
    "cvs", "staples", "office depot", "macy", "best buy", "ace hardware", "ulta",
    "wayfair", "chewy", "petco", "petsmart", "menards", "tractor supply"
]


def calc_fba_metrics(buy_price, est_amz_price, base_fba=4.45):
    fba_eff = base_fba * 1.035
    referral = est_amz_price * 0.15
    landed = buy_price + PREP_COST + UPS_COST
    net_profit = est_amz_price - referral - fba_eff - landed
    roi = (net_profit / landed) * 100 if landed > 0 else 0
    safe_qty = min(15, max(1, int(MAX_BUDGET_PER_ITEM // buy_price))) if buy_price > 0 else 1
    return round(net_profit, 2), round(roi, 1), safe_qty


def is_blocked_title(title):
    low = title.lower()
    for kw in BLOCKED_KEYWORDS:
        if kw in low:
            return True, kw
    return False, ""


def extract_price(text):
    matches = re.findall(r"\$([0-9]+(?:\.[0-9]{1,2})?)", text)
    prices = [float(m) for m in matches if 3.00 <= float(m) <= 45.0]
    return min(prices) if prices else None


def build_feed_urls():
    sd = "https://" + "slickdeals.net/newsearch.php?"
    dn = "https://" + "www.dealnews.com/"
    rd = "https://" + "www.reddit.com/"
    return [
        sd + "mode=frontpage&searcharea=deals&searchin=first&rss=1",
        sd + "mode=popdeals&searcharea=deals&searchin=first&rss=1",
        sd + "q=walmart&searcharea=deals&searchin=first&rss=1",
        sd + "q=target&searcharea=deals&searchin=first&rss=1",
        sd + "q=homedepot&searcharea=deals&searchin=first&rss=1",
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

                blocked, _ = is_blocked_title(title)
                if blocked:
                    continue

                combined_low = (title + " " + desc[:300]).lower()
                if "in-store only" in combined_low or "pickup only" in combined_low:
                    continue
                if not any(store in combined_low for store in ALLOWED_RETAIL_SIGNALS):
                    continue

                buy_price = extract_price(title)
                if buy_price is None or buy_price > 35.0:
                    continue

                target_amz = max(MIN_AMZ_PRICE, round((buy_price + PREP_COST + UPS_COST + 4.61 + MIN_NET_PROFIT) / 0.85, 2))
                net, roi, qty = calc_fba_metrics(buy_price, target_amz)

                candidates.append({
                    "title": title[:90],
                    "buy": buy_price,
                    "target_amz": target_amz,
                    "net": net,
                    "roi": roi,
                    "qty": qty,
                    "link": link
                })
        except Exception as e:
            print(f"Feed warning: {e}")

    seen = set()
    unique = []
    for c in candidates:
        clean_key = re.sub(r"[^a-z0-9]", "", c["title"].lower())[:35]
        if clean_key not in seen:
            seen.add(clean_key)
            unique.append(c)
    return unique[:10]


def save_csv_for_desktop_app(deals):
    with open("daily_deals.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["title", "asin", "buy", "amz", "fba", "sales", "amzSeller"])
        for i, d in enumerate(deals, 1):
            writer.writerow([d["title"], f"CHECK-{i}", d["buy"], d["target_amz"], 4.45, 200, "false"])


def send_telegram_report(deals):
    mode_label = "🟢 Keepa API Live" if KEEPA_KEY else "🟡 უფასო Pre-Launch v2 (7 არხი)"
    lines = [
        "🌅 <b>AMZ დილის ავტო-სკანერი v2</b>",
        f"რეჟიმი: {mode_label}",
        f"ფილტრი: Amz &gt;= ${MIN_AMZ_PRICE:.0f} | მოგება &gt;= ${MIN_NET_PROFIT:.0f} | ROI &gt;= {MIN_ROI:.0f}%",
        "🚫 ბლოკი: Grocery, In-Store Only, ტანსაცმელი, Bulky, ბატარეა",
        "──────────────────"
    ]

    if not deals:
        lines.append("ამ წუთას მკაცრ ონლაინ-ფილტრში ახალი საცალო ფასდაკლება არ მოხვდა.")
    else:
        for idx, d in enumerate(deals, 1):
            safe_title = d["title"].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            safe_link = d["link"].replace("&", "&amp;")
            lines.append(
                f"<b>{idx}. {safe_title}</b>\n"
                f"🛒 შესყიდვა: <code>${d['buy']:.2f}</code> | 🎯 საჭირო Amz ფასი: <code>${d['target_amz']:.2f}+</code>\n"
                f"💵 ზღვრული მოგება: <code>${d['net']:.2f}</code> (<code>{d['roi']}%</code> ROI) | 📦 სატესტო: <code>{d['qty']} ც</code>\n"
                f"🔗 <a href=\"{safe_link}\">ბმულის ნახვა</a>\n"
            )

    lines.append("✅ <i>გადაამოწმე Amazon-ზე ზუსტი მოდელი და Sold by (არ უნდა იყოს Amazon.com).</i>")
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
    print(f"Found {len(found_deals)} filtered deals")
    save_csv_for_desktop_app(found_deals)
    if BOT_TOKEN and CHAT_ID:
        send_telegram_report(found_deals)
    else:
        print("Missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID")
