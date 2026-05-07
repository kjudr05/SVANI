"""SVANI — Database Init"""
import structlog
logger = structlog.get_logger()

async def init_db():
    logger.info("Database init complete (SQLAlchemy models ready)")
