import os
import asyncio
import logging
from telegram import Bot, InputMediaPhoto
from telegram.constants import ParseMode
from scrapers import scrape_all
from database import is_seen, mark_seen
from image_gen import create_offer_image

logger = logging.getLogger(__name__)

BOT_TOKEN = os.getenv('BOT_TOKEN')
CHANNEL_ID = os.getenv('CHANNEL_ID', '@AIOffersDaily')

CATEGORY_LABELS = {
    "Chat": "🤖 AI Chatbot",
    "Code": "💻 AI Coding Tool",
    "Image": "🎨 AI Image Generator",
    "Music": "🎵 AI Music Generator",
    "Video": "🎬 AI Video Generator",
    "Voice": "🎙️ AI Voice Tool",
}

def build_caption(brand: dict, offers: list) -> str:
    """Build English post caption."""
    category_label = CATEGORY_LABELS.get(brand['category'], brand['category'])
    lines = []

    # Header
    lines.append(f"🔥 *{brand['name']} — New Offer Alert!*")
    lines.append(f"_{category_label}_")
    lines.append("")

    # Offers with description + link
    for offer in offers:
        title = offer['title']
        url = offer['url']
        lines.append(f"• *{title}*")
        lines.append(f"  👉 [Claim Offer]({url})")
        lines.append("")

    # Footer
    lines.append("─" * 30)
    lines.append(f"📢 Follow us: @AIOffersDaily")
    lines.append("🔔 Turn on notifications to never miss a deal!")

    return "\n".join(lines)

async def send_new_offers():
    if not BOT_TOKEN:
        logger.error("BOT_TOKEN not set!")
        return

    bot = Bot(token=BOT_TOKEN)
    results = scrape_all()

    new_count = 0
    for brand, offers in results:
        # Filter only new offers
        new_offers = [o for o in offers if not is_seen(o['url'])]
        if not new_offers:
            continue

        try:
            # Generate image
            image_bytes = create_offer_image(brand, new_offers)

            # Build caption
            caption = build_caption(brand, new_offers[:3])

            # Send photo with caption
            await bot.send_photo(
                chat_id=CHANNEL_ID,
                photo=image_bytes,
                caption=caption,
                parse_mode=ParseMode.MARKDOWN,
            )

            # Mark all as seen
            for offer in new_offers:
                mark_seen(brand['name'], offer['url'], offer['title'])
                new_count += 1

            logger.info(f"✅ Posted {len(new_offers)} offer(s) for {brand['name']}")
            await asyncio.sleep(3)  # avoid Telegram flood limits

        except Exception as e:
            logger.error(f"❌ Failed to post for {brand['name']}: {e}")

    logger.info(f"✅ Cycle complete — {new_count} new offers posted.")
