import unittest
from unittest.mock import patch

from teaching import explain


class GroundingTest(unittest.TestCase):
    def setUp(self):
        self.hit = {"id": "S1", "section": "Map notes", "context": "Each symbol in the key has a label."}
        self.draft = {"explanation": "Look in the key for a symbol’s label.", "evidence": self.hit["context"]}

    def test_paraphrase_requires_exact_evidence_and_a_positive_review(self):
        for review in [{"supported": False, "relevant": True}, {"supported": True, "relevant": False},
                       {"supported": "yes", "relevant": True}]:
            with patch("teaching.model_json", side_effect=[self.draft, review]), self.assertRaises(ValueError):
                explain("fixture", "How do I read the key?", self.hit)
        with patch("teaching.model_json", side_effect=[self.draft, {"supported": True, "relevant": True}]):
            claim, evidence = explain("fixture", "How do I read the key?", self.hit)
        self.assertEqual((claim["sources"], evidence), (["S1"], self.hit["context"]))

    def test_fabricated_quote_is_rejected_before_review(self):
        with patch("teaching.model_json", return_value=dict(self.draft, evidence="Maps are colorful.")) as model:
            with self.assertRaises(ValueError):
                explain("fixture", "How do I read the key?", self.hit)
            self.assertEqual(model.call_count, 1)
