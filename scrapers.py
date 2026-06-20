import requests
from bs4 import BeautifulSoup
import re
import logging
from brands import AI_BRANDS

logger = logging.getLogger(__name__)

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36',
    'Accept-Language': 'en-US,en;q=0.9',
}

# Patterns that indicate a REAL offer
OFFER_PATTERNS = [
    r'\d+%\s*off',           # 20% off
    r'\$\d+\s*off',          # $10 off
    r'free\s+trial',         # free trial
    r'free\s+plan',          # free plan
    r'try\s+free',           # try free
    r'get\s+\d+%\s*off',     # get 20% off
    r'save\s+\d+%',          # save 20%
    r'promo\s*code',         # promo code
    r'coupon',               # coupon
    r'limited\s+time',       # limited time
    r'special\s+offer',      # special offer
    r'exclusive\s+deal',     # exclusive deal
    r'discount',             # discount
    r'first\s+month\s+free', # first month free
    r'\d+\s+days?\s+free',   # 30 days free
    r'no\s+credit\s+card',   # no credit card
    r'free\s+forever',       # free forever
    r'launch\s+offer',       # launch offer
    r'early\s+access',       # early access
]

# Patterns to EXCLUDE (noise / support articles / docs)
EXCLUDE_PATTERNS = [
    r'support\.', r'help\.', r'docs\.', r'status\.',
    r'/articles/', r'/faq', r'/help/', r'/support/',
    r'privacy', r'terms', r'cookie', r'sign.?in',
    r'login', r'signup', r'changelog', r'release',
    r'blog', r'careers', r'about', r'contact',
    r'twitter\.com', r'facebook\.com', r'linkedin\.com',
    r'youtube\.com', r'github\.com/(?!features)',
    r'#', r'javascript:',
]

def is_real_offer(text: str) -> bool:
    """Check if text contains real offer signals."""
    text_lower = text.lower()
    return any(re.search(p, text_lower) for p in OFFER_PATTERNS)

def is_excluded_url(url: str) -> bool:
    """Check if URL should be excluded."""
    url_lower = url.lower()
    return any(re.search(p, url_lower) for p in EXCLUDE_PATTERNS)

def safe_get(url, timeout=15):
    try:
        r = requests.get(url, headers=HEADERS, timeout=timeout)
        r.raise_for_status()
        return r
    except Exception as e:
        logger.warning(f"Failed to fetch {url}: {e}")
        return None

def extract_offer_summary(text: str) -> str:
    """Extract a clean short summary from offer text."""
    text = re.sub(r'\s+', ' ', text).strip()
    if len(text) > 80:
        text = text[:77] + "..."
    return text

def scrape_ai(brand: dict) -> list:
    """Scrape a single AI brand for real offers."""
    offers = []
    urls_to_check = list(set([brand['pricing_url'], brand['url']]))

    for url in urls_to_check:
        r = safe_get(url)
        if not r:
            continue

        soup = BeautifulSoup(r.text, 'html.parser')

        # Strategy 1: find links with offer text
        for a in soup.find_all('a', href=True):
            text = a.get_text(strip=True)
            href = a['href']

            if not text or len(text) < 5:
                continue

            # Make absolute URL
            if href.startswith('/'):
                from urllib.parse import urlparse
                parsed = urlparse(url)
                href = f"{parsed.scheme}://{parsed.netloc}{href}"
            elif not href.startswith('http'):
                continue

            if is_excluded_url(href):
                continue

            # Check if the link text or surrounding text has real offer signals
            parent_text = a.parent.get_text(strip=True) if a.parent else text
            combined = f"{text} {parent_text}"

            if is_real_offer(combined):
                summary = extract_offer_summary(text)
                if summary and {'url': href} not in [{'url': o['url']} for o in offers]:
                    offers.append({
                        'title': summary,
                        'url': href,
                        'source_text': combined[:200],
                    })

        # Strategy 2: look for banner/hero sections with offer text
        for section in soup.find_all(['section', 'div', 'header', 'banner'], limit=20):
            section_text = section.get_text(separator=' ', strip=True)
            if is_real_offer(section_text) and len(section_text) > 20:
                # Find any link inside this section
                links = section.find_all('a', href=True)
                for a in links[:3]:
                    href = a['href']
                    if href.startswith('/'):
                        from urllib.parse import urlparse
                        parsed = urlparse(url)
                        href = f"{parsed.scheme}://{parsed.netloc}{href}"
                    elif not href.startswith('http'):
                        continue
                    if is_excluded_url(href):
                        continue
                    summary = extract_offer_summary(section_text[:80])
                    if {'url': href} not in [{'url': o['url']} for o in offers]:
                        offers.append({
                            'title': summary,
                            'url': href,
                            'source_text': section_text[:200],
                        })
                        break

    # Deduplicate
    seen_urls = set()
    unique = []
    for o in offers:
        if o['url'] not in seen_urls:
            seen_urls.add(o['url'])
            unique.append(o)

    return unique[:5]  # max 5 per AI


def scrape_all():
    """Scrape all AI brands and return results."""
    results = []
    for brand in AI_BRANDS:
        try:
            offers = scrape_ai(brand)
            if offers:
                results.append((brand, offers))
                logger.info(f"✅ {brand['name']}: {len(offers)} real offer(s)")
            else:
                logger.info(f"⭕ {brand['name']}: no offers found")
        except Exception as e:
            logger.error(f"❌ {brand['name']}: {e}")
    return results
