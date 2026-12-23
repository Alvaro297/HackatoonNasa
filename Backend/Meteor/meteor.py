from datetime import datetime
import math

EARTH_RADIUS_M = 6.371e6
EARTH_GM = 3.986e14

def velocidad_impacto(velocity_kms):
	"""
	Velocidad de choque (km/s): la gravedad acelera el asteroide respecto a su velocidad lejos de la Tierra.
	"""
	return math.hypot(velocity_kms, math.sqrt(2 * EARTH_GM / EARTH_RADIUS_M) / 1000)

def masa_esfera(diameter_m, densidad):
	return densidad * (4/3) * math.pi * (diameter_m / 2) ** 3

def energia_impacto(diameter_m, velocity_kms, densidad=3000):
	"""
	Energía de impacto en megatones de TNT (densidad en kg/m³, roca por defecto).
	"""
	energia_joules = 0.5 * masa_esfera(diameter_m, densidad) * (velocidad_impacto(velocity_kms) * 1000) ** 2
	return energia_joules / 4.184e15

class CloseApproachData:
	def __init__(self, data):
		self.date = data["close_approach_date_full"]
		self.epoch_ms = int(data["epoch_date_close_approach"])
		self.velocity_kms = float(data["relative_velocity"]["kilometers_per_second"])
		self.miss_distance_km = float(data["miss_distance"]["kilometers"])

class Meteor:
	def __init__(self, data):
		diameter = data["estimated_diameter"]["meters"]
		self.id = int(data["id"])
		self.name = data["name"]
		self.nasa_jpl_url = data.get("nasa_jpl_url")
		self.meters_min = float(diameter["estimated_diameter_min"])
		self.meters_max = float(diameter["estimated_diameter_max"])
		self.is_potentially_hazardous_asteroid = data.get("is_potentially_hazardous_asteroid")
		self.close_approach_data = [CloseApproachData(cad) for cad in data.get("close_approach_data", [])]

	def nearCloseAproach(self):
		now_ms = datetime.now().timestamp() * 1000
		return min(self.close_approach_data, key=lambda cad: abs(cad.epoch_ms - now_ms), default=None)

	def to_dict(self):
		"""
		Devuelve un JSON listo para el frontend con cálculos útiles.
		"""
		cad = self.nearCloseAproach()
		return {
			"id": self.id,
			"name": self.name,
			"size_m": {"min": self.meters_min, "max": self.meters_max},
			"is_hazardous": self.is_potentially_hazardous_asteroid,
			"next_close_approach": cad and cad.date,
			"velocity_km_s": cad and cad.velocity_kms,
			"miss_distance_km": cad and cad.miss_distance_km,
			"estimated_energy_megatons": cad and energia_impacto((self.meters_min + self.meters_max) / 2, cad.velocity_kms),
			"url": self.nasa_jpl_url
		}

