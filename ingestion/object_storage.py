import os

import boto3
from botocore.config import Config
from dotenv import load_dotenv

load_dotenv(".env")

S3_ENDPOINT = os.getenv("S3_ENDPOINT", "http://localhost:8333")
S3_BUCKET = "openhealth-raw"

s3_client = boto3.client(
    "s3",
    endpoint_url=S3_ENDPOINT,
    aws_access_key_id=os.getenv("MINIO_ROOT_USER"),
    aws_secret_access_key=os.getenv("MINIO_ROOT_PASSWORD"),
    region_name="us-east-1",
    config=Config(
        signature_version="s3v4",
        s3={"addressing_style": "path"},
    ),
)


def ensure_bucket():
    buckets = s3_client.list_buckets()["Buckets"]
    existing_buckets = [bucket["Name"] for bucket in buckets]

    if S3_BUCKET not in existing_buckets:
        s3_client.create_bucket(Bucket=S3_BUCKET)

    print(f"Object storage bucket ready: {S3_BUCKET}")


def upload_file(file_path: str, object_key: str):
    s3_client.upload_file(
        Filename=file_path,
        Bucket=S3_BUCKET,
        Key=object_key,
    )
    print(f"Uploaded: {object_key}")


def download_file(object_key: str, destination_path: str):
    s3_client.download_file(
        Bucket=S3_BUCKET,
        Key=object_key,
        Filename=destination_path,
    )
    print(f"Downloaded: {object_key}")


if __name__ == "__main__":
    ensure_bucket()