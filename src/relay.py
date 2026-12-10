# Chasm EE2E Chat Relay Server

import asyncio
from dataclasses import dataclass
from datetime import datetime

from protocol import Type, encode, split_frames, validate_name


@dataclass
class Peer:
    writer: asyncio.StreamWriter
    name: str | None = None


# Global peer dictionary:
clients: dict[tuple[str, int], Peer] = {}

async def send(to_addrs: list[tuple[str, int]], msg_type: Type, payload: bytes):
    if to_addrs:
        encoded_msg: bytes = encode(payload, msg_type)
        for addr in to_addrs:
            try:
                peer = clients.get(addr)
                if peer:
                    peer.writer.write(encoded_msg)
                    await peer.writer.drain()
            except OSError:
                print(f"peer {addr} gone")
                clients.pop(addr, None)

def get_named_peer_addr(except_addr: tuple[str, int]) -> list[tuple[str, int]]:
    return [a for a in clients if a != except_addr and clients[a].name is not None]

def name_taken(username: str, peer_addrs: list[tuple[str, int]]):
    for a in peer_addrs:
        if clients[a].name == username:
            return True
    return False

async def handle_ident(addr:  tuple[str, int], payload: bytes):
    peer_addrs = get_named_peer_addr(addr)
    username = validate_name(payload)
    if name_taken(username, peer_addrs):
        raise ValueError("name already taken")
    clients[addr].name = username
    print(f"joined: {username} from {addr}")

    if peer_addrs:
        await send(
            to_addrs=peer_addrs,
            msg_type=Type.IDENT,
            payload=payload,
        )
        # Log (payload visible)
        print(
            f"{addr} -> {peer_addrs} : {Type.IDENT.name} : {payload} : {datetime.now().isoformat()}"
        )
    else:
        print(f"dropped IDENT from {addr}: no peer to announce to")

    for a in peer_addrs:
        peer = clients.get(a)
        if peer and peer.name:
            await send(
                to_addrs=[addr],
                msg_type=Type.IDENT,
                payload=peer.name.encode("utf-8"),
            )
            print(f"replayed {a}:{peer.name} -> {addr}:{username}")

async def handle_chat(addr:  tuple[str, int], payload: bytes):
    peer_addrs = get_named_peer_addr(addr)
    if clients[addr].name is None:
        raise ValueError("CHAT before IDENT was given")
    if peer_addrs:
        await send(
            to_addrs=peer_addrs,
            msg_type=Type.CHAT,
            payload=payload,
        )
        # Log (payload visible)
        print(
            f"{addr} -> {peer_addrs} : {Type.CHAT.name} : {payload} : {datetime.now().isoformat()}"
        )
    else:
        print(f"dropped CHAT from {addr}: no peer")

async def handle_frames(frames: list[tuple[Type, bytes]], addr: tuple[str, int]):
    for frame in frames:
        msg_type, payload = frame
        match msg_type:
            case Type.IDENT:
                await handle_ident(addr, payload)
            case Type.CHAT:
                await handle_chat(addr, payload)
            case _:
                print(f"Warning! {msg_type.name} not implemented, dropping frame from {addr}")

async def client_handler(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
    addr = writer.get_extra_info("peername")
    clients[addr] = Peer(writer)
    print(f"Connected: {addr}")

    buffer: bytes = b""
    try:
        while True:
            # Read up to 1024 bytes from the client
            incoming = await reader.read(1024)

            if not incoming:
                # log buffer
                if len(buffer) != 0:
                    print(f"truncated buffer frame from {addr} : {buffer}")
                break

            buffer += incoming

            frames, buffer = split_frames(buffer)

            await handle_frames(frames, addr)

    except ConnectionResetError:
        print(f"Connection reset by {addr}")
    except ValueError as e:
        print(f"protocol violation from {addr}: {e}")
    finally:
        try:
            recipients = get_named_peer_addr(addr)
            user = clients.get(addr)
            if user and user.name:
                print(f"Disconnecting: {user.name} from: {addr}")
                await send(recipients, Type.DISCONNECT, user.name.encode("utf-8"))
                
            print(f"Closing connection: {addr}")
            clients.pop(addr, None)
            writer.close()
            await writer.wait_closed()
        except (ConnectionResetError, OSError):
            print("Writer Could not close")

        

async def main():
    host = "127.0.0.1"
    port = 5928
    print(f"Starting Server on {host}:{port}")
    server = await asyncio.start_server(client_handler, host, port)
    print("Server Online!")
    # Keep the server running indefinitely
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nServer stopped")
