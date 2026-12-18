"""A separate-chaining hash map backed by linked-list buckets."""

from typing import Generic, List, Optional, Tuple, TypeVar

from .linked_list import DoublyLinkedList, Node


V = TypeVar("V")


class HashMap(Generic[V]):
    """String-keyed hash map that resizes above a 0.75 load factor."""

    def __init__(self, capacity: int = 8) -> None:
        if capacity < 1:
            raise ValueError("capacity must be positive")
        self._buckets: List[DoublyLinkedList[Tuple[str, V]]] = [
            DoublyLinkedList() for _ in range(capacity)
        ]
        self._size = 0

    @staticmethod
    def _hash(key: str) -> int:
        """Hash a string with a 32-bit DJB2 variant."""
        value = 5381
        for character in key:
            value = ((value * 33) ^ ord(character)) & 0xFFFFFFFF
        return value

    def _bucket_index(self, key: str) -> int:
        return self._hash(key) % len(self._buckets)

    def _find_node(self, key: str) -> Optional[Node[Tuple[str, V]]]:
        for node in self._buckets[self._bucket_index(key)]._iter_nodes():
            if node.data is not None and node.data[0] == key:
                return node
        return None

    def put(self, key: str, value: V) -> None:
        """Insert or replace a key-value pair."""
        node = self._find_node(key)
        if node is not None:
            node.data = (key, value)
            return

        self._buckets[self._bucket_index(key)].insert_front((key, value))
        self._size += 1
        if self._size / len(self._buckets) > 0.75:
            self._resize()

    def get(self, key: str) -> Optional[V]:
        """Return the value for key, or None when absent."""
        node = self._find_node(key)
        if node is None or node.data is None:
            return None
        return node.data[1]

    def remove(self, key: str) -> Optional[V]:
        """Remove key and return its prior value, or None when absent."""
        node = self._find_node(key)
        if node is None or node.data is None:
            return None
        value = node.data[1]
        self._buckets[self._bucket_index(key)].remove_node(node)
        self._size -= 1
        return value

    def contains(self, key: str) -> bool:
        """Return whether key is present."""
        return self._find_node(key) is not None

    def keys(self) -> List[str]:
        """Return all keys in unspecified order."""
        result: List[str] = []
        for bucket in self._buckets:
            for pair in bucket:
                result.append(pair[0])
        return result

    def size(self) -> int:
        """Return the number of stored key-value pairs."""
        return self._size

    def _resize(self) -> None:
        old_buckets = self._buckets
        self._buckets = [
            DoublyLinkedList() for _ in range(len(old_buckets) * 2)
        ]
        for bucket in old_buckets:
            for key, value in bucket:
                self._buckets[self._bucket_index(key)].insert_front((key, value))

