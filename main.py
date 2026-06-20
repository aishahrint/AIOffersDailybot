import os
import asyncio
import logging
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from bot import send_new_offers
from database import init_db

logging.basicConfig(
    format='%(asctime)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

async def main():
    init_db()
    logger.info("✅ Database ready")

    scheduler = AsyncIOScheduler()
    scheduler.add_job(send_new_offers, 'interval', hours=6, id='scrape_job')
    scheduler.start()
    logger.info("✅ Scheduler started — checking every 6 hours")

    # Run immediately on startup
    logger.info("🔍 Running first scrape now...")
    await send_new_offers()

    try:
        while True:
            await asyncio.sleep(3600)
    except (KeyboardInterrupt, SystemExit):
        scheduler.shutdown()
        logger.info("Bot stopped.")

if __name__ == '__main__':
    asyncio.run(main())
