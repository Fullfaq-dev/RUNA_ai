#!/bin/sh
# Initialize MinIO buckets

set -e

echo "Waiting for MinIO to be ready..."
sleep 5

echo "Creating bucket: mitai-private"
mc alias set minio http://minio:9000 "${MINIO_ROOT_USER}" "${MINIO_ROOT_PASSWORD}"
mc mb --ignore-existing minio/mitai-private
mc anonymous set none minio/mitai-private

echo "MinIO initialization complete!"

