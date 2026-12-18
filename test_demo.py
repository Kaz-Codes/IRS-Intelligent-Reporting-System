from datetime import date
from unittest import TestCase

from app.auth.passwords import hash_password, verify_password
from seed_demo import shipments


class DemoTests(TestCase):
    def test_credentials(self):
        value = hash_password("fictional")
        self.assertNotEqual(value, hash_password("fictional"))
        self.assertTrue(verify_password(value, "fictional"))
        self.assertFalse(verify_password(value, "wrong"))
        self.assertFalse(verify_password("fictional", "fictional"))

    def test_import_schedule(self):
        today = date(2026, 6, 10)
        rows = list(shipments(today))
        self.assertEqual(len(rows), 12)
        self.assertEqual(sum(status == "In Transit" for _, _, status in rows), 7)
        self.assertEqual(sum(0 <= (eta - today).days + 5 <= 2 for _, eta, _ in rows), 2)
