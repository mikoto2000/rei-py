import unittest

from rei.sensitive_info_detector import SensitiveInfoDetector


class SensitiveInfoDetectorTest(unittest.TestCase):
    def setUp(self):
        self.detector = SensitiveInfoDetector()

    def test_detects_email(self):
        self.assertTrue(self.detector.contains_sensitive_info("user@example.com"))
        self.assertEqual(["EMAIL"], self.detector.detect_patterns("user@example.com"))

    def test_detects_secret_pattern(self):
        self.assertTrue(self.detector.contains_sensitive_info("password=abc123"))
        self.assertIn("SECRET_KEY", self.detector.detect_patterns("api_key: secret"))

    def test_detects_phone_and_pem_patterns(self):
        patterns = self.detector.detect_patterns("tel 03-1234-5678 +81 90 1234 5678 -----BEGIN PRIVATE KEY-----")

        self.assertIn("PHONE_JP", patterns)
        self.assertIn("PHONE_INTL", patterns)
        self.assertIn("PEM", patterns)

    def test_ignores_normal_text(self):
        self.assertFalse(self.detector.contains_sensitive_info("hello world"))
        self.assertEqual([], self.detector.detect_patterns(None))


if __name__ == "__main__":
    unittest.main()
