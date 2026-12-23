import * as THREE from 'three';
import { toLocation, toVector } from './coordinates.js';
import earthMap from './textures/earthmap.webp';
import earthBump from './textures/earthbump.webp';
import earthCloud from './textures/earthCloud.webp';
import galaxy from './textures/galaxy.png';
import asteroid from './textures/asteroid.webp';

const EARTH_RADIUS = 0.5;
const dragFactor = 0.00002;
const slowingFactor = 0.98;
const EARTH_RADIUS_KM = 6371;
const X_AXIS = new THREE.Vector3(1, 0, 0);
const Y_AXIS = new THREE.Vector3(0, 1, 0);

let targetRotationX = 0.002;
let targetRotationY = 0;

const canvas = document.querySelector('#globe');
const textures = new THREE.TextureLoader();
// Only draw when something changes, to save battery
let needsRender = true;
THREE.DefaultLoadingManager.onProgress = () => { needsRender = true; };
const scene = new THREE.Scene();
const renderer = new THREE.WebGLRenderer({ canvas });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
canvas.addEventListener('webglcontextrestored', () => { needsRender = true; });
const camera = new THREE.PerspectiveCamera(45, 1, 0.01, 1000);

const earthMesh = new THREE.Mesh(
	new THREE.SphereGeometry(EARTH_RADIUS, 32, 32),
	new THREE.MeshPhongMaterial({
		map: textures.load(earthMap),
		bumpMap: textures.load(earthBump),
		bumpScale: 0.01,
	})
);
scene.add(earthMesh);

// Luz ambiente más suave
scene.add(new THREE.AmbientLight(0xffffff, 0.2));

// Luz direccional que simula el sol
const sunLight = new THREE.DirectionalLight(0xffffff, 1.5);
sunLight.position.set(5, 3, 5);
scene.add(sunLight);

// Children of the Earth, so they rotate with it
earthMesh.add(new THREE.Mesh(
	new THREE.SphereGeometry(0.52, 32, 32),
	new THREE.MeshPhongMaterial({ map: textures.load(earthCloud), transparent: true })
));

scene.add(new THREE.Mesh(
	new THREE.SphereGeometry(5, 64, 64),
	new THREE.MeshBasicMaterial({ map: textures.load(galaxy), side: THREE.BackSide })
));

const meteorite = new THREE.Mesh(
	new THREE.SphereGeometry(1, 16, 16),
	new THREE.MeshPhongMaterial({ map: textures.load(asteroid) })
);
meteorite.visible = false;
earthMesh.add(meteorite);

// Damage zones drawn per pixel over the surface; radii are angles seen from the Earth's centre
const damage = {
	impact: { value: new THREE.Vector3(1, 0, 0) },
	radii: { value: [0, 0, 0, 0, 0] }, // crater, fireball, total, severe, light
	time: { value: 0 },
};
const damageMesh = new THREE.Mesh(earthMesh.geometry, new THREE.ShaderMaterial({
	uniforms: damage,
	transparent: true,
	depthWrite: false,
	vertexShader: `
		varying vec3 vPosition;
		void main() {
			vPosition = position;
			gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
		}`,
	fragmentShader: `
		uniform vec3 impact;
		uniform float radii[5];
		uniform float time;
		varying vec3 vPosition;
		void main() {
			float angle = 2.0 * asin(min(1.0, distance(normalize(vPosition), impact) / 2.0));
			float front = radii[4] * min(1.0, time / 3.0);
			vec4 color = vec4(0.0);
			if (angle < front) {
				if (angle < radii[0]) color = vec4(0.08, 0.03, 0.02, 0.95);
				else if (angle < radii[1]) color = vec4(1.0, 0.95, 0.6, 0.9);
				else if (angle < radii[2]) color = vec4(0.9, 0.1, 0.1, 0.7);
				else if (angle < radii[3]) color = vec4(1.0, 0.5, 0.0, 0.55);
				else color = vec4(1.0, 0.9, 0.2, 0.35);
				// Bright edge while the shock wave expands
				if (time < 3.0 && angle > front * 0.94) color = vec4(1.0, 1.0, 1.0, 0.8);
			}
			float size = max(radii[4] * 0.5, 0.04);
			float flash = exp(-time * 1.5) * exp(-pow(angle / size, 2.0));
			gl_FragColor = mix(color, vec4(1.0, 0.95, 0.8, 1.0), flash);
		}`,
}));
damageMesh.scale.setScalar(1.001);
damageMesh.renderOrder = -1; // before the clouds, which write depth
damageMesh.visible = false;
earthMesh.add(damageMesh);

// Camera height over the surface: the whole globe, or close to the damaged area
let globeAltitude = 1.5;
let altitude = 1.5;
let zoomAltitude = null;

export function showGlobe() {
	zoomAltitude = null;
}

function explode() {
	meteorite.visible = false;
	damage.time.value = 0;
	damageMesh.visible = true;
	const radius = damage.radii.value[4] * EARTH_RADIUS;
	if (radius) zoomAltitude = Math.max(0.04, 6 * radius / Math.min(1, camera.aspect));
}

const start = new THREE.Vector3();
const target = new THREE.Vector3();
let progress = 1;
let progressPerSecond = 0;
let deflected = false;

