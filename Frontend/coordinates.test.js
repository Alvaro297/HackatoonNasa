import assert from 'node:assert/strict';
import test from 'node:test';
import { toLocation, toVector } from './coordinates.js';

test('east points towards -Z and north towards +Y', () => {
	assert.ok(toVector(0, 90).z < -0.999);
	assert.ok(toVector(90, 0).y > 0.999);
});

test('coordinates survive the round trip', () => {
	for (const [lat, lon] of [[40.4, -3.7], [-33.9, 151.2], [21.3, -89.5], [55.15, 61.41]]) {
		const { latitude, longitude } = toLocation(toVector(lat, lon));
		assert.ok(Math.abs(latitude - lat) < 1e-9 && Math.abs(longitude - lon) < 1e-9);
	}
});
