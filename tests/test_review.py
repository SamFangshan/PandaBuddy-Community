from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from guide.catalog import index
from research.check_page import compare, extract
from research.measure import score
from tests.examples import fictional


class Review(TestCase):
    def test_marker_survives_changed_hours(self):
        with TemporaryDirectory() as temp:
            a = Path(temp) / "earlier.html"
            b = Path(temp) / "current.html"
            a.write_text("<p>Museum of Reeds</p><p>Last entry at 16:00</p>", encoding="utf-8")
            b.write_text("<p>Museum of Reeds</p><p>Last entry at 13:00</p>", encoding="utf-8")
            result = compare(a, b, ["Museum of Reeds"])
            self.assertEqual(result["status"], "review")
            self.assertFalse(result["missing"])

    def test_embedded_text_does_not_count(self):
        with TemporaryDirectory() as temp:
            a = Path(temp) / "page.html"
            a.write_text(
                "<head><title>Open</title></head><script>Open</script><p>Ask &amp; check</p>",
                encoding="utf-8",
            )
            self.assertEqual(extract(a), "Ask & check")
            self.assertEqual(compare(a, a, ["Open"])["status"], "review")
            self.assertEqual(compare(a, a, ["Ask"])["status"], "no text change detected")

    def test_custom_ranking_protocol(self):
        cases = [
            {"query": "A museum in Blue Hollow", "expected": "otter"},
            {"query": "another city", "expected": None},
        ]
        results = score(index(fictional()), cases)
        self.assertEqual(results["hit_at_1"], [1, 1])
        self.assertEqual(results["literal_hit_at_1"], [0, 1])
        self.assertEqual(results["correctly_empty"], [1, 1])
        self.assertFalse(results["errors"])
        with self.assertRaises(ValueError):
            score(index(fictional()), cases * 2)
        with self.assertRaises(ValueError):
            score(index(fictional()), [{"query": "A market", "expected": "unknown"}])