// Recibe un meteoro tal y como lo devuelve la API
export function updateMeteorSimulation({ latitude, longitude, impact_angle_deg, diameter_m, velocity_kms, destruction, deflection }) {
	const lat = THREE.MathUtils.degToRad(latitude);
	const lon = THREE.MathUtils.degToRad(longitude);
	const angle = THREE.MathUtils.degToRad(impact_angle_deg);

	const normal = new THREE.Vector3().copy(toVector(latitude, longitude));
	const east = new THREE.Vector3(-Math.sin(lon), 0, -Math.cos(lon));
	const { total, severe, light } = destruction.blast_radii_km;
	damage.impact.value.copy(normal);
	damage.radii.value = [destruction.crater_diameter_km / 2, destruction.fireball_radius_km, total, severe, light]
		.map((km) => km / EARTH_RADIUS_KM);
	damageMesh.visible = false;
	zoomAltitude = null;
	altitude = globeAltitude;

	target.copy(normal).multiplyScalar(EARTH_RADIUS);
	start.copy(target).addScaledVector(normal, Math.sin(angle)).addScaledVector(east, Math.cos(angle));

	// Real scale would be invisible: compressed so 100 m and 10 km are both recognisable
	meteorite.scale.setScalar(Math.min(0.15, 0.02 * Math.cbrt(diameter_m / 100)));
	deflected = deflection?.deflected ?? false;
	if (deflected) {
		// Fly past the northern edge of the globe, from one side of the screen to the other
		const north = new THREE.Vector3().crossVectors(normal, east);
		const flyby = north.multiplyScalar(0.55 + meteorite.scale.x);
		start.copy(flyby).addScaledVector(east, 1.5);
		target.copy(flyby).addScaledVector(east, -1.5);
	}
	meteorite.position.copy(start);
	meteorite.visible = true;
	progress = 0;
	progressPerSecond = velocity_kms * 0.03 / start.distanceTo(target);

	// Turn the impact point towards the camera
	earthMesh.rotation.set(lat, -lon - Math.PI / 2, 0);
	targetRotationX = 0;
	targetRotationY = 0;
}

function resize() {
	const { clientWidth, clientHeight } = canvas;
	renderer.setSize(clientWidth, clientHeight, false);
	camera.aspect = clientWidth / clientHeight;
	// Move back on portrait screens so the globe fits, staying inside the star sphere
	globeAltitude = Math.min(4.5, 2 / Math.min(1, camera.aspect)) - EARTH_RADIUS;
	camera.updateProjectionMatrix();
	needsRender = true;
}
new ResizeObserver(resize).observe(canvas);

let dragStart = null;
canvas.addEventListener('pointerdown', (event) => {
	canvas.setPointerCapture(event.pointerId);
	dragStart = { x: event.clientX, y: event.clientY };
});
canvas.addEventListener('pointermove', (event) => {
	if (!dragStart) return;
	targetRotationX = (event.clientX - dragStart.x) * dragFactor;
	targetRotationY = (event.clientY - dragStart.y) * dragFactor;
});
// Calls back with the coordinates of a click on the globe; drags do not count
export function onGlobeClick(callback) {
	canvas.addEventListener('pointerup', (event) => {
		if (!dragStart || Math.hypot(event.clientX - dragStart.x, event.clientY - dragStart.y) > 5) return;
		const { left, top, width, height } = canvas.getBoundingClientRect();
		const raycaster = new THREE.Raycaster();
		raycaster.setFromCamera(new THREE.Vector2(
			(event.clientX - left) / width * 2 - 1,
			1 - (event.clientY - top) / height * 2
		), camera);
		const [hit] = raycaster.intersectObject(earthMesh, false);
		if (!hit) return;
		callback(toLocation(earthMesh.worldToLocal(hit.point).normalize()));
	});
}
canvas.addEventListener('lostpointercapture', () => {
	dragStart = null;
	targetRotationX = 0.002; // Volver a rotación automática
	targetRotationY = 0;
});

let lastTime = 0;
renderer.setAnimationLoop((time) => {
	// Capped so the meteorite does not jump after the tab was hidden
	const delta = Math.min((time - lastTime) / 1000, 0.1);
	lastTime = time;

	const goal = Math.min(globeAltitude, zoomAltitude ?? globeAltitude);
	const flashing = damageMesh.visible && damage.time.value < 6;
	const rotating = Math.abs(targetRotationX) + Math.abs(targetRotationY) > 1e-6;
	if (!needsRender && !flashing && !rotating && progress === 1 && Math.abs(goal - altitude) < 1e-4) return;
	needsRender = false;

	altitude += (goal - altitude) * (1 - Math.exp(-2 * delta));
	camera.position.z = EARTH_RADIUS + altitude;

	// Slower when close, so dragging stays usable
	const closeness = altitude / globeAltitude;
	earthMesh.rotateOnWorldAxis(Y_AXIS, targetRotationX * closeness);
	earthMesh.rotateOnWorldAxis(X_AXIS, targetRotationY * closeness);
	targetRotationX *= slowingFactor;
	targetRotationY *= slowingFactor;

	if (progress < 1) {
		progress = Math.min(1, progress + progressPerSecond * delta);
		meteorite.position.lerpVectors(start, target, progress);
		meteorite.rotation.x += 0.05;
		meteorite.rotation.y += 0.03;
		if (progress === 1) {
			if (deflected) meteorite.visible = false;
			else explode();
		}
	}
	damage.time.value += delta;
	renderer.render(scene, camera);
});
