"""Interactive command-line interface for Mini Redis."""

import shlex
import sys
from typing import Optional, TextIO

from .store import MiniRedis


def run(
    input_stream: Optional[TextIO] = None,
    output_stream: Optional[TextIO] = None,
) -> None:
    """Run the prompt loop until the user enters exit/quit or EOF."""
    source = input_stream if input_stream is not None else sys.stdin
    destination = output_stream if output_stream is not None else sys.stdout
    redis = MiniRedis()

    while True:
        destination.write("mini-redis> ")
        destination.flush()
        line = source.readline()
        if line == "":
            destination.write("\n")
            return
        try:
            parts = shlex.split(line)
        except ValueError:
            destination.write("(error) ERR syntax error\n")
            continue
        if not parts:
            continue
        command = parts[0]
        if command.lower() in ("exit", "quit"):
            return
        destination.write(redis.execute(command, parts[1:]) + "\n")

