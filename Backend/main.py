from datetime import datetime, timedelta
from functools import lru_cache
import time
from urllib.parse import urlencode

from flask import Flask, request, jsonify
import requests
from Calcs.calcs import calcsInvented, calcs
from neo_api import NASA_API_KEY

app = Flask(__name__)

NASA_URL = "https://api.nasa.gov/neo/rest/v1"

# "hour" is only part of the cache key, so entries expire hourly; exceptions are never cached
@lru_cache(maxsize=64)
def fetchNasa(path, params, hour):
	response = requests.get(f"{NASA_URL}/{path}", params=params, timeout=15)
	response.raise_for_status()
	return response.json(), response.elapsed.total_seconds() * 1000, time.time()

# NASA puts the API key inside every "links" object
def withoutLinks(value):
	if isinstance(value, dict):
		return {key: withoutLinks(item) for key, item in value.items() if key != "links"}
	if isinstance(value, list):
		return [withoutLinks(item) for item in value]
	return value

def nasaCalcs(data, path, isId=False, **params):
	# Shown in the debug panel, so it is built before adding the key
	nasa = {"url": f"{NASA_URL}/{path}?{urlencode(params)}"}
	started = time.time()
	params["api_key"] = data.get("api_key") or NASA_API_KEY
	try:
		result, ms, fetched_at = fetchNasa(path, tuple(params.items()), int(time.time() // 3600))
	except requests.HTTPError as e:
		# Never return str(e): it contains the URL with the API key
		status = e.response.status_code
		return jsonify({"error": f"la NASA ha respondido con el error {status}", "nasa": nasa}), status
	except requests.RequestException:
		return jsonify({"error": "no se puede conectar con la NASA", "nasa": nasa}), 502
	nasa.update(ms=ms, cached=fetched_at < started, raw=withoutLinks(result))
	return {**calcs(result, isId), "nasa": nasa}

def jsonStartDate(data):
	# Espera fechas en formato 'YYYY-MM-DD'
	start_date = data["start_date"]
	end_date = data.get("end_date")
	try:
		start = datetime.strptime(start_date, "%Y-%m-%d")
		if end_date:
			datetime.strptime(end_date, "%Y-%m-%d")
		else:
			# Si no hay end_date, suma 7 días
			end_date = (start + timedelta(days=7)).strftime("%Y-%m-%d")
	except (TypeError, ValueError):
		return jsonify({"error": "dates must be YYYY-MM-DD"}), 400
	return nasaCalcs(data, "feed", start_date=start_date, end_date=end_date)

def jsonIdData(data):
	id = str(data["id"])
	if not (id.isascii() and id.isdigit()):
		return jsonify({"error": "id must be numeric"}), 400
	return nasaCalcs(data, f"neo/{id}", isId=True)

def jsonNoData(data):
	return nasaCalcs(data, "neo/browse")


@app.route('/api/data', methods=['POST'])
def receive_data():
	data = request.get_json()
	if not isinstance(data, dict):
		return jsonify({"error": "bad request"}), 400
	if 'start_date' in data:
		return jsonStartDate(data)
	elif 'id' in data:
		return jsonIdData(data)
	elif "api_key" in data and len(data) == 1:
		return jsonNoData(data)
	elif "invented" in data:
		return calcsInvented(data)
	return jsonify({"error": "bad request"}), 400

if __name__ == '__main__':
	app.run(host='127.0.0.1', port=5001)
