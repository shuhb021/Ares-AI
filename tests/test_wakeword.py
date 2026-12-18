"""Unit tests for Ares Wake-Word Detection ("Hey Ares!")."""

import unittest
import numpy as np

from ares.voice.wakeword import extract_wake_command, generate_wake_chime


class TestWakeWord(unittest.TestCase):
    """Test suite for wake-word detection and audio feedback."""

    def test_chime_generation(self):
        """Verify wake chime produces valid audio samples."""
        chime = generate_wake_chime(sample_rate=22050)
        self.assertIsInstance(chime, np.ndarray)
        self.assertEqual(chime.dtype, np.float32)
        self.assertGreater(len(chime), 2000)
        self.assertLessEqual(np.max(np.abs(chime)), 1.0)

    def test_wake_word_phrases(self):
        """Verify accurate wake-word matching across variations."""
        # Simple wake phrase with no trailing command
        for phrase in [
            "Hey Ares!",
            "Hey, Ares.",
            "Hey Ares",
            "Hi Ares!",
            "Hello Ares",
            "Ares!",
            "Ares",
        ]:
            matched, cmd = extract_wake_command(phrase)
            self.assertTrue(matched, f"Failed matching wake phrase: {phrase}")
            self.assertEqual(cmd, "", f"Expected empty command for: {phrase}")

    def test_wake_word_with_command(self):
        """Verify wake phrase with trailing command in same sentence."""
        cases = [
            ("Hey Ares, open notepad", "open notepad"),
            ("Hey Ares! check battery status", "check battery status"),
            ("Ares what is my CPU usage?", "what is my CPU usage"),
            ("Hi Ares, take a screenshot.", "take a screenshot"),
            ("Hello Ares! list files", "list files"),
        ]
        for phrase, expected_cmd in cases:
            matched, cmd = extract_wake_command(phrase)
            self.assertTrue(matched, f"Failed matching: {phrase}")
            self.assertEqual(cmd.lower(), expected_cmd.lower(), f"Extracted command mismatch for: {phrase}")

    def test_non_wake_words(self):
        """Verify false positives are rejected."""
        non_wake = [
            "What is the weather today?",
            "Hello world",
            "Can you open Chrome?",
            "Play some music",
            "Good morning assistant",
        ]
        for phrase in non_wake:
            matched, _ = extract_wake_command(phrase)
            self.assertFalse(matched, f"False positive match on: {phrase}")


if __name__ == "__main__":
    unittest.main()

