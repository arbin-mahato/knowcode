import redis
from rq import Queue

from app.core.config import settings

# Redis connection
redis_client = redis.from_url(settings.REDIS_URL, decode_responses=False)

# Dedicated Queues for KnowCode tasks
default_queue = Queue("default", connection=redis_client)
indexing_queue = Queue("indexing", connection=redis_client)
investigation_queue = Queue("investigation", connection=redis_client)


def check_redis_health() -> dict[str, str | bool]:
    """Check Redis connectivity."""
    try:
        ping = redis_client.ping()
        return {"status": "healthy" if ping else "unhealthy", "connected": bool(ping)}
    except Exception as e:  # noqa: BLE001
        return {"status": "unhealthy", "error": str(e), "connected": False}
