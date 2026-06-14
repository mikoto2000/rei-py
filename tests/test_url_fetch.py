from __future__ import annotations

import unittest

from rei.url_fetch import UrlContentFetchResult, UrlContentFetchService, UrlContentFetchTools, UrlValidator


class FakeHttpResponse:
    def __init__(self, status_code: int, text: str | None):
        self.status_code = status_code
        self.text = text


class FakeHttpClient:
    def __init__(self, response=None, error: Exception | None = None):
        self.response = response
        self.error = error
        self.requests = []

    def get(self, url, *, timeout, headers):
        self.requests.append((url, timeout, headers))
        if self.error is not None:
            raise self.error
        return self.response


class UrlContentFetchResultTest(unittest.TestCase):
    def test_success_factory_builds_success_result(self):
        result = UrlContentFetchResult.success_result("content")

        self.assertTrue(result.success)
        self.assertEqual("content", result.content)
        self.assertIsNone(result.error_type)
        self.assertIsNone(result.error_message)
        self.assertIsNone(result.status_code)

    def test_failure_factory_builds_failure_result(self):
        result = UrlContentFetchResult.failure("INPUT_ERROR", "invalid")

        self.assertFalse(result.success)
        self.assertIsNone(result.content)
        self.assertEqual("INPUT_ERROR", result.error_type)
        self.assertEqual("invalid", result.error_message)
        self.assertIsNone(result.status_code)

    def test_failure_factory_accepts_status_code(self):
        result = UrlContentFetchResult.failure("HTTP_ERROR", "not found", 404)

        self.assertFalse(result.success)
        self.assertEqual(404, result.status_code)


class UrlValidatorTest(unittest.TestCase):
    def setUp(self):
        self.validator = UrlValidator()

    def test_rejects_none_url(self):
        result = self.validator.validate(None)

        self.assertFalse(result.success)
        self.assertEqual("INPUT_ERROR", result.error_type)
        self.assertEqual("URL must not be blank", result.error_message)

    def test_rejects_blank_url(self):
        result = self.validator.validate("   ")

        self.assertFalse(result.success)
        self.assertEqual("URL must not be blank", result.error_message)

    def test_rejects_non_http_scheme(self):
        result = self.validator.validate("ftp://example.com")

        self.assertFalse(result.success)
        self.assertEqual("URL scheme must be http or https", result.error_message)

    def test_rejects_malformed_url(self):
        result = self.validator.validate("http://exa mple.com")

        self.assertFalse(result.success)
        self.assertEqual("URL format is invalid", result.error_message)

    def test_accepts_http_and_https(self):
        self.assertTrue(self.validator.validate("http://example.com").success)
        self.assertTrue(self.validator.validate("https://example.com").success)


class UrlContentFetchServiceTest(unittest.TestCase):
    def test_returns_content_on_2xx_text_response(self):
        http_client = FakeHttpClient(FakeHttpResponse(200, "hello"))
        service = UrlContentFetchService(UrlValidator(), http_client=http_client)

        result = service.fetch("https://example.com")

        self.assertTrue(result.success)
        self.assertEqual("hello", result.content)
        self.assertEqual(
            (
                "https://example.com",
                30,
                {"Accept": "text/plain,text/html,application/xhtml+xml,application/json"},
            ),
            http_client.requests[0],
        )

    def test_returns_http_error_on_4xx(self):
        service = UrlContentFetchService(UrlValidator(), http_client=FakeHttpClient(FakeHttpResponse(404, "not found")))

        result = service.fetch("https://example.com/not-found")

        self.assertFalse(result.success)
        self.assertEqual("HTTP_ERROR", result.error_type)
        self.assertEqual("HTTP request failed with status: 404", result.error_message)
        self.assertEqual(404, result.status_code)

    def test_returns_http_error_on_5xx(self):
        service = UrlContentFetchService(UrlValidator(), http_client=FakeHttpClient(FakeHttpResponse(503, "error")))

        result = service.fetch("https://example.com/error")

        self.assertFalse(result.success)
        self.assertEqual("HTTP_ERROR", result.error_type)
        self.assertEqual(503, result.status_code)

    def test_returns_network_error_on_os_error(self):
        service = UrlContentFetchService(UrlValidator(), http_client=FakeHttpClient(error=OSError("timeout")))

        result = service.fetch("https://example.com")

        self.assertFalse(result.success)
        self.assertEqual("NETWORK_ERROR", result.error_type)
        self.assertEqual("Network error: timeout", result.error_message)

    def test_returns_network_error_on_keyboard_interrupt(self):
        service = UrlContentFetchService(UrlValidator(), http_client=FakeHttpClient(error=KeyboardInterrupt()))

        result = service.fetch("https://example.com")

        self.assertFalse(result.success)
        self.assertEqual("NETWORK_ERROR", result.error_type)
        self.assertEqual("Request interrupted", result.error_message)

    def test_returns_extraction_error_when_body_is_none(self):
        service = UrlContentFetchService(UrlValidator(), http_client=FakeHttpClient(FakeHttpResponse(200, None)))

        result = service.fetch("https://example.com")

        self.assertFalse(result.success)
        self.assertEqual("EXTRACTION_ERROR", result.error_type)
        self.assertEqual("Response body is empty", result.error_message)


class FakeUrlContentFetchService:
    def __init__(self, result):
        self.result = result
        self.urls = []

    def fetch(self, url):
        self.urls.append(url)
        return self.result


class UrlContentFetchToolsTest(unittest.TestCase):
    def test_fetch_url_content_delegates_to_service(self):
        expected = UrlContentFetchResult.success_result("page body")
        service = FakeUrlContentFetchService(expected)
        tools = UrlContentFetchTools(service)

        actual = tools.fetch_url_content("https://example.com")

        self.assertEqual(expected, actual)
        self.assertEqual(["https://example.com"], service.urls)


if __name__ == "__main__":
    unittest.main()
