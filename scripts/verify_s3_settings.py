from apps.api.src.config.s3 import ApiS3Settings
import os

def verify():
    # Force reload of environment variables if needed, though pydantic usually reads from file
    print(f"Checking S3 settings...")
    settings = ApiS3Settings()
    print(f"S3_ENDPOINT_URL: {settings.S3_ENDPOINT_URL}")
    print(f"S3_PUBLIC_URL: {settings.S3_PUBLIC_URL}")
    
    if settings.S3_PUBLIC_URL == "https://mit.a.pinggy.link":
        print("SUCCESS: S3_PUBLIC_URL is correctly configured.")
    else:
        print(f"FAILURE: S3_PUBLIC_URL is {settings.S3_PUBLIC_URL}")

if __name__ == "__main__":
    verify()