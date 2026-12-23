from datetime import datetime
import math

class RelativeVelocity:
	def __init__(self, kilometers_per_second, kilometers_per_hour, miles_per_hour):
		self.kilometers_per_second = float(kilometers_per_second)
		self.kilometers_per_hour = float(kilometers_per_hour)
		self.miles_per_hour = float(miles_per_hour)

class MissDistance:
	def __init__(self, astronomical, lunar, kilometers, miles):
		self.astronomical = float(astronomical)
		self.lunar = float(lunar)
		self.kilometers = float(kilometers)
		self.miles = float(miles)

class CloseApproachData:
	def __init__(self, close_approach_date, close_approach_date_full, epoch_date_close_approach,
				 relative_velocity, miss_distance, orbiting_body):
		self.close_approach_date = close_approach_date
		self.close_approach_date_full = close_approach_date_full
		self.epoch_date_close_approach = int(epoch_date_close_approach)
		self.relative_velocity = RelativeVelocity(**relative_velocity)
		self.miss_distance = MissDistance(**miss_distance)
		self.orbiting_body = orbiting_body

class Meteor:
	def __init__(self, id, name, designation, nasa_jpl_url,
				 meters_min, meters_max, is_potentially_hazardous_asteroid,
				 close_approach_data, orbit_id, orbit_determination_date, first_observation_date,
				 last_observation_date, is_sentry_object):
		self.id = int(id)
		self.name = name
		self.designation = designation
		self.nasa_jpl_url = nasa_jpl_url
		#Se debe de extraer de estimated_diameter->meters
		#Metodo: hola = data["estimated_diameter"]   hola2 = hola["meters"]   meters_min = hola2["meters_min"]
		self.meters_min = float(meters_min)
		self.meters_max = float(meters_max)
		self.kilometers_min = self.meters_min / 1000
		self.kilometers_max = self.meters_max / 1000
		self.is_potentially_hazardous_asteroid = is_potentially_hazardous_asteroid
		self.close_approach_data = [CloseApproachData(**cad) for cad in close_approach_data]
		#Apartir de aqui todo viene de una clase llamada orbital data
		self.orbit_id = orbit_id  # missing in the feed endpoint
		self.orbit_determination_date = datetime.strptime(orbit_determination_date, "%Y-%m-%d %H:%M:%S") if orbit_determination_date else None
		self.first_observation_date = datetime.strptime(first_observation_date, "%Y-%m-%d") if first_observation_date else None
		self.last_observation_date = datetime.strptime(last_observation_date, "%Y-%m-%d") if last_observation_date else None
		#Hasta aqui
		self.is_sentry_object = is_sentry_object
	
	def nearCloseAproach(self):
		now_ms = datetime.now().timestamp() * 1000
		return min(self.close_approach_data,
				   key=lambda cad: abs(cad.epoch_date_close_approach - now_ms), default=None)

	def calcular_energia(self, densidad=3000):
		"""
		Calcula la energía de impacto estimada en megatones de TNT.
		- densidad: kg/m³ (por defecto roca ~3000 kg/m³)
		"""
		if not self.close_approach_data:
			return None  # sin datos de aproximación no se puede calcular

		# Tomamos la velocidad de la aproximación más cercana a hoy
		velocidad_kms = self.nearCloseAproach().relative_velocity.kilometers_per_second
		velocidad_ms = velocidad_kms * 1000

		# Usamos el diámetro medio
		diametro_m = (self.meters_min + self.meters_max) / 2
		radio = diametro_m / 2

		# Volumen y masa
		volumen = (4/3) * math.pi * (radio ** 3)
		masa = densidad * volumen

		# Energía cinética
		energia_joules = 0.5 * masa * (velocidad_ms ** 2)

		# Conversión a megatones TNT
		energia_megatones = energia_joules / 4.184e15
		return energia_megatones

	def to_dict(self):
		"""
		Devuelve un JSON listo para el frontend con cálculos útiles.
		"""
		if self.close_approach_data:
			cad = self.nearCloseAproach()
			velocity = cad.relative_velocity.kilometers_per_second
			distance_km = cad.miss_distance.kilometers
			date = cad.close_approach_date_full
		else:
			velocity, distance_km, date = None, None, None

		return {
			"id": self.id,
			"name": self.name,
			"size_m": {"min": self.meters_min, "max": self.meters_max},
			"is_hazardous": self.is_potentially_hazardous_asteroid,
			"next_close_approach": date,
			"velocity_km_s": velocity,
			"miss_distance_km": distance_km,
			"estimated_energy_megatons": self.calcular_energia(),
			"url": self.nasa_jpl_url
		}

