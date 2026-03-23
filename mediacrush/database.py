try:
    import redis
except ImportError:
    redis = None

from .config import _cfg, _cfgi
from .local_redis import LocalRedis

PREFIX = "mediacrush."
if redis is not None:
    try:
        r = redis.StrictRedis(
            _cfg("redis-ip"),
            _cfgi("redis-port"),
            decode_responses=True,
        )
        r.ping()
    except Exception:
        r = LocalRedis()
else:
    r = LocalRedis()

_k = lambda x: PREFIX + x
