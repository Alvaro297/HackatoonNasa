from datetime import datetime, timedelta
from functools import lru_cache
import time

from flask import Flask, request, jsonify
from flask_cors import CORS
import requests
from Calcs.calcs import calcsInvented, calcs
from neo_api import NASA_API_KEY

app = Flask(__name__)
CORS(app)

NASA_URL = "https://api.nasa.gov/neo/rest/v1"

# "hour" is only part of the cache key, so entries expire hourly; exceptions are never cached
@lru_cache(maxsize=64)
def fetchNasa(path, params, hour):
	response = requests.get(f"{NASA_URL}/{path}", params=params, timeout=15)
	response.raise_for_status()
	return response.json()

def nasaCalcs(data, path, isId=False, **params):
	params["api_key"] = data.get("api_key") or NASA_API_KEY
	try:
		result = fetchNasa(path, tuple(params.items()), int(time.time() // 3600))
	except requests.HTTPError as e:
		# Never return str(e): it contains the URL with the API key
		status = e.response.status_code
		return jsonify({"error": f"NASA API error {status}"}), status
	except requests.RequestException:
		return jsonify({"error": "NASA API unreachable"}), 502
	return calcs(result, isId)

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
	app.run(host='0.0.0.0', port=5001)