# Ground distance in metres for a 1 kt blast, from the overpressure curve of Collins et al. (2005)
BLAST_SCALED_M = {
	"total": 215,   # 20 psi: reinforced concrete destroyed
	"severe": 436,  # 5 psi: most buildings collapse
	"light": 1173,   # 1 psi: broken windows
}
EARTH_RADIUS_M = 6.371e6
EARTH_GM = 3.986e14
SECONDS_PER_YEAR = 3.156e7
MAX_RADIUS_KM = 20015  # half the Earth's circumference

class MeteorInvented:
	"""
	Clase para los datos inventados por el usuario para simular impactos.
	"""
	def __init__(self, diameter_m=None, velocity_kms=None, impact_angle_deg=None, name="Meteor_Invented",
				 latitude=None, longitude=None, mitigation=None):
		self.name = name or "Meteor_Invented"
		self.diameter_m = float(diameter_m) if diameter_m is not None else 100.0  # tamaño genérico en metros
		self.velocity_kms = float(velocity_kms) if velocity_kms is not None else 20.0  # velocidad genérica km/s
		self.impact_angle_deg = float(impact_angle_deg) if impact_angle_deg is not None else 45.0  # ángulo genérico
		self.latitude = float(latitude) if latitude is not None else 0.0  # latitud genérica
		self.longitude = float(longitude) if longitude is not None else 0.0  # longitud genérica
		self.mitigation = mitigation if mitigation is not None else {"strategy": "none"}  # mitigación genérica
		# Chained comparisons also reject NaN and infinity
		if not (0 < self.diameter_m <= 1e6 and 0 < self.velocity_kms <= 1000
				and 0 <= self.impact_angle_deg <= 90
				and -90 <= self.latitude <= 90 and -180 <= self.longitude <= 180):
			raise ValueError("algún valor está fuera de rango")
		if not isinstance(self.mitigation, dict) or self.mitigation.get("strategy") not in ("none", "kinetic", "tractor"):
			raise ValueError("método de desvío desconocido")
		years, spacecraft = self.mitigation.get("years"), self.mitigation.get("spacecraft")
		self.years = float(years) if years is not None else 10.0
		self.spacecraft = int(spacecraft) if spacecraft is not None else 1
		if not (0 <= self.years <= 100 and 1 <= self.spacecraft <= 1000):
			raise ValueError("años o naves fuera de rango")

	def calcular_energia(self, densidad=3000):
		"""
		Calcula la energía cinética del impacto (en megatones TNT aprox).
		"""
		r = self.diameter_m / 2
		volumen = (4/3) * math.pi * (r ** 3)  # volumen de esfera
		masa = densidad * volumen  # densidad genérica roca ~3000 kg/m3
		energia_joules = 0.5 * masa * (self.velocity_kms * 1000) ** 2
		# 1 Megatón TNT ≈ 4.184e15 J
		energia_megatones = energia_joules / 4.184e15
		return energia_megatones

	def altura_explosion(self, densidad, seno):
		"""
		Altura (m) a la que explota en el aire, o 0 si llega al suelo.
		"""
		escala = 8000  # atmospheric scale height, m
		arrastre = 2
		v = self.velocity_kms * 1000
		resistencia = 10 ** (2.107 + 0.0624 * math.sqrt(densidad))
		factor = 4.07 * arrastre * escala * resistencia / (densidad * self.diameter_m * v ** 2 * seno)
		if factor >= 1:
			return 0  # too strong to break up
		ruptura = -escala * (math.log(resistencia / v ** 2) + 1.308 - 0.314 * factor - 1.303 * math.sqrt(1 - factor))
		dispersion = self.diameter_m * seno * math.sqrt(densidad / (arrastre * math.exp(-ruptura / escala)))
		return max(0, ruptura - 2 * escala * math.log(1 + dispersion / (2 * escala) * math.sqrt(48)))

	def calcular_destruccion(self, densidad=3000):
		"""
		Efectos estimados del impacto (Collins et al. 2005).
		"""
		# shortcut: assumes rocky ground, no tsunami or atmospheric energy loss; upgrade if land/sea data is added
		seno = max(math.sin(math.radians(self.impact_angle_deg)), 0.01)
		energia_megatones = self.calcular_energia(densidad)
		energia_joules = energia_megatones * 4.184e15
		altura = self.altura_explosion(densidad, seno)

		escala_kt = (energia_megatones * 1000) ** (1/3)
		ondas = {
			nivel: min(MAX_RADIUS_KM, math.sqrt(max(0, (distancia * escala_kt) ** 2 - altura ** 2)) / 1000)
			for nivel, distancia in BLAST_SCALED_M.items()
		}
		if altura:
			return {"airburst_altitude_km": altura / 1000, "crater_diameter_km": 0, "fireball_radius_km": 0,
					"seismic_magnitude": None, "blast_radii_km": ondas}

		crater = (1.161 * (densidad / 2500) ** (1/3) * self.diameter_m ** 0.78
				  * (self.velocity_kms * 1000) ** 0.44 * 9.81 ** -0.22 * seno ** (1/3))
		# Large craters collapse and widen
		crater = 1.25 * crater if crater < 2560 else 1.17 * crater ** 1.13 / 3200 ** 0.13
		return {
			"airburst_altitude_km": None,
			"crater_diameter_km": min(MAX_RADIUS_KM, crater / 1000),
			"fireball_radius_km": min(MAX_RADIUS_KM, 0.002 * energia_joules ** (1/3) / 1000),
			"seismic_magnitude": max(0, 0.67 * math.log10(energia_joules) - 5.87),
			"blast_radii_km": ondas,
		}

	def calcular_desvio(self, densidad=3000):
		"""
		Resultado de intentar desviar el asteroide, o None si no se intenta.
		"""
		# shortcut: ideal along-track push on a circular orbit, never shatters the asteroid; upgrade with real orbits
		strategy = self.mitigation["strategy"]
		if strategy == "none":
			return None
		radio = self.diameter_m / 2
		tiempo = self.years * SECONDS_PER_YEAR
		if strategy == "kinetic":
			# DART: 580 kg at 6.1 km/s, momentum multiplied 3.6 times by the ejecta
			masa = densidad * (4/3) * math.pi * radio ** 3
			por_nave = 3 * (3.6 * 580 * 6100 / masa) * tiempo
		else:
			# 20 t spacecraft hovering at 1.5 radii, towing during the whole period
			por_nave = 1.5 * (6.674e-11 * 20000 / (1.5 * radio) ** 2) * tiempo ** 2
		desplazamiento = por_nave * self.spacecraft

		# Gravity bends the path, so it has to miss by more than the Earth's radius
		v2 = (self.velocity_kms * 1000) ** 2
		necesario = EARTH_RADIUS_M * math.sqrt(1 + 2 * EARTH_GM / (EARTH_RADIUS_M * v2))
		perigeo = math.hypot(EARTH_GM / v2, desplazamiento) - EARTH_GM / v2
		return {
			"deflected": desplazamiento > necesario,
			"displacement_km": desplazamiento / 1000,
			"required_km": necesario / 1000,
			"flyby_altitude_km": max(0, perigeo - EARTH_RADIUS_M) / 1000,
			"spacecraft_needed": math.floor(necesario / por_nave) + 1 if por_nave else None,
		}

	def to_dict(self):
		"""
		Devuelve los cálculos para mostrar en frontend.
		"""
		return {
			"total_meteors": 1,
			"hazardous_count": 0,
			"meteors": [
				{
					"name": self.name,
					"diameter_m": self.diameter_m,
					"velocity_kms": self.velocity_kms,
					"impact_angle_deg": self.impact_angle_deg,
					"latitude": self.latitude,
					"longitude": self.longitude,
					"mitigation": self.mitigation,
					"estimated_energy_megatons": self.calcular_energia(),
					"destruction": self.calcular_destruccion(),
					"deflection": self.calcular_desvio()
				}
			]
		}

class Meteors:
	def __init__(self):
		self.lista = []
