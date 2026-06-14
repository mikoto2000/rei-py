from __future__ import annotations

import unittest

from rei.vector_document import OverlappingTokenTextSplitter


class OverlappingTokenTextSplitterTest(unittest.TestCase):
    def test_split_creates_overlapping_chunks(self):
        splitter = OverlappingTokenTextSplitter(chunk_size=6, chunk_overlap=2)

        chunks = splitter.split_text("zero one two three four five six seven eight nine")

        self.assertGreaterEqual(len(chunks), 2)
        first_tokens = chunks[0].split()
        second_tokens = chunks[1].split()
        self.assertEqual(first_tokens[-2:], second_tokens[:2])

    def test_blank_text_returns_empty_list(self):
        self.assertEqual([], OverlappingTokenTextSplitter(6, 2).split_text("   "))

    def test_invalid_chunk_size_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "chunkSize"):
            OverlappingTokenTextSplitter(0, 0)

    def test_negative_overlap_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "chunkOverlap"):
            OverlappingTokenTextSplitter(10, -1)

    def test_overlap_greater_than_or_equal_to_chunk_size_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "chunkOverlap"):
            OverlappingTokenTextSplitter(10, 10)


if __name__ == "__main__":
    unittest.main()
