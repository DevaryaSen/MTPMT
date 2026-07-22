import redis.asyncio as aioredis
from app.core.Config import settings

# single shared Redis client for the whole app
# decode_responses=True means we get strings back not bytes
redis_client = aioredis.from_url(
    settings.REDIS_URL,
    decode_responses=True,
)