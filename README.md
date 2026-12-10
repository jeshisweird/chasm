# Chasm

An E2EE terminal chat app, a learning project in Python asyncio.

**Status: Nothing here is secure yet.** Only the plain-TCP layer exists; there is no encryption, no authentication and no metadata protection.

## Layers:

1. Plain TCP chat over a relay — *done!*
2. TLS between client and relay - *next up*
3. End-to-end encryption: X25519 key exchange, Ed25519 signatures, AES-GCM
4. Metadata resistance: sealed sender, padding, jittered delivery

The relay is treated as untrusted.

## What exists today:

- `src/protocol.py` - 3-byte frame header `[type: u8][length: u16 BE][payload]`, `encode` / `decode` / `split_frames`, name validation
- `src/relay.py` - asyncio relay on port 5928: frames decoded, `IDENT` handshake (announce + replay names), `CHAT` forwarded to peers, protocol violations close the connection
- `src/client.py` - connects, sends `IDENT`, sends typed lines as `CHAT`, prints incoming messages as `name: text`, sends `DISCONNECT` when a client leaves, send `name left` when someone leaves.
- `tests/` - protocol tests: framing, partial frames, multiple frames per read, boundary cases, oversize refusal, unknown type, name-validation tests.

Names are unauthenticated claims; the relay decides who is who, which is exactly the weakness layer 3 exists to fix.

## Running it:

Requires Python 3.13 and [uv](https://docs.astral.sh/uv/).

```bash
uv venv
uv run python src/relay.py            # terminal 1
uv run python src/client.py --name alice   # terminal 2
uv run python src/client.py --name bob     # terminal 3
```

Type a line in either client and press Enter. `Ctrl-D` quits.

Tests:

```bash
uv run python -m pytest
```

## Why this exists:

Learning how data actually moves between machines, and what a relay can and cannot learn at each layer. Getting comfortable with asyncio.
