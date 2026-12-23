import unittest
from unittest.mock import patch

import requests
from main import app, fetchNasa

def asteroid(**extra):
	def approach(epoch, speed):
		return {
			"close_approach_date": "x", "close_approach_date_full": str(epoch),
			"epoch_date_close_approach": epoch, "orbiting_body": "Earth",
			"relative_velocity": {"kilometers_per_second": speed, "kilometers_per_hour": "1", "miles_per_hour": "1"},
			"miss_distance": {"astronomical": "1", "lunar": "1", "kilometers": "1", "miles": "1"},
		}
	return {
		"id": "1", "name": "A", "is_potentially_hazardous_asteroid": True, "is_sentry_object": False,
		"estimated_diameter": {"meters": {"estimated_diameter_min": 90, "estimated_diameter_max": 110}},
		"close_approach_data": [approach(-2208988800000, "5"), approach(1790000000000, "20")], **extra,
	}

class ApiTest(unittest.TestCase):
	def setUp(self):
		fetchNasa.cache_clear()
		self.client = app.test_client()

	def post(self, body, nasa=None, status=200):
		response = requests.Response()
		response.status_code = status
		response.json = lambda: nasa
		with patch("main.requests.get", return_value=response) as self.get:
			return self.client.post("/api/data", json=body)

	def test_feed_browse_and_id(self):
		cases = [
			({"start_date": "2025-10-05"}, {"near_earth_objects": {"2025-10-05": [asteroid()]}}),
			({"api_key": "k"}, {"near_earth_objects": [asteroid()]}),
			({"id": 1}, asteroid(orbital_data={"orbit_id": "JPL 3"})),
		]
		for body, nasa in cases:
			with self.subTest(body):
				response = self.post(body, nasa)
				self.assertEqual(response.status_code, 200)
				self.assertEqual(response.json["hazardous_count"], 1)
				# Uses the approach closest to today, not the first one
				self.assertEqual(response.json["meteors"][0]["velocity_km_s"], 20)

	def test_cache_and_errors(self):
		body = {"start_date": "2025-10-05", "api_key": "secret"}
		response = self.post(body, status=429)
		self.assertEqual(response.status_code, 429)
		self.assertNotIn("secret", response.text)
		self.assertEqual(self.post(body, {"near_earth_objects": {}}).json["total_meteors"], 0)
		self.post(body)
		self.get.assert_not_called()

	def test_destruction(self):
		def destruction(**params):
			return self.post({"invented": True, **params}).json["meteors"][0]["destruction"]

		# Chelyabinsk-like: explodes high up. Chicxulub-like: crater of 100-200 km
		small = destruction(diameter_m=19, velocity_kms=19, impact_angle_deg=18)
		self.assertTrue(20 < small["airburst_altitude_km"] < 50)
		self.assertEqual(small["crater_diameter_km"], 0)
		big = destruction(diameter_m=12000, velocity_kms=20, impact_angle_deg=60)
		self.assertIsNone(big["airburst_altitude_km"])
		self.assertTrue(100 < big["crater_diameter_km"] < 200)
		radii = big["blast_radii_km"]
		self.assertTrue(radii["total"] < radii["severe"] < radii["light"])
		# Input limits must not crash
		for diameter in (0.001, 1e6):
			for velocity in (0.001, 1000):
				for angle in (0, 90):
					destruction(diameter_m=diameter, velocity_kms=velocity, impact_angle_deg=angle)

	def test_deflection(self):
		def deflection(diameter, **mitigation):
			body = {"invented": True, "diameter_m": diameter, "mitigation": mitigation}
			return self.post(body).json["meteors"][0]["deflection"]

		self.assertIsNone(deflection(100, strategy="none"))
		for strategy in ("kinetic", "tractor"):
			with self.subTest(strategy):
				self.assertTrue(deflection(100, strategy=strategy, years=20)["deflected"])
				failed = deflection(500, strategy=strategy, years=10)
				self.assertFalse(failed["deflected"])
				# The suggested fleet is the smallest one that works
				needed = failed["spacecraft_needed"]
				self.assertTrue(deflection(500, strategy=strategy, years=10, spacecraft=needed)["deflected"])
				self.assertFalse(deflection(500, strategy=strategy, years=10, spacecraft=needed - 1)["deflected"])
				self.assertIsNone(deflection(100, strategy=strategy, years=0)["spacecraft_needed"])

	def test_rejects_bad_input(self):
		for body in ({"start_date": "nope"}, {"id": "../x"}, {}, [],
					 {"invented": True, "mitigation": {"strategy": "magic"}}, {"invented": True, "mitigation": "none"},
					 {"invented": True, "mitigation": {"strategy": "kinetic", "years": -1}},
					 {"invented": True, "diameter_m": -1}, {"invented": True, "latitude": float("nan")}):
			with self.subTest(body):
				self.assertEqual(self.post(body).status_code, 400)

if __name__ == "__main__":
	unittest.main()
