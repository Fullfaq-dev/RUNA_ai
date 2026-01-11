import base64

url = "https://mit.a.pinggy.link/storage/mitai-private/miniapp/video/input/94770259-678f-456e-8fb8-053430491be8/4502e772-c527-40ed-a8d7-7bd4bb07d448.jpg"

try:
    # Default validate=False
    decoded = base64.b64decode(url)
    print(f"Decoded successfully: {len(decoded)} bytes")
    print(f"First 10 bytes: {decoded[:10]}")
except Exception as e:
    print(f"Error: {e}")