import requests
from bs4 import BeautifulSoup
import logging
import json
import os
import base64

logger = logging.getLogger(__name__)

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36',
    'Accept-Language': 'en-US,en;q=0.9',
}

# ── Nara API config ───────────────────────────────────────────────────────────
NARA_API_KEY = os.getenv('NARA_API_KEY', 'sk-nry-HC6eTifWrwC9d-AV0ZNECPQ25QP_agNhOO4xgfjkKCE')
NARA_BASE_URL = 'https://router.bynara.id/v1/chat/completions'
MODEL_TEXT   = 'mistral-large'
MODEL_VISION = 'mistral-medium-3-5'

from brands import AI_BRANDS

# ── Helpers ───────────────────────────────────────────────────────────────────

def safe_get(url, timeout=15):
    try:
        r = requests.get(url, headers=HEADERS, timeout=timeout)
        r.raise_for_status()
        return r
    except Exception as e:
        logger.warning(f"Failed to fetch {url}: {e}")
        return None

def extract_text(html: str, max_chars=4000) -> str:
    import re
    soup = BeautifulSoup(html, 'html.parser')
    for tag in soup(['script', 'style', 'nav', 'footer', 'head']):
        tag.decompose()
    text = soup.get_text(separator=' ', strip=True)
    text = re.sub(r'\s+', ' ', text)
    return text[:max_chars]

def extract_links(html: str, base_url: str) -> list:
    from urllib.parse import urljoin
    soup = BeautifulSoup(html, 'html.parser')
    links = []
    for a in soup.find_all('a', href=True):
        text = a.get_text(strip=True)
        href = a['href']
        if not href.startswith('http'):
            href = urljoin(base_url, href)
        if text and len(text) > 3:
            links.append({'text': text, 'url': href})
    return links[:50]

def screenshot_url(url: str) -> str | None:
    """Get base64 screenshot using a free screenshot API."""
    try:
        api = f"https://api.screenshotone.com/take?url={url}&viewport_width=1280&viewport_height=800&format=jpg&image_quality=60&access_key=free"
        r = requests.get(api, timeout=20)
        if r.status_code == 200 and 'image' in r.headers.get('content-type', ''):
            return base64.b64encode(r.content).decode('utf-8')
    except Exception as e:
        logger.warning(f"Screenshot failed for {url}: {e}")
    return None

# ── Nara API calls ────────────────────────────────────────────────────────────

OFFER_SYSTEM = """You are an AI deals analyst. Find REAL offers only.
REAL offers: percentage discounts, free trials, free plans, promo codes, limited time deals, credit bonuses, launch prices.
NOT offers: regular signup, docs, support, login, blog, social media links.
Respond ONLY with valid JSON array. No explanation, no markdown."""

OFFER_PROMPT = """Analyze this content from {name}'s website and find real offers.

PAGE TEXT:
{text}

LINKS:
{links}

Return JSON array only:
[{{"title": "short offer description max 60 chars", "url": "https://direct-link-to-offer"}}]
If no real offers: []"""

def call_nara_text(ai_name: str, page_text: str, links: list) -> list:
    """Use mistral-large for text analysis."""
    links_str = '\n'.join([f"- {l['text']}: {l['url']}" for l in links[:30]])
    prompt = OFFER_PROMPT.format(name=ai_name, text=page_text, links=links_str)

    try:
        resp = requests.post(
            NARA_BASE_URL,
            headers={
                'Authorization': f'Bearer {NARA_API_KEY}',
                'Content-Type': 'application/json',
            },
            json={
                'model': MODEL_TEXT,
                'messages': [
                    {'role': 'system', 'content': OFFER_SYSTEM},
                    {'role': 'user', 'content': prompt}
                ],
                'max_tokens': 500,
                'temperature': 0.1,
            },
            timeout=30
        )

        if resp.status_code == 200:
            content = resp.json()['choices'][0]['message']['content'].strip()
            import re
            content = re.sub(r'```json|```', '', content).strip()
            offers = json.loads(content)
            if isinstance(offers, list):
                return [o for o in offers if isinstance(o, dict) and 'title' in o and 'url' in o and o['url'].startswith('http')][:5]
        else:
            logger.warning(f"Nara text error {resp.status_code}: {resp.text[:100]}")

    except Exception as e:
        logger.error(f"Nara text API failed for {ai_name}: {e}")

    return []

def call_nara_vision(ai_name: str, screenshot_b64: str, page_url: str) -> list:
    """Use mistral-medium-3-5 Vision for screenshot analysis."""
    prompt = f"""Look at this screenshot of {ai_name}'s website ({page_url}).
Find any REAL offers: discounts, free trials, promo codes, limited deals.
Return JSON array only:
[{{"title": "short offer description", "url": "direct link if visible, otherwise {page_url}"}}]
If no offers visible: []"""

    try:
        resp = requests.post(
            NARA_BASE_URL,
            headers={
                'Authorization': f'Bearer {NARA_API_KEY}',
                'Content-Type': 'application/json',
            },
            json={
                'model': MODEL_VISION,
                'messages': [
                    {'role': 'user', 'content': [
                        {'type': 'text', 'text': prompt},
                        {'type': 'image_url', 'image_url': {'url': f'data:image/jpeg;base64,{screenshot_b64}'}}
                    ]}
                ],
                'max_tokens': 400,
                'temperature': 0.1,
            },
            timeout=40
        )

        if resp.status_code == 200:
            content = resp.json()['choices'][0]['message']['content'].strip()
            import re
            content = re.sub(r'```json|```', '', content).strip()
            offers = json.loads(content)
            if isinstance(offers, list):
                return [o for o in offers if isinstance(o, dict) and 'title' in o and 'url' in o][:5]
        else:
            logger.warning(f"Nara vision error {resp.status_code}: {resp.text[:100]}")

    except Exception as e:
        logger.error(f"Nara vision API failed for {ai_name}: {e}")

    return []

# ── Main scraper ──────────────────────────────────────────────────────────────

def scrape_ai(brand: dict) -> list:
    """Scrape using text + vision analysis."""
    urls = list(set([brand['pricing_url'], brand['url']]))
    all_offers = []
    seen_urls = set()

    for url in urls:
        r = safe_get(url)
        if not r:
            continue

        # Strategy 1: mistral-large on text
        page_text = extract_text(r.text)
        links = extract_links(r.text, url)
        text_offers = call_nara_text(brand['name'], page_text, links)
        logger.info(f"  📝 Text analysis ({brand['name']}): {len(text_offers)} offers")

        for o in text_offers:
            if o['url'] not in seen_urls:
                seen_urls.add(o['url'])
                all_offers.append(o)

        # Strategy 2: mistral-medium-3-5 Vision on screenshot
        screenshot = screenshot_url(url)
        if screenshot:
            vision_offers = call_nara_vision(brand['name'], screenshot, url)
            logger.info(f"  👁️ Vision analysis ({brand['name']}): {len(vision_offers)} offers")
            for o in vision_offers:
                if o['url'] not in seen_urls:
                    seen_urls.add(o['url'])
                    all_offers.append(o)
        else:
            logger.info(f"  👁️ Screenshot unavailable for {url}")

    return all_offers[:5]

def scrape_all():
    results = []
    for brand in AI_BRANDS:
        try:
            offers = scrape_ai(brand)
            if offers:
                results.append((brand, offers))
                logger.info(f"✅ {brand['name']}: {len(offers)} real offer(s)")
            else:
                logger.info(f"⭕ {brand['name']}: no offers")
        except Exception as e:
            logger.error(f"❌ {brand['name']}: {e}")
    return results
