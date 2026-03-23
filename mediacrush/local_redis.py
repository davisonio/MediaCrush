import fnmatch
import threading
import time


class LocalRedis:
    def __init__(self):
        self._strings = {}
        self._hashes = {}
        self._sets = {}
        self._expiry = {}
        self._lock = threading.RLock()

    def _expired(self, key):
        expires_at = self._expiry.get(key)
        if expires_at is None:
            return False
        if expires_at > time.time():
            return False
        self.delete(key)
        return True

    def _has_key(self, key):
        self._expired(key)
        return key in self._strings or key in self._hashes or key in self._sets

    def _all_keys(self):
        keys = set(self._strings) | set(self._hashes) | set(self._sets)
        for key in list(keys):
            self._expired(key)
        return set(self._strings) | set(self._hashes) | set(self._sets)

    def ping(self):
        return True

    def get(self, key):
        with self._lock:
            if self._expired(key):
                return None
            return self._strings.get(key)

    def set(self, key, value):
        with self._lock:
            self._strings[key] = str(value)
            self._expiry.pop(key, None)
            return True

    def setex(self, key, seconds, value):
        with self._lock:
            self._strings[key] = str(value)
            self._expiry[key] = time.time() + int(seconds)
            return True

    def incrby(self, key, amount):
        with self._lock:
            current = int(self.get(key) or 0)
            current += int(amount)
            self._strings[key] = str(current)
            return current

    def exists(self, key):
        with self._lock:
            return self._has_key(key)

    def delete(self, *keys):
        removed = 0
        with self._lock:
            for key in keys:
                existed = False
                for store in (self._strings, self._hashes, self._sets):
                    if key in store:
                        del store[key]
                        existed = True
                if key in self._expiry:
                    del self._expiry[key]
                if existed:
                    removed += 1
        return removed

    def keys(self, pattern):
        with self._lock:
            return sorted(key for key in self._all_keys() if fnmatch.fnmatch(key, pattern))

    def hgetall(self, key):
        with self._lock:
            if self._expired(key):
                return {}
            return dict(self._hashes.get(key, {}))

    def hset(self, key, mapping=None, field=None, value=None):
        with self._lock:
            self._hashes.setdefault(key, {})
            if mapping is not None:
                for map_key, map_value in mapping.items():
                    self._hashes[key][map_key] = str(map_value)
            elif field is not None:
                self._hashes[key][field] = str(value)
            return True

    def hmset(self, key, mapping):
        return self.hset(key, mapping=mapping)

    def hincrby(self, key, field, amount):
        with self._lock:
            self._hashes.setdefault(key, {})
            current = int(self._hashes[key].get(field, 0))
            current += int(amount)
            self._hashes[key][field] = str(current)
            return current

    def sadd(self, key, *values):
        with self._lock:
            self._sets.setdefault(key, set())
            for value in values:
                self._sets[key].add(str(value))
            return len(values)

    def srem(self, key, *values):
        with self._lock:
            bucket = self._sets.get(key, set())
            removed = 0
            for value in values:
                sval = str(value)
                if sval in bucket:
                    bucket.remove(sval)
                    removed += 1
            if not bucket and key in self._sets:
                del self._sets[key]
            return removed

    def sismember(self, key, value):
        with self._lock:
            if self._expired(key):
                return False
            return str(value) in self._sets.get(key, set())

    def smembers(self, key):
        with self._lock:
            if self._expired(key):
                return set()
            return set(self._sets.get(key, set()))
