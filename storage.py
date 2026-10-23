import json
import os
import threading
from typing import Any, Callable, Dict, List, Optional


class JSONStorage:
    """
    Thread-safe, atomic JSON storage engine for local file persistence.
    Operates strictly within the db/ directory.
    """
    _instance = None
    _lock = threading.RLock()

    def __init__(self, db_dir: Optional[str] = None):
        if db_dir is None:
            base_dir = os.path.dirname(os.path.abspath(__file__))
            self.db_dir = os.path.join(base_dir, "db")
        else:
            self.db_dir = db_dir

        os.makedirs(self.db_dir, exist_ok=True)
        self._file_locks: Dict[str, threading.RLock] = {}

    def _get_file_lock(self, collection_name: str) -> threading.RLock:
        with self._lock:
            if collection_name not in self._file_locks:
                self._file_locks[collection_name] = threading.RLock()
            return self._file_locks[collection_name]

    def _get_file_path(self, collection_name: str) -> str:
        return os.path.join(self.db_dir, f"{collection_name}.json")

    def load_all(self, collection_name: str) -> Dict[str, Dict[str, Any]]:
        """
        Loads all items for a given collection as a dict mapping id -> item.
        """
        lock = self._get_file_lock(collection_name)
        with lock:
            file_path = self._get_file_path(collection_name)
            if not os.path.exists(file_path):
                return {}
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    content = f.read().strip()
                    if not content:
                        return {}
                    data = json.loads(content)
                    if isinstance(data, dict):
                        return data
                    elif isinstance(data, list):
                        # Convert list format to dict by id if needed
                        return {item["id"]: item for item in data if isinstance(item, dict) and "id" in item}
                    return {}
            except (json.JSONDecodeError, OSError):
                return {}

    def save_all(self, collection_name: str, data: Dict[str, Dict[str, Any]]) -> None:
        """
        Atomically saves all items for a given collection using a temporary file.
        """
        lock = self._get_file_lock(collection_name)
        with lock:
            file_path = self._get_file_path(collection_name)
            temp_path = f"{file_path}.tmp"
            with open(temp_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temp_path, file_path)

    def get(self, collection_name: str, item_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieves a single item by ID.
        """
        data = self.load_all(collection_name)
        return data.get(str(item_id))

    def save(self, collection_name: str, item: Dict[str, Any]) -> None:
        """
        Upserts an item by its ID.
        """
        item_id = str(item.get("id"))
        lock = self._get_file_lock(collection_name)
        with lock:
            data = self.load_all(collection_name)
            data[item_id] = item
            self.save_all(collection_name, data)

    def delete(self, collection_name: str, item_id: str) -> bool:
        """
        Deletes an item by ID.
        """
        item_id = str(item_id)
        lock = self._get_file_lock(collection_name)
        with lock:
            data = self.load_all(collection_name)
            if item_id in data:
                del data[item_id]
                self.save_all(collection_name, data)
                return True
            return False

    def find_one(self, collection_name: str, predicate: Callable[[Dict[str, Any]], bool]) -> Optional[Dict[str, Any]]:
        """
        Finds the first item satisfying the predicate.
        """
        data = self.load_all(collection_name)
        for item in data.values():
            if predicate(item):
                return item
        return None

    def find_all(self, collection_name: str, predicate: Optional[Callable[[Dict[str, Any]], bool]] = None) -> List[Dict[str, Any]]:
        """
        Finds all items satisfying the predicate (or all if predicate is None).
        """
        data = self.load_all(collection_name)
        if predicate is None:
            return list(data.values())
        return [item for item in data.values() if predicate(item)]

    def clear(self, collection_name: Optional[str] = None) -> None:
        """
        Clears a specific collection or all collections.
        """
        with self._lock:
            if collection_name:
                lock = self._get_file_lock(collection_name)
                with lock:
                    file_path = self._get_file_path(collection_name)
                    if os.path.exists(file_path):
                        os.remove(file_path)
            else:
                for f in os.listdir(self.db_dir):
                    if f.endswith(".json") or f.endswith(".tmp"):
                        try:
                            os.remove(os.path.join(self.db_dir, f))
                        except OSError:
                            pass


# Global default storage singleton
default_storage = JSONStorage()
