// formulario.js - Une el panel, la API y el globo
import { callApi } from './api.js';
import { showCalculation } from './debug.js';
import { onGlobeClick, showGlobe, updateMeteorSimulation } from './main.js';

const form = document.getElementById('miFormulario');
const result = document.getElementById('simulation-result');
const destructionList = document.getElementById('destruction-list');
const globeButton = document.getElementById('globeButton');
const strategySelect = document.getElementById('strategySelect');
const mitigationOptions = document.getElementById('mitigation-options');
const presetNote = document.getElementById('preset-note');
const dateInput = document.getElementById('dateInput');
const status = document.getElementById('asteroid-status');
const list = document.getElementById('asteroid-list');

const format = (value) => value.toLocaleString('es', { maximumSignificantDigits: 3 });

const PRESETS = {
    chelyabinsk: {
        values: { diameter: 0.019, velocity: 15.4, angle: 18, latitude: 55.15, longitude: 61.41 },
        note: 'En realidad (2013): la explosión rompió cristales en toda la región y hubo unos 1500 heridos.'
    },
    tunguska: {
        values: { diameter: 0.06, velocity: 10, angle: 35, latitude: 60.9, longitude: 101.9 },
        note: 'En realidad (1908): arrasó unos 2000 km² de bosque en Siberia. Tamaño y velocidad son estimaciones.'
    },
    chicxulub: {
        values: { diameter: 12, velocity: 16.6, angle: 60, latitude: 21.3, longitude: -89.5 },
        note: 'En realidad (hace 66 millones de años): cráter de unos 180 km y extinción de los dinosaurios no avianos.'
    }
};

function fillForm(values) {
    for (const [name, value] of Object.entries(values)) {
        document.getElementById(`${name}Input`).value = Number(value.toPrecision(4));
    }
}

function updateStrategy() {
    // Disabled too, so a hidden invalid value cannot block the form
    mitigationOptions.hidden = mitigationOptions.disabled = strategySelect.value === 'none';
}

// Runs a request, aborting the previous one so a slow old answer never overwrites a new one
function latestOnly(output, task) {
    let controller;
    return async () => {
        controller?.abort();
        const { signal } = controller = new AbortController();
        output.textContent = 'Cargando…';
        try {
            await task(signal);
        } catch (error) {
            if (!signal.aborted) output.textContent = `Error: ${error.message}`;
        }
    };
}

function showDestruction({ airburst_altitude_km, crater_diameter_km, fireball_radius_km, seismic_magnitude, blast_radii_km }) {
    const rows = airburst_altitude_km === null
        ? [
            ['crater', `Cráter: ${format(crater_diameter_km)} km de diámetro`],
            ['fireball', `Bola de fuego: ${format(fireball_radius_km)} km de radio`],
            ['', `Terremoto: magnitud ${seismic_magnitude.toFixed(1)}`]
        ]
        : [['', `Explota en el aire a ${format(airburst_altitude_km)} km de altura, sin cráter`]];
    const zones = [
        ['total', 'Destrucción total'],
        ['severe', 'Derrumbe de edificios'],
        ['light', 'Cristales rotos']
    ].filter(([level]) => blast_radii_km[level] > 0)
        .map(([level, label]) => [level, `${label}: ${format(blast_radii_km[level])} km de radio`]);
    if (!zones.length) zones.push(['', 'El modelo no estima daños en el suelo, aunque podrían romperse cristales']);

    destructionList.replaceChildren(...[...rows, ...zones].map(([level, text]) => {
        const row = document.createElement('li');
        row.className = level;
        row.textContent = text;
        return row;
    }));
    globeButton.hidden = false;
}

function showDeflection({ may_fragment, deflected, displacement_km, required_km, flyby_altitude_km, spacecraft_needed }) {
    const row = document.createElement('li');
    if (deflected) {
        row.textContent = `✓ ¡Desviado! Pasa a ${format(flyby_altitude_km)} km de la superficie`;
    } else {
        row.textContent = `✗ No basta: se desvía ${format(displacement_km)} km y hacen falta ${format(required_km)} km. `
            + (spacecraft_needed ? `Naves necesarias con ese plazo: ${spacecraft_needed.toLocaleString('es')}` : 'Hace falta actuar con antelación');
    }
    if (may_fragment) row.textContent += '. Ojo: con un asteroide tan pequeño, el golpe probablemente lo rompería';
    destructionList.prepend(row);
}

