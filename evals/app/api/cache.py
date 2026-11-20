"""Every API answer is kept in a JSON file: re-running the evals costs nothing more, and a
versioned cache (.json.gz, public datasets only) lets anyone rebuild a report without a key."""

import gzip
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
            opener = gzip.open if path.endswith(".gz") else open
            with opener(path, "rt", encoding="utf-8") as f:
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
            if self.changes % 200 == 0:
                self._write()

    def _write(self):
        if not self.changes:
            return
        tmp = self.path + ".tmp"
        content = json.dumps(self.data, ensure_ascii=False, sort_keys=True).encode("utf-8")
        with open(tmp, "wb") as f:
            if self.path.endswith(".gz"):
                # No file name nor date in the gzip header: same content, same bytes
                with gzip.GzipFile(filename="", fileobj=f, mode="wb", mtime=0) as gz:
                    gz.write(content)
            else:
                f.write(content)
        os.replace(tmp, self.path)

    def save(self):
        with self.lock:
            self._write()
