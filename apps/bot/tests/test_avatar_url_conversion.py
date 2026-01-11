"""Tests for avatar URL conversion from MinIO internal to public."""

from apps.bot.src.services.avatars import convert_minio_url_to_public


def test_convert_minio_url_to_public():
	"""Test conversion of internal MinIO URL to public domain URL."""
	internal_url = (
		"http://minio:9000/mitai-private/avatars/886ada98-293f-404e-8259-d6202bcdc81a/profile.jpg"
		"?X-Amz-Algorithm=AWS4-HMAC-SHA256&X-Amz-Credential=minio%2F20251010%2Fus-east-1%2Fs3%2Faws4_request"
		"&X-Amz-Date=20251010T111435Z&X-Amz-Expires=604800&X-Amz-SignedHeaders=host"
		"&X-Amz-Signature=78d7318a39818fd3df739e8c77e18140c9b3db64a8391d36d8c44259697cdaee"
	)
	
	expected_url = (
		"https://mitaiapp.ru/storage/mitai-private/avatars/886ada98-293f-404e-8259-d6202bcdc81a/profile.jpg"
		"?X-Amz-Algorithm=AWS4-HMAC-SHA256&X-Amz-Credential=minio%2F20251010%2Fus-east-1%2Fs3%2Faws4_request"
		"&X-Amz-Date=20251010T111435Z&X-Amz-Expires=604800&X-Amz-SignedHeaders=host"
		"&X-Amz-Signature=78d7318a39818fd3df739e8c77e18140c9b3db64a8391d36d8c44259697cdaee"
	)
	
	result = convert_minio_url_to_public(internal_url)
	
	assert result == expected_url
	assert result.startswith("https://mitaiapp.ru/storage/")
	assert "X-Amz-Signature=" in result


def test_convert_minio_url_custom_domain():
	"""Test conversion with custom domain."""
	internal_url = "http://minio:9000/bucket/key.jpg?param=value"
	expected_url = "https://custom.com/storage/bucket/key.jpg?param=value"
	
	result = convert_minio_url_to_public(internal_url, public_domain="https://custom.com")
	
	assert result == expected_url


def test_convert_minio_url_preserves_query_params():
	"""Test that all query parameters are preserved."""
	internal_url = "http://minio:9000/bucket/file.jpg?a=1&b=2&c=special%20chars"
	result = convert_minio_url_to_public(internal_url)
	
	assert "?a=1&b=2&c=special%20chars" in result
	assert result.startswith("https://mitaiapp.ru/storage/")