# Ground distance in metres for a 1 kt blast, from the overpressure curve of Collins et al. (2005)
BLAST_SCALED_M = {
	"total": 215,   # 20 psi: reinforced concrete destroyed
	"severe": 436,  # 5 psi: most buildings collapse
	"light": 1173,   # 1 psi: broken windows
}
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
		self.velocity_kms = float(velocity_kms) if velocity_kms is not None else 20.0  # velocidad genérica km/s, lejos de la Tierra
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
		self.spacecraft = float(spacecraft) if spacecraft is not None else 1
		if not (0 <= self.years <= 100 and 1 <= self.spacecraft <= 1000 and self.spacecraft.is_integer()):
			raise ValueError("años o naves fuera de rango")
		self.pasos = []

	def anotar(self, label, formula, value, unit=""):
		"""
		Guarda un paso del cálculo para el panel de debug.
		"""
		self.pasos.append({"label": label, "formula": formula, "value": value, "unit": unit})

	def altura_explosion(self, densidad, seno):
		"""
		Altura (m) a la que explota en el aire, o 0 si llega al suelo.
		"""
		escala = 8000  # atmospheric scale height, m
		arrastre = 2
		v = velocidad_impacto(self.velocity_kms) * 1000
		resistencia = 10 ** (2.107 + 0.0624 * math.sqrt(densidad))
		factor = 4.07 * arrastre * escala * resistencia / (densidad * self.diameter_m * v ** 2 * seno)
		self.anotar("Resistencia", "10^(2,107 + 0,0624 · √ρ)", resistencia, "Pa")
		self.anotar("Factor de ruptura", "4,07 · 2 · 8000 · Y / (ρ · L · v² · sen θ)  (se rompe si < 1)", factor)
		if factor >= 1:
			return 0  # too strong to break up
		ruptura = -escala * (math.log(resistencia / v ** 2) + 1.308 - 0.314 * factor - 1.303 * math.sqrt(1 - factor))
		dispersion = self.diameter_m * seno * math.sqrt(densidad / (arrastre * math.exp(-ruptura / escala)))
		self.anotar("Altura de ruptura", "−8000 · [ln(Y/v²) + 1,308 − 0,314·F − 1,303·√(1−F)]", ruptura, "m")
		self.anotar("Dispersión de los fragmentos", "L · sen θ · √(ρ / (2 · ρ_aire))", dispersion, "m")
		return max(0, ruptura - 2 * escala * math.log(1 + dispersion / (2 * escala) * math.sqrt(48)))

	def calcular_destruccion(self, densidad=3000):
		"""
		Efectos estimados del impacto (Collins et al. 2005).
		"""
		# shortcut: assumes rocky ground, no tsunami or atmospheric energy loss; upgrade if land/sea data is added
		seno = max(math.sin(math.radians(self.impact_angle_deg)), 0.01)
		energia_megatones = energia_impacto(self.diameter_m, self.velocity_kms, densidad)
		energia_joules = energia_megatones * 4.184e15
		self.anotar("Densidad", "roca (ρ)", densidad, "kg/m³")
		self.anotar("Velocidad de choque", "√(v² + 11,19²)", velocidad_impacto(self.velocity_kms), "km/s")
		self.anotar("Masa", "ρ · 4/3 · π · (L/2)³", masa_esfera(self.diameter_m, densidad), "kg")
		self.anotar("Energía", "½ · m · v²", energia_joules, "J")
		self.anotar("Energía en TNT", "E / 4,184·10¹⁵", energia_megatones, "Mt")
		altura = self.altura_explosion(densidad, seno)
		self.anotar("Altura de la explosión", "0 = llega al suelo", altura, "m")

		escala_kt = (energia_megatones * 1000) ** (1/3)
		ondas = {
			nivel: min(MAX_RADIUS_KM, math.sqrt(max(0, (distancia * escala_kt) ** 2 - altura ** 2)) / 1000)
			for nivel, distancia in BLAST_SCALED_M.items()
		}
		nombres = ("Radio de destrucción total", "Radio de derrumbes", "Radio de cristales rotos")
		for nombre, (nivel, distancia) in zip(nombres, BLAST_SCALED_M.items()):
			self.anotar(nombre, f"√(({distancia} · E_kt^⅓)² − altura²)", ondas[nivel], "km")
		if altura:
			return {"airburst_altitude_km": altura / 1000, "crater_diameter_km": 0, "fireball_radius_km": 0,
					"seismic_magnitude": None, "blast_radii_km": ondas}

		crater = (1.161 * (densidad / 2500) ** (1/3) * self.diameter_m ** 0.78
				  * (velocidad_impacto(self.velocity_kms) * 1000) ** 0.44 * 9.81 ** -0.22 * seno ** (1/3))
		self.anotar("Cráter transitorio", "1,161 · (ρ/2500)^⅓ · L^0,78 · v^0,44 · g^−0,22 · sen^⅓ θ", crater, "m")
		# Large craters collapse and widen
		if crater < 2560:
			formula, crater = "1,25 · D", 1.25 * crater
		else:
			formula, crater = "1,17 · D^1,13 / 3200^0,13", 1.17 * crater ** 1.13 / 3200 ** 0.13
		crater_km = min(MAX_RADIUS_KM, crater / 1000)
		fireball_km = min(MAX_RADIUS_KM, 0.002 * energia_joules ** (1/3) / 1000)
		magnitud = max(0, 0.67 * math.log10(energia_joules) - 5.87)
		self.anotar("Cráter final", formula, crater_km, "km")
		self.anotar("Bola de fuego", "0,002 · E^⅓", fireball_km, "km")
		self.anotar("Magnitud del terremoto", "0,67 · log₁₀(E) − 5,87", magnitud)
		return {
			"airburst_altitude_km": None,
			"crater_diameter_km": crater_km,
			"fireball_radius_km": fireball_km,
			"seismic_magnitude": magnitud,
			"blast_radii_km": ondas,
		}

	def calcular_desvio(self, densidad=3000):
		"""
		Resultado de intentar desviar el asteroide, o None si no se intenta.
		"""
		# shortcut: ideal along-track push on a circular orbit; upgrade with real orbits
		strategy = self.mitigation["strategy"]
		if strategy == "none":
			return None
		radio = self.diameter_m / 2
		tiempo = self.years * SECONDS_PER_YEAR
		fragmenta = False
		if strategy == "kinetic":
			# DART: 580 kg at 6.1 km/s, momentum multiplied 3.6 times by the ejecta
			masa = masa_esfera(self.diameter_m, densidad)
			# Around 1000 J/kg is enough to shatter a small asteroid
			golpe = 0.5 * 580 * 6100 ** 2 / masa
			fragmenta = golpe > 1000
			self.anotar("Energía del golpe por kilo", "½ · 580 · 6100² / m  (se rompe si > 1000)", golpe, "J/kg")
			por_nave = 3 * (3.6 * 580 * 6100 / masa) * tiempo
		else:
			# 20 t spacecraft hovering at 1.5 radii, towing during the whole period
			por_nave = 1.5 * (6.674e-11 * 20000 / (1.5 * radio) ** 2) * tiempo ** 2
		desplazamiento = por_nave * self.spacecraft

		# Gravity bends the path, so it has to miss by more than the Earth's radius
		v2 = (self.velocity_kms * 1000) ** 2
		necesario = EARTH_RADIUS_M * math.sqrt(1 + 2 * EARTH_GM / (EARTH_RADIUS_M * v2))
		perigeo = math.hypot(EARTH_GM / v2, desplazamiento) - EARTH_GM / v2
		formula = "3 · (3,6 · 580 · 6100 / m) · t" if strategy == "kinetic" else "1,5 · G · 20000 / (1,5 · L/2)² · t²"
		self.anotar("Desvío por nave", formula, por_nave / 1000, "km")
		self.anotar("Desvío total", "desvío por nave · naves", desplazamiento / 1000, "km")
		self.anotar("Desvío necesario", "R · √(1 + 2GM / (R · v²))", necesario / 1000, "km")
		self.anotar("Distancia mínima al centro de la Tierra", "√((GM/v²)² + desvío²) − GM/v²", perigeo / 1000, "km")
		return {
			"may_fragment": fragmenta,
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
					"impact_velocity_kms": velocidad_impacto(self.velocity_kms),
					"estimated_energy_megatons": energia_impacto(self.diameter_m, self.velocity_kms),
					"destruction": self.calcular_destruccion(),
					"deflection": self.calcular_desvio(),
					"calculation": self.pasos
				}
			]
		}
