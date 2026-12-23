// Three.js maps the Earth texture with north on +Y, longitude 0 on +X and east towards -Z
export function toVector(latitude, longitude) {
	const lat = latitude * Math.PI / 180;
	const lon = longitude * Math.PI / 180;
	return { x: Math.cos(lat) * Math.cos(lon), y: Math.sin(lat), z: -Math.cos(lat) * Math.sin(lon) };
}

// Expects a unit vector
export function toLocation({ x, y, z }) {
	return { latitude: Math.asin(y) * 180 / Math.PI, longitude: Math.atan2(-z, x) * 180 / Math.PI };
}
