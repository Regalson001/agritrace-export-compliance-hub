
import unittest

from intelligence.anomaly import analyze_measurements
from compliance.rules import evaluate_compliance
from provenance.hashing import create_seal, verify_payload


class TestAnomalyEngine(unittest.TestCase):

    def test_outlier_detection(self):

        data = [
            {"value": 10},
            {"value": 10.1},
            {"value": 9.9},
            {"value": 10.2},
            {"value": 25}
        ]

        result = analyze_measurements(data)

        self.assertTrue(result["has_anomalies"])


class TestCompliance(unittest.TestCase):

    def test_moisture_violation(self):

        lot = {
            "commodity": "Beans",
            "moisture_pct": 20
        }

        result = evaluate_compliance(
            lot,
            {
                "pesticide_residues_mg_kg": 0.01,
                "pest_inspection_passed": True,
                "phytosanitary_certificate": True
            }
        )

        self.assertEqual(
            result["overall_status"],
            "NON_COMPLIANT"
        )


class TestProvenance(unittest.TestCase):

    def test_valid_signature(self):

        seal = create_seal({
            "lot_id": "TEST-001",
            "commodity": "Tea"
        })

        result = verify_payload(seal["payload"])

        self.assertTrue(result["valid"])

    def test_tampering(self):

        seal = create_seal({
            "lot_id": "TEST-001",
            "commodity": "Tea"
        })

        payload = dict(seal["payload"])

        payload["lot_id"] = "TAMPERED"

        result = verify_payload(payload)

        self.assertFalse(result["valid"])


if __name__ == "__main__":
    unittest.main()
