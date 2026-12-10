# Chasm EE2E Chat Client

import argparse
import asyncio
from pathlib import Path

from protocol import Type, encode, split_frames, validate_name

# Get the directory where this script is saved
BASE_DIR = Path(__file__).resolve().parent

async def receive(reader: asyncio.StreamReader):
    buffer: bytes = b""
    peer_name = None
    while True:
        incoming = await reader.read(1024)

        if not incoming:
            break

        buffer += incoming

        frames, buffer = split_frames(buffer)

        for frame in frames:
            try:
                match frame[0]:
                    case Type.CHAT:
                        if peer_name:
                            print(f"{peer_name}: {frame[1].decode('utf-8')}")
                        else:
                            print(f"Unknown Sender: {frame[1].decode('utf-8')}")
                    case Type.IDENT:
                        peer_name = validate_name(frame[1])
                        print(f"{peer_name} Joined")
                    case Type.DISCONNECT:
                        if peer_name:
                            print(f"{peer_name} left")
                            peer_name = None

            except ValueError:
                print(f"Failed to decode, binary: {frame[1]}")


async def transmit(writer: asyncio.StreamWriter, name: bytes):
    # sends IDENT frame
    writer.write(encode(name, Type.IDENT))
    await writer.drain()

    while True:
        try:
            message: str = await asyncio.to_thread(input)
            payload: bytes = message.encode("utf-8")

            writer.write(encode(payload, Type.CHAT))
            await writer.drain()

        except UnicodeEncodeError:
            print("Failed to encode message.")
        except EOFError:
            print("\nClient stopped.")
            break

async def client(host: str, port: int, name: bytes):
    reader, writer = await asyncio.open_connection(host, port)

    try:
        async with asyncio.TaskGroup() as tg:
            task = tg.create_task(receive(reader))

            await transmit(writer, name)
            task.cancel()
    finally:
        # Always close the connection cleanly
        writer.close()
        await writer.wait_closed()

def main():
    # Initialize the parser
    parser = argparse.ArgumentParser()

    # Define arguments and flags
    parser.add_argument(
        "--name", type=str, default="Anon", help="The name of the person to greet."
    )
    parser.add_argument(
        "--relay", type=str, default="127.0.0.1", help="The relay address."
    )
    parser.add_argument("--port", type=int, default=5928, help="The relay port")

    #  Parse and use the arguments
    args = parser.parse_args()
    with open(BASE_DIR / "assets" / "chasm.txt", "r", encoding="utf-8") as file:
        logo = file.read()
        print(logo)

    try:
        name = validate_name(args.name.encode("utf-8")).encode("utf-8")
        asyncio.run(client(host=args.relay, port=args.port, name=name))
    except ValueError:
        print(f"\nInvalid username: {args.name}")
    except EOFError:
        print("\nClient stopped.")
    except KeyboardInterrupt:
        print("\nClient stopped.")


if __name__ == "__main__":
    main()
