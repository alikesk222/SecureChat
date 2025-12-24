import asyncio
import json
from typing import Any, Dict


async def read_exactly(reader: asyncio.StreamReader, n: int) -> bytes:
    data = await reader.readexactly(n)
    return data


async def read_message(reader: asyncio.StreamReader) -> Dict[str, Any]:
    header = await read_exactly(reader, 4)
    length = int.from_bytes(header, byteorder="big")
    payload = await read_exactly(reader, length)
    obj = json.loads(payload.decode("utf-8"))
    return obj


async def write_message(writer: asyncio.StreamWriter, obj: Dict[str, Any]) -> None:
    data = json.dumps(obj, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    header = len(data).to_bytes(4, byteorder="big")
    writer.write(header + data)
    await writer.drain()