const simulate = latestOnly(result, async (signal) => {
    destructionList.replaceChildren();
    presetNote.textContent = '';
    globeButton.hidden = true;
    // Empty inputs go as null and the backend applies its defaults
    const read = (id) => {
        const value = document.getElementById(id).valueAsNumber;
        return Number.isNaN(value) ? null : value;
    };
    const diameterKm = read('diameterInput');
    const { meteors: [meteor] } = await callApi({
        invented: true,
        diameter_m: diameterKm === null ? null : diameterKm * 1000,
        velocity_kms: read('velocityInput'),
        impact_angle_deg: read('angleInput'),
        latitude: read('latitudeInput'),
        longitude: read('longitudeInput'),
        mitigation: strategySelect.value === 'none' ? null : {
            strategy: strategySelect.value,
            years: read('yearsInput'),
            spacecraft: read('spacecraftInput')
        }
    }, signal);
    updateMeteorSimulation(meteor);
    showCalculation(meteor.calculation);
    if (!meteor.deflection?.deflected) showDestruction(meteor.destruction);
    if (meteor.deflection) showDeflection(meteor.deflection);
    result.textContent = `Energía: ${format(meteor.estimated_energy_megatons)} Mt · `
        + `${format(meteor.diameter_m)} m, choca a ${format(meteor.impact_velocity_kms)} km/s, ${format(meteor.impact_angle_deg)}°`;
});

function createItem(meteor) {
    const diameterM = (meteor.size_m.min + meteor.size_m.max) / 2;
    const item = document.createElement('button');
    item.type = 'button';
    item.className = 'asteroid-item';
    item.classList.toggle('hazardous', meteor.is_hazardous);

    const title = document.createElement('h4');
    title.textContent = meteor.name + (meteor.is_hazardous ? ' ⚠ Peligroso' : '');
    const details = document.createElement('p');
    details.textContent = `${format(diameterM)} m · ${format(meteor.velocity_km_s)} km/s · ${format(meteor.estimated_energy_megatons)} Mt`;
    const distance = document.createElement('p');
    distance.textContent = `Pasa a ${format(meteor.miss_distance_km)} km`;
    item.append(title, details, distance);

    item.addEventListener('click', () => {
        fillForm({ diameter: diameterM / 1000, velocity: meteor.velocity_km_s });
        form.requestSubmit();
    });
    return item;
}

const loadAsteroids = latestOnly(status, async (signal) => {
    list.replaceChildren();
    const date = dateInput.value;
    const data = await callApi({ start_date: date, end_date: date }, signal);
    // Without a close approach there is no speed, so nothing to simulate
    list.replaceChildren(...data.meteors.filter((meteor) => meteor.velocity_km_s !== null).map(createItem));
    status.textContent = `${data.total_meteors} asteroides, ${data.hazardous_count} peligrosos`;
});

globeButton.addEventListener('click', showGlobe);
strategySelect.addEventListener('change', updateStrategy);
onGlobeClick((location) => {
    fillForm(location);
    form.requestSubmit();
});
for (const button of document.querySelectorAll('[data-preset]')) {
    button.addEventListener('click', () => {
        const { values, note } = PRESETS[button.dataset.preset];
        fillForm(values);
        strategySelect.value = 'none';
        updateStrategy();
        form.requestSubmit();
        presetNote.textContent = note;
    });
}
form.addEventListener('submit', (event) => {
    event.preventDefault();
    simulate();
});
dateInput.addEventListener('change', () => {
    if (dateInput.value) loadAsteroids();
});

dateInput.value = new Date().toLocaleDateString('sv'); // local date as YYYY-MM-DD
await loadAsteroids();
// Unless the user already launched a simulation while the list was loading
if (!result.textContent) list.querySelector('button')?.click();
