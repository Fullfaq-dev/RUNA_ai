import asyncio
import aioboto3
import requests
from botocore.config import Config

# Config for uploading (accessing MinIO from workspace)
UPLOAD_ENDPOINT = "http://localhost:9000"
# Config for signing (simulating API container)
SIGN_ENDPOINT = "http://minio:9000"

ACCESS_KEY = "minio"
SECRET_KEY = "minio123"
BUCKET = "mitai-private"
KEY = "debug-image.jpg"

async def main():
    session = aioboto3.Session()
    
    # Create a dummy 1x1 JPEG image (base64 decoded)
    # This is a minimal valid JPEG
    dummy_jpg = b'\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x01\x00H\x00H\x00\x00\xff\xdb\x00C\x00\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xc0\x00\x0b\x08\x00\x01\x00\x01\x01\x01\x11\x00\xff\xc4\x00\x1f\x00\x00\x01\x05\x01\x01\x01\x01\x01\x01\x00\x00\x00\x00\x00\x00\x00\x00\x01\x02\x03\x04\x05\x06\x07\x08\t\n\x0b\xff\xc4\x00\xb5\x10\x00\x02\x01\x03\x03\x02\x04\x03\x05\x05\x04\x04\x00\x00\x01}\x01\x02\x03\x00\x04\x11\x05\x12!1A\x06\x13Qa\x07"q\x142\x81\x91\xa1\x08#B\xb1\xc1\x15R\xd1\xf0$3br\x82\t\n\x16\x17\x18\x19\x1a%&\'()*456789:CDEFGHIJSTUVWXYZcdefghijstuvwxyz\x83\x84\x85\x86\x87\x88\x89\x8a\x92\x93\x94\x95\x96\x97\x98\x99\x9a\xa2\xa3\xa4\xa5\xa6\xa7\xa8\xa9\xaa\xb2\xb3\xb4\xb5\xb6\xb7\xb8\xb9\xba\xc2\xc3\xc4\xc5\xc6\xc7\xc8\xc9\xca\xd2\xd3\xd4\xd5\xd6\xd7\xd8\xd9\xda\xe1\xe2\xe3\xe4\xe5\xe6\xe7\xe8\xe9\xea\xf1\xf2\xf3\xf4\xf5\xf6\xf7\xf8\xf9\xfa\xff\xc4\x00\x1f\x01\x00\x03\x01\x01\x01\x01\x01\x01\x01\x01\x01\x00\x00\x00\x00\x00\x00\x01\x02\x03\x04\x05\x06\x07\x08\t\n\x0b\xff\xc4\x00\xb5\x11\x00\x02\x01\x02\x04\x04\x03\x04\x07\x05\x04\x04\x00\x01\x02w\x00\x01\x02\x03\x11\x04\x05!1\x06\x12AQ\x07aq\x13"2\x81\x08\x14B\x91\xa1\xb1\xc1\t#3R\xf0\x15br\xd1\n\x16$4\xe1%\xf1\x17\x18\x19\x1a&\'()*56789:CDEFGHIJSTUVWXYZcdefghijstuvwxyz\x82\x83\x84\x85\x86\x87\x88\x89\x8a\x92\x93\x94\x95\x96\x97\x98\x99\x9a\xa2\xa3\xa4\xa5\xa6\xa7\xa8\xa9\xaa\xb2\xb3\xb4\xb5\xb6\xb7\xb8\xb9\xba\xc2\xc3\xc4\xc5\xc6\xc7\xc8\xc9\xca\xd2\xd3\xd4\xd5\xd6\xd7\xd8\xd9\xda\xe2\xe3\xe4\xe5\xe6\xe7\xe8\xe9\xea\xf2\xf3\xf4\xf5\xf6\xf7\xf8\xf9\xfa\xff\xda\x00\x0c\x03\x01\x00\x02\x11\x03\x11\x00?\x00\xfd\xfc\xaf\xff\xd9'

    # 1. Upload file using localhost:9000
    print(f"Uploading {KEY} to {UPLOAD_ENDPOINT}...")
    try:
        async with session.client("s3", endpoint_url=UPLOAD_ENDPOINT, aws_access_key_id=ACCESS_KEY, aws_secret_access_key=SECRET_KEY) as s3:
            # Ensure bucket exists
            try:
                await s3.create_bucket(Bucket=BUCKET)
            except Exception:
                pass # Bucket might exist
            
            await s3.put_object(Bucket=BUCKET, Key=KEY, Body=dummy_jpg, ContentType="image/jpeg")
            print("Upload successful.")
    except Exception as e:
        print(f"Upload failed: {e}")
        return

    # 2. Generate Presigned URL using minio:9000 (simulating API)
    print(f"Generating presigned URL for {SIGN_ENDPOINT}...")
    async with session.client("s3", endpoint_url=SIGN_ENDPOINT, aws_access_key_id=ACCESS_KEY, aws_secret_access_key=SECRET_KEY, config=Config(signature_version='s3v4', s3={'addressing_style': 'path'})) as s3:
        url = await s3.generate_presigned_url(
            ClientMethod="get_object",
            Params={"Bucket": BUCKET, "Key": KEY},
            ExpiresIn=3600,
        )
        print(f"Internal URL: {url}")
        
        # 3. Replace with Nginx URL (localhost:80/storage)
        # We use localhost:80 to hit Nginx from the workspace
        nginx_url = url.replace(SIGN_ENDPOINT, "http://localhost/storage")
        print(f"Nginx URL: {nginx_url}")
        
        # 4. Test Access
        print("Testing access via Nginx...")
        try:
            resp = requests.get(nginx_url)
            print(f"Status Code: {resp.status_code}")
            print(f"Headers: {resp.headers}")
            
            if resp.status_code == 200 and resp.headers.get('Content-Type') == 'image/jpeg':
                print("SUCCESS: Nginx proxy is working correctly with presigned URLs and Content-Type.")
            else:
                print(f"FAILURE: Nginx proxy returned error or wrong content type. Got {resp.headers.get('Content-Type')}")
        except Exception as e:
            print(f"Request failed: {e}")

if __name__ == "__main__":
    asyncio.run(main())