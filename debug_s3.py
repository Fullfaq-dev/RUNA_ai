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
KEY = "debug-test.txt"

async def main():
    session = aioboto3.Session()
    
    # 1. Upload file using localhost:9000
    print(f"Uploading {KEY} to {UPLOAD_ENDPOINT}...")
    try:
        async with session.client("s3", endpoint_url=UPLOAD_ENDPOINT, aws_access_key_id=ACCESS_KEY, aws_secret_access_key=SECRET_KEY) as s3:
            # Ensure bucket exists
            try:
                await s3.create_bucket(Bucket=BUCKET)
            except Exception:
                pass # Bucket might exist
            
            await s3.put_object(Bucket=BUCKET, Key=KEY, Body=b"Debug Success!")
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
            print(f"Body: {resp.text}")
            
            if resp.status_code == 200 and resp.text == "Debug Success!":
                print("SUCCESS: Nginx proxy is working correctly with presigned URLs.")
            else:
                print("FAILURE: Nginx proxy returned error or wrong content.")
        except Exception as e:
            print(f"Request failed: {e}")

if __name__ == "__main__":
    asyncio.run(main())