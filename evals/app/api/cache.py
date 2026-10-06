"""Every API answer is kept in a JSON file: re-running the evals costs nothing more."""

import hashlib
import json
import os
import threading


class Cache:
    def __init__(self, path):
        self.path = path
        self.lock = threading.Lock()
        self.data = {}
        self.changes = 0
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                self.data = json.load(f)

    @staticmethod
    def key(*parts):
        """Same request (model, text, options…) → same key."""
        return hashlib.sha256(json.dumps(parts, sort_keys=True, ensure_ascii=False).encode()).hexdigest()

    def get(self, k):
        with self.lock:
            return self.data.get(k)

    def set(self, k, v):
        with self.lock:
            self.data[k] = v
            self.changes += 1
            if self.changes % 25 == 0:
                self._write()

    def _write(self):
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False)
        os.replace(tmp, self.path)

    def save(self):
        with self.lock:
            self._write()
