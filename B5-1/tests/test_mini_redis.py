import io
import unittest
from unittest.mock import patch

from mini_redis.cli import run
from mini_redis.hash_map import HashMap
from mini_redis.linked_list import DoublyLinkedList
from mini_redis.min_heap import MinHeap
from mini_redis.store import MiniRedis


class DataStructureTests(unittest.TestCase):
    def test_linked_list_removal_and_move(self):
        linked = DoublyLinkedList()
        first = linked.insert_front("first")
        linked.insert_back("last")
        linked.move_to_front(first)
        self.assertEqual(list(linked), ["first", "last"])
        self.assertEqual(linked.remove_back(), "last")
        self.assertEqual(linked.remove_front(), "first")
        self.assertEqual(len(linked), 0)

    def test_hash_map_chaining_resize_and_remove(self):
        mapping = HashMap(capacity=2)
        for number in range(20):
            mapping.put("key{}".format(number), number)
        self.assertEqual(mapping.size(), 20)
        self.assertEqual(mapping.get("key17"), 17)
        mapping.put("key17", 99)
        self.assertEqual(mapping.get("key17"), 99)
        self.assertEqual(mapping.remove("key17"), 99)
        self.assertFalse(mapping.contains("key17"))

    def test_min_heap_orders_values(self):
        heap = MinHeap()
        for value in (8, 2, 5, 1):
            heap.push(value)
        self.assertEqual(heap.peek(), 1)
        self.assertEqual([heap.pop(), heap.pop(), heap.pop(), heap.pop()], [1, 2, 5, 8])
        self.assertEqual(heap.size(), 0)


class MiniRedisTests(unittest.TestCase):
    def setUp(self):
        self.redis = MiniRedis()

    def execute(self, command, *args):
        return self.redis.execute(command, list(args))

    def test_strings_memory_and_utf8_accounting(self):
        self.assertEqual(self.execute("SET", "한", "가"), "OK")
        self.assertEqual(self.redis.used_memory, 6)
        self.assertEqual(self.execute("GET", "한"), '"가"')
        self.assertEqual(self.execute("INFO", "memory"), "used_memory:6\nmaxmemory:0\nevicted_keys:0")
        self.assertEqual(self.execute("DEL", "한"), "(integer) 1")
        self.assertEqual(self.redis.used_memory, 0)

    def test_lru_eviction_and_oversized_write_is_atomic(self):
        self.assertEqual(self.execute("CONFIG", "SET", "maxmemory", "8"), "OK")
        self.execute("SET", "a", "123")
        self.execute("SET", "b", "123")
        self.execute("GET", "a")
        self.execute("SET", "c", "123")
        self.assertEqual(self.execute("GET", "a"), '"123"')
        self.assertEqual(self.execute("GET", "b"), "(nil)")
        self.assertEqual(self.execute("INFO", "memory"), "used_memory:8\nmaxmemory:8\nevicted_keys:1")
        self.assertEqual(
            self.execute("SET", "oversized", "123"),
            "(error) OOM command not allowed when used_memory > 'maxmemory'",
        )
        self.assertEqual(self.execute("GET", "a"), '"123"')

    def test_overwrite_clears_ttl_and_expire_zero_deletes(self):
        self.execute("SET", "key", "value")
        self.assertEqual(self.execute("EXPIRE", "key", "30"), "(integer) 1")
        self.assertEqual(self.execute("SET", "key", "new"), "OK")
        self.assertEqual(self.execute("TTL", "key"), "(integer) -1")
        self.assertEqual(self.execute("EXPIRE", "key", "0"), "(integer) 1")
        self.assertEqual(self.execute("TTL", "key"), "(integer) -2")
        self.assertEqual(self.execute("EXPIRE", "missing", "2"), "(integer) 0")

    def test_expiry_heap_ignores_stale_deadlines(self):
        self.execute("SET", "key", "value")
        with patch("mini_redis.store.time.monotonic", return_value=100.0):
            self.execute("EXPIRE", "key", "1")
        with patch("mini_redis.store.time.monotonic", return_value=100.5):
            self.execute("EXPIRE", "key", "10")
        with patch("mini_redis.store.time.monotonic", return_value=101.0):
            self.assertEqual(self.execute("GET", "key"), '"value"')
            self.assertEqual(self.execute("TTL", "key"), "(integer) 9")
        with patch("mini_redis.store.time.monotonic", return_value=110.5):
            self.assertEqual(self.execute("GET", "key"), "(nil)")
            self.assertEqual(self.execute("TTL", "key"), "(integer) -2")

    def test_validation_and_keys(self):
        self.assertEqual(self.execute("CONFIG", "SET", "maxmemory", "bad"), MiniRedis.INTEGER_ERROR)
        self.assertEqual(
            self.execute("CONFIG", "SET", "maxmemory", "9" * 5000),
            MiniRedis.INTEGER_ERROR,
        )
        self.assertEqual(self.execute("GET"), "(error) ERR wrong number of arguments for 'GET' command")
        self.assertEqual(self.execute("MISSING"), "(error) ERR unknown command 'MISSING'")
        self.execute("SET", "one", "1")
        self.execute("SET", "two", "2")
        self.assertEqual(self.execute("DBSIZE"), "(integer) 2")
        self.assertEqual(len(self.execute("KEYS").splitlines()), 2)

    def test_repl_quotes_and_exit(self):
        source = io.StringIO('SET greeting "hello world"\nGET greeting\nquit\n')
        output = io.StringIO()
        run(source, output)
        self.assertIn('"hello world"', output.getvalue())


if __name__ == "__main__":
    unittest.main()
