import unittest
from recap_review import messages, sharing_text, units

class Sharing(unittest.TestCase):
    heading = "# PARTIAL — review gaps before sharing\n"

    def test_large_gap_list(self):
        gaps = ", ".join(f"{i*60:07d}s-mic transcript" for i in range(150))
        body = "## The well\n" + "- **A** arrived.\n" * 220
        source = self.heading + gaps + "\n\n" + body
        result = sharing_text(source)
        self.assertTrue(result.endswith(body))
        parts = messages(result)
        self.assertIn("Partial recap", parts[0])
        self.assertIn("The well", parts[0])
        self.assertTrue(all(units(p)<=1900 and "transcript" not in p for p in parts))
        self.assertIn(gaps, source)

    def test_keep_custom_notes(self):
        s = self.heading + "Keep this warning\n\nText"
        self.assertEqual(sharing_text(s), s)

    def test_time_range(self):
        s = "At [12:10] **gate** [00:01:02–00:03:04]\nNext [00:03:04-00:04:05]"
        self.assertEqual(sharing_text(s), s)
        self.assertEqual(sharing_text(s, True), "At [12:10] **gate**\nNext")

    def test_mentions(self):
        with self.assertRaises(ValueError):
            messages(sharing_text(self.heading + "pending recovery\n\n@everyone"))
