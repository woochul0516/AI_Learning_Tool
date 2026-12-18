"""Mini Redis commands and in-memory cache policies."""

import json
import time
from dataclasses import dataclass
from typing import List, Optional, Tuple

from .hash_map import HashMap
from .linked_list import DoublyLinkedList, Node
from .min_heap import MinHeap


@dataclass
class Entry:
    """A stored string value and its optional monotonic expiry deadline."""

    value: str
    expire_at: Optional[float] = None


class MiniRedis:
    """Execute Redis-like commands using custom maps, lists, and a heap."""

    INTEGER_ERROR = "(error) ERR value is not an integer or out of range"

    def __init__(self) -> None:
        self._entries: HashMap[Entry] = HashMap()
        self._lru: DoublyLinkedList[str] = DoublyLinkedList()
        self._lru_nodes: HashMap[Node[str]] = HashMap()
        self._expiry_heap: MinHeap[Tuple[float, str]] = MinHeap()
        self.used_memory = 0
        self.maxmemory = 0
        self.evicted_keys = 0

    def execute(self, command: str, args: List[str]) -> str:
        """Execute one command and return its Redis-style display result."""
        self._expire_due()
        name = command.upper()
        if name == "SET":
            return self._set(args)
        if name == "GET":
            if len(args) != 1:
                return self._wrong_arity(name)
            entry = self._entries.get(args[0])
            if entry is None:
                return "(nil)"
            self._touch(args[0])
            return json.dumps(entry.value, ensure_ascii=False)
        if name == "DEL":
            if len(args) != 1:
                return self._wrong_arity(name)
            return "(integer) {}".format(1 if self._remove_key(args[0]) else 0)
        if name == "EXISTS":
            if len(args) != 1:
                return self._wrong_arity(name)
            return "(integer) {}".format(1 if self._entries.contains(args[0]) else 0)
        if name == "DBSIZE":
            if args:
                return self._wrong_arity(name)
            return "(integer) {}".format(self._entries.size())
        if name == "KEYS":
            if args:
                return self._wrong_arity(name)
            keys = self._entries.keys()
            if not keys:
                return "(empty array)"
            return "\n".join(
                "{}. {}".format(index, json.dumps(key, ensure_ascii=False))
                for index, key in enumerate(keys, 1)
            )
        if name == "CONFIG":
            return self._config(args)
        if name == "INFO":
            if len(args) != 1:
                return self._wrong_arity(name)
            if args[0].lower() != "memory":
                return "(error) ERR unsupported INFO section"
            return "used_memory:{}\nmaxmemory:{}\nevicted_keys:{}".format(
                self.used_memory, self.maxmemory, self.evicted_keys
            )
        if name == "EXPIRE":
            return self._expire(args)
        if name == "TTL":
            return self._ttl(args)
        return "(error) ERR unknown command '{}'".format(command)

    @staticmethod
    def _wrong_arity(command: str) -> str:
        return "(error) ERR wrong number of arguments for '{}' command".format(
            command
        )

    @staticmethod
    def _parse_integer(value: str) -> Optional[int]:
        if not value:
            return None
        digits = value[1:] if value[0] in "+-" else value
        if not digits or any(character < "0" or character > "9" for character in digits):
            return None
        try:
            number = int(value)
        except ValueError:
            return None
        if number < -(2**63) or number > 2**63 - 1:
            return None
        return number

    def _set(self, args: List[str]) -> str:
        if len(args) != 2:
            return self._wrong_arity("SET")
        key, value = args
        entry_size = len(key.encode("utf-8")) + len(value.encode("utf-8"))
        if self.maxmemory > 0 and entry_size > self.maxmemory:
            return "(error) OOM command not allowed when used_memory > 'maxmemory'"

        old_entry = self._entries.get(key)
        if old_entry is not None:
            self.used_memory -= self._entry_size(key, old_entry.value)
            old_entry.value = value
            old_entry.expire_at = None
            self._entries.put(key, old_entry)
            self._touch(key)
        else:
            self._entries.put(key, Entry(value))
            self._lru_nodes.put(key, self._lru.insert_front(key))
        self.used_memory += entry_size

        while self.maxmemory > 0 and self.used_memory > self.maxmemory:
            least_recent = self._lru.tail_value()
            self._remove_key(least_recent, evicted=True)
        return "OK"

    def _config(self, args: List[str]) -> str:
        if len(args) != 3:
            return self._wrong_arity("CONFIG")
        if args[0].upper() != "SET" or args[1].lower() != "maxmemory":
            return "(error) ERR CONFIG only supports SET maxmemory"
        value = self._parse_integer(args[2])
        if value is None or value < 0:
            return self.INTEGER_ERROR
        self.maxmemory = value
        return "OK"

    def _expire(self, args: List[str]) -> str:
        if len(args) != 2:
            return self._wrong_arity("EXPIRE")
        seconds = self._parse_integer(args[1])
        if seconds is None:
            return self.INTEGER_ERROR
        key = args[0]
        entry = self._entries.get(key)
        if entry is None:
            return "(integer) 0"
        if seconds <= 0:
            self._remove_key(key)
            return "(integer) 1"
        deadline = time.monotonic() + seconds
        entry.expire_at = deadline
        self._entries.put(key, entry)
        self._expiry_heap.push((deadline, key))
        return "(integer) 1"

    def _ttl(self, args: List[str]) -> str:
        if len(args) != 1:
            return self._wrong_arity("TTL")
        key = args[0]
        entry = self._entries.get(key)
        if entry is None:
            return "(integer) -2"
        if entry.expire_at is None:
            return "(integer) -1"
        remaining = int(entry.expire_at - time.monotonic())
        if remaining < 0:
            self._expire_due()
            return "(integer) -2" if not self._entries.contains(key) else "(integer) 0"
        return "(integer) {}".format(remaining)

    @staticmethod
    def _entry_size(key: str, value: str) -> int:
        return len(key.encode("utf-8")) + len(value.encode("utf-8"))

    def _touch(self, key: str) -> None:
        node = self._lru_nodes.get(key)
        if node is not None:
            self._lru.move_to_front(node)

    def _remove_key(self, key: str, evicted: bool = False) -> bool:
        entry = self._entries.remove(key)
        if entry is None:
            return False
        self.used_memory -= self._entry_size(key, entry.value)
        node = self._lru_nodes.remove(key)
        if node is not None:
            self._lru.remove_node(node)
        if evicted:
            self.evicted_keys += 1
        return True

    def _expire_due(self) -> None:
        now = time.monotonic()
        while self._expiry_heap.peek() is not None:
            deadline, key = self._expiry_heap.peek()
            if deadline > now:
                return
            self._expiry_heap.pop()
            entry = self._entries.get(key)
            if entry is not None and entry.expire_at == deadline:
                self._remove_key(key)

