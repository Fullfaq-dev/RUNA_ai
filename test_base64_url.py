import base64
import binascii

url = "https://mit.a.pinggy.link/storage/mitai-private/miniapp/video/input/94770259-678f-456e-8fb8-053430491be8/4502e772-c527-40ed-a8d7-7bd4bb07d448.jpg"

try:
    decoded = base64.b64decode(url)
    print(f"Decoded successfully: {len(decoded)} bytes")
except Exception as e:
    print(f"Error: {e}")