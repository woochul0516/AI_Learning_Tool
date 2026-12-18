"""Doubly linked list primitives used by the hash map and LRU cache."""

from typing import Generic, Iterator, Optional, TypeVar


T = TypeVar("T")


class Node(Generic[T]):
    """A doubly linked list node containing one value."""

    def __init__(self, data: Optional[T] = None) -> None:
        self.prev: Optional["Node[T]"] = None
        self.next: Optional["Node[T]"] = None
        self.data = data


class DoublyLinkedList(Generic[T]):
    """A sentinel-based doubly linked list with constant-time mutations."""

    def __init__(self) -> None:
        self._head: Node[T] = Node()
        self._tail: Node[T] = Node()
        self._head.next = self._tail
        self._tail.prev = self._head
        self._size = 0

    def __len__(self) -> int:
        return self._size

    def __iter__(self) -> Iterator[T]:
        for current in self._iter_nodes():
            yield current.data  # type: ignore[misc]

    def _iter_nodes(self) -> Iterator[Node[T]]:
        current = self._head.next
        while current is not None and current is not self._tail:
            yield current
            current = current.next

    def tail_value(self) -> T:
        """Return the last item without removing it."""
        node = self._tail.prev
        if node is None or node is self._head:
            raise IndexError("access from empty list")
        return node.data  # type: ignore[return-value]

    def insert_front(self, data: T) -> Node[T]:
        """Insert data at the front and return its node."""
        node = Node(data)
        first = self._head.next
        node.prev = self._head
        node.next = first
        self._head.next = node
        if first is not None:
            first.prev = node
        self._size += 1
        return node

    def insert_back(self, data: T) -> Node[T]:
        """Insert data at the back and return its node."""
        node = Node(data)
        last = self._tail.prev
        node.next = self._tail
        node.prev = last
        self._tail.prev = node
        if last is not None:
            last.next = node
        self._size += 1
        return node

    def remove_node(self, node: Node[T]) -> T:
        """Unlink a node in constant time and return its data."""
        if node is self._head or node is self._tail:
            raise ValueError("sentinel nodes cannot be removed")
        if node.prev is None or node.next is None:
            raise ValueError("node is not linked")
        node.prev.next = node.next
        node.next.prev = node.prev
        node.prev = None
        node.next = None
        self._size -= 1
        return node.data  # type: ignore[return-value]

    def remove_front(self) -> T:
        """Remove and return the first item."""
        node = self._head.next
        if node is None or node is self._tail:
            raise IndexError("remove from empty list")
        return self.remove_node(node)

    def remove_back(self) -> T:
        """Remove and return the last item."""
        node = self._tail.prev
        if node is None or node is self._head:
            raise IndexError("remove from empty list")
        return self.remove_node(node)

    def move_to_front(self, node: Node[T]) -> None:
        """Move an already-linked node to the front in constant time."""
        if node is self._head or node is self._tail:
            raise ValueError("sentinel nodes cannot be moved")
        if node.prev is None or node.next is None:
            raise ValueError("node is not linked")
        if node.prev is self._head:
            return
        node.prev.next = node.next
        node.next.prev = node.prev
        first = self._head.next
        node.prev = self._head
        node.next = first
        self._head.next = node
        if first is not None:
            first.prev = node

