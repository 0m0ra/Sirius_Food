import json
import logging
import os
from sqlalchemy import select
from redis.exceptions import RedisError, LockError
from app.models import MenuItem
from app.core.errors import NotFound, Unavailable
from app.core.redis import redis
log = logging.getLogger(__name__)
def serialize(x):
    return {"id": x.id, "name": x.name, "price": str(x.price),
            "category_id": x.category_id, "is_available": x.is_available}
class MenuRepository:
    def __init__(self, db, cache=None):
        self.db, self.cache = db, cache if cache is not None else redis
    def _query(self, category=None):
        q = select(MenuItem).order_by(MenuItem.id)
        if category is not None: q = q.where(MenuItem.category_id == category)
        return [serialize(x) for x in self.db.scalars(q)]
    def get_all(self, category=None):
        if os.getenv("CACHE_ENABLED", "1") == "0": return self._query(category)
        key = "menu:all" if category is None else f"menu:category:{category}"
        try:
            cached = self.cache.get(key)
            if cached is not None: return json.loads(cached)
            # Same lock used by writers: an old reader cannot repopulate after invalidation.
            with self.cache.lock("menu:lock", timeout=30, blocking_timeout=5):
                cached = self.cache.get(key)
                if cached is not None: return json.loads(cached)
                data = self._query(category)
                self.cache.setex(key, 300 if category is None else 600, json.dumps(data))
                return data
        except LockError:
            raise Unavailable("Menu is being refreshed, retry shortly")
        except RedisError:
            log.warning("Redis unavailable; menu read falls back to DB")
            return self._query(category)
    def get(self, item_id):
        x = self.db.get(MenuItem, item_id)
        if x is None: raise NotFound("Menu item not found")
        return serialize(x)
    def save(self, data, item_id=None):
        # Fail closed for menu writes while cache is unreachable: do not leave stale keys.
        try:
            with self.cache.lock("menu:lock", timeout=30, blocking_timeout=5):
                x = self.db.get(MenuItem, item_id) if item_id else MenuItem()
                if x is None: raise NotFound("Menu item not found")
                old_category = x.category_id
                for key, value in data.items(): setattr(x, key, value)
                self.db.add(x)
                self.db.commit()
                keys = ["menu:all", f"menu:category:{x.category_id}"]
                if old_category is not None: keys.append(f"menu:category:{old_category}")
                self.cache.delete(*keys)
                return serialize(x)
        except (RedisError, LockError):
            raise Unavailable("Menu cache unavailable; read back item before retrying write")
