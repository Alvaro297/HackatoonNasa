from datetime import timedelta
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
		response.elapsed = timedelta(milliseconds=5)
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
				meteor = response.json["meteors"][0]
				self.assertEqual(meteor["velocity_km_s"], 20)
				# The list and the simulation must agree
				simulated = self.post({"invented": True, "diameter_m": 100, "velocity_kms": 20}).json["meteors"][0]
				self.assertAlmostEqual(meteor["estimated_energy_megatons"], simulated["estimated_energy_megatons"])

	def test_ignores_unused_nasa_fields(self):
		changed = asteroid(orbital_data={"first_observation_date": "1995"})
		changed["close_approach_data"][0]["new_field"] = 1
		self.assertEqual(self.post({"id": 1}, changed).status_code, 200)
		self.assertEqual(self.post({"id": 1, "api_key": "other"}, asteroid(close_approach_data=[])).status_code, 200)

	def test_debug_data(self):
		body = {"start_date": "2025-10-05", "api_key": "secret"}
		link = {"links": {"self": "http://x?api_key=secret"}}
		feed = {**link, "near_earth_objects": {"2025-10-05": [asteroid(**link)]}}
		first, second = self.post(body, feed), self.post(body)
		self.assertNotIn("secret", first.text)
		self.assertEqual(first.json["nasa"]["raw"]["near_earth_objects"]["2025-10-05"][0]["name"], "A")
		self.assertEqual([r.json["nasa"]["cached"] for r in (first, second)], [False, True])

		meteor = self.post({"invented": True, "diameter_m": 500, "mitigation": {"strategy": "tractor"}}).json["meteors"][0]
		steps = {step["label"]: step["value"] for step in meteor["calculation"]}
		self.assertEqual(steps["Energía en TNT"], meteor["estimated_energy_megatons"])
		self.assertEqual(steps["Cráter final"], meteor["destruction"]["crater_diameter_km"])
		self.assertEqual(steps["Desvío total"], meteor["deflection"]["displacement_km"])

	def test_gravity_adds_impact_speed(self):
		meteor = self.post({"invented": True, "velocity_kms": 6.25}).json["meteors"][0]
		self.assertAlmostEqual(meteor["impact_velocity_kms"], 12.8, places=1)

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
		small = destruction(diameter_m=19, velocity_kms=15.4, impact_angle_deg=18)
		self.assertTrue(20 < small["airburst_altitude_km"] < 50)
		self.assertEqual(small["crater_diameter_km"], 0)
		big = destruction(diameter_m=12000, velocity_kms=16.6, impact_angle_deg=60)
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
		self.assertTrue(deflection(15, strategy="kinetic")["may_fragment"])
		self.assertFalse(deflection(100, strategy="kinetic")["may_fragment"])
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
					 {"invented": True, "mitigation": {"strategy": "kinetic", "spacecraft": 1.9}},
					 {"invented": True, "diameter_m": -1}, {"invented": True, "latitude": float("nan")}):
			with self.subTest(body):
				self.assertEqual(self.post(body).status_code, 400)

if __name__ == "__main__":
	unittest.main()
