from Meteor.meteor import Meteor, MeteorInvented
from flask import jsonify

def allCalcs(meteors):
	result = {
		"total_meteors": len(meteors),
		"hazardous_count": sum(1 for m in meteors if m.is_potentially_hazardous_asteroid),
		"meteors": []
	}
	for meteor in meteors:
		meteor_data = meteor.to_dict()
		result["meteors"].append(meteor_data)

	result["meteors"].sort(
		key=lambda x: x.get("estimated_energy_megatons") or 0,
		reverse=True
	)

	return result

def calcs(response, isId = False):
	if isId:
		# response es un objeto único
		asteroids = [response]
	else:
		# feed: {"near_earth_objects": {"2025-10-05": [...]}}; browse: {"near_earth_objects": [...]}
		asteroids = response.get("near_earth_objects", {})
		if isinstance(asteroids, dict):
			asteroids = [asteroid for day in asteroids.values() for asteroid in day]
	return allCalcs([Meteor(asteroid) for asteroid in asteroids])

def calcsInvented(response):
    try:
        # Filtrar solo valores que NO son None
        params = {
            key: value 
            for key, value in response.items()
            if value is not None and key in [
                "diameter_m", "velocity_kms", "impact_angle_deg", 
                "name", "latitude", "longitude", "mitigation"
            ]
        }
        # Pasar solo los que existen
        meteor_invented = MeteorInvented(**params)
        
        return jsonify(meteor_invented.to_dict())
        
    except Exception as e:
        return jsonify({"error": str(e)}), 400