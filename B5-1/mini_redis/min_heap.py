"""Array-backed binary min-heap."""

from typing import Generic, List, Optional, TypeVar


T = TypeVar("T")


class MinHeap(Generic[T]):
    """A min-heap for comparable values such as (deadline, key) pairs."""

    def __init__(self) -> None:
        self._items: List[T] = []

    def push(self, value: T) -> None:
        """Add a value and restore the heap property."""
        self._items.append(value)
        self._heapify_up(len(self._items) - 1)

    def pop(self) -> T:
        """Remove and return the smallest value."""
        if not self._items:
            raise IndexError("pop from empty heap")
        smallest = self._items[0]
        last = self._items.pop()
        if self._items:
            self._items[0] = last
            self._heapify_down(0)
        return smallest

    def peek(self) -> Optional[T]:
        """Return the smallest value without removing it."""
        if not self._items:
            return None
        return self._items[0]

    def size(self) -> int:
        """Return the number of values in the heap."""
        return len(self._items)

    def _heapify_up(self, index: int) -> None:
        while index > 0:
            parent = (index - 1) // 2
            if self._items[parent] <= self._items[index]:
                break
            self._items[parent], self._items[index] = (
                self._items[index],
                self._items[parent],
            )
            index = parent

    def _heapify_down(self, index: int) -> None:
        size = len(self._items)
        while True:
            left = index * 2 + 1
            right = left + 1
            smallest = index
            if left < size and self._items[left] < self._items[smallest]:
                smallest = left
            if right < size and self._items[right] < self._items[smallest]:
                smallest = right
            if smallest == index:
                return
            self._items[index], self._items[smallest] = (
                self._items[smallest],
                self._items[index],
            )
            index = smallest

