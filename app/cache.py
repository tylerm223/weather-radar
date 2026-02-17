import hashlib
import json
import os
import time
from pathlib import Path


class FileCache:
    def __init__(self, cache_dir: str = "cache"):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _key_path(self, key: str) -> Path:
        hashed = hashlib.sha256(key.encode()).hexdigest()[:16]
        safe_key = "".join(c if c.isalnum() or c in "-_" else "_" for c in key)[:80]
        return self.cache_dir / f"{safe_key}_{hashed}"

    async def get(self, key: str) -> bytes | None:
        meta_path = self._key_path(key).with_suffix(".meta")
        data_path = self._key_path(key).with_suffix(".data")
        if not meta_path.exists() or not data_path.exists():
            return None
        with open(meta_path) as f:
            meta = json.load(f)
        if time.time() > meta["expires"]:
            meta_path.unlink(missing_ok=True)
            data_path.unlink(missing_ok=True)
            return None
        with open(data_path, "rb") as f:
            return f.read()

    async def set(self, key: str, data: bytes, ttl: int) -> None:
        meta_path = self._key_path(key).with_suffix(".meta")
        data_path = self._key_path(key).with_suffix(".data")
        meta = {"key": key, "expires": time.time() + ttl, "created": time.time()}
        with open(meta_path, "w") as f:
            json.dump(meta, f)
        with open(data_path, "wb") as f:
            f.write(data)

    async def get_json(self, key: str) -> dict | None:
        data = await self.get(key)
        if data is None:
            return None
        return json.loads(data)

    async def set_json(self, key: str, data: dict, ttl: int) -> None:
        await self.set(key, json.dumps(data).encode(), ttl)

    async def cleanup(self) -> int:
        removed = 0
        for meta_path in self.cache_dir.glob("*.meta"):
            try:
                with open(meta_path) as f:
                    meta = json.load(f)
                if time.time() > meta["expires"]:
                    meta_path.unlink(missing_ok=True)
                    meta_path.with_suffix(".data").unlink(missing_ok=True)
                    removed += 1
            except (json.JSONDecodeError, KeyError):
                meta_path.unlink(missing_ok=True)
                removed += 1
        return removed
