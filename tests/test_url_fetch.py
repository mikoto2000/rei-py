from __future__ import annotations

import unittest

from rei.url_fetch import UrlContentFetchResult, UrlValidator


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


if __name__ == "__main__":
    unittest.main()
