import os
import tempfile
import unittest
from fastapi.testclient import TestClient


class TestMacroMateV2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        os.environ["RASA_DATA"] = cls.tmp.name
        os.environ.pop("DATABASE_URL", None)
        os.environ.pop("RASA_HOSTED", None)
        from server import main
        cls.client = TestClient(main.app)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)
        cls.tmp.cleanup()

    def _register(self, email, password="Strong!Pass2026"):
        res = self.client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": password,
                "gender": "male",
                "birth_date": "1998-05-10",
                "disclaimer": True,
            },
        )
        return res

    def test_strong_password_and_bruteforce_lockout(self):
        # Weak password rejected
        weak = self._register("weak@example.com", "password123")
        self.assertEqual(weak.status_code, 422)

        # Strong password accepted
        ok = self._register("secure@example.com", "Aman!Kuat2026")
        self.assertEqual(ok.status_code, 201)
        self.assertIn("X-Content-Type-Options", ok.headers)

        # Brute-force 5 wrong attempts -> 6th locked with 429
        for _ in range(5):
            r = self.client.post("/api/v1/auth/login", json={"email": "secure@example.com", "password": "Salah!Password1"})
            self.assertEqual(r.status_code, 401)
        locked = self.client.post("/api/v1/auth/login", json={"email": "secure@example.com", "password": "Aman!Kuat2026"})
        self.assertEqual(locked.status_code, 429)

    def test_catalog_vegetables_delete_restore_workouts_water_export(self):
        reg = self._register("userv2@example.com", "VibeFuel!2026")
        self.assertEqual(reg.status_code, 201)
        token = reg.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Save biometrics
        bio = self.client.post(
            "/api/v1/biometrics",
            headers=headers,
            json={
                "weight_kg": 75,
                "height_cm": 172,
                "activity_level": "light",
                "goal_type": "lose",
                "macro_mode": "general",
            },
        )
        self.assertEqual(bio.status_code, 201)

        # Search new vegetables
        veg = self.client.get("/api/v1/foods/search?q=kangkung", headers=headers)
        self.assertEqual(veg.status_code, 200)
        self.assertTrue(any("Kangkung" in f["name"] for f in veg.json()))
        fid = veg.json()[0]["id"]

        # Hide built-in catalog item & verify excluded, then restore
        d = self.client.delete(f"/api/v1/foods/{fid}", headers=headers)
        self.assertEqual(d.status_code, 200)
        self.assertEqual(d.json()["mode"], "hidden")
        after = self.client.get(f"/api/v1/foods/search?q={veg.json()[0]['name']}", headers=headers).json()
        self.assertFalse(any(f["id"] == fid for f in after))
        rest = self.client.post(f"/api/v1/foods/{fid}/restore", headers=headers)
        self.assertEqual(rest.status_code, 200)

        # Create custom food and permanently delete it
        cf = self.client.post(
            "/api/v1/foods/custom",
            headers=headers,
            json={"name": "Smoothie Hijau Pribadi", "calories": 65, "carbs_g": 12, "protein_g": 2, "fat_g": 1, "fiber_g": 3},
        ).json()
        dc = self.client.delete(f"/api/v1/foods/{cf['id']}", headers=headers)
        self.assertEqual(dc.status_code, 200)
        self.assertEqual(dc.json()["mode"], "deleted")

        # Workout recommendations
        wo = self.client.get("/api/v1/workouts/recommendations?language=id", headers=headers)
        self.assertEqual(wo.status_code, 200)
        self.assertEqual(wo.json()["goal_type"], "lose")
        self.assertGreaterEqual(len(wo.json()["sessions"]), 3)

        # Water tracker
        w1 = self.client.post("/api/v1/water", headers=headers, json={"amount_ml": 500})
        self.assertEqual(w1.status_code, 201)
        self.assertEqual(w1.json()["consumed_ml"], 500)

        # Weekly summary & CSV export
        wk = self.client.get("/api/v1/dashboard/weekly", headers=headers)
        self.assertEqual(wk.status_code, 200)
        exp = self.client.get("/api/v1/reports/export?days=7", headers=headers)
        self.assertEqual(exp.status_code, 200)
        self.assertIn("text/csv", exp.headers["content-type"])


if __name__ == "__main__":
    unittest.main()
