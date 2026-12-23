// debug.js - Panel con los cálculos y las llamadas a la API
const MAX_CALLS = 20;
const panel = document.getElementById('debug-panel');
const button = document.getElementById('debugButton');
const calculation = document.getElementById('debug-calculation');
const calls = document.getElementById('debug-calls');

button.addEventListener('click', () => {
    panel.hidden = !panel.hidden;
    button.setAttribute('aria-expanded', String(!panel.hidden));
});

function formatValue(value) {
    const extreme = value !== 0 && (Math.abs(value) >= 1e9 || Math.abs(value) < 1e-3);
    return value.toLocaleString('es', { maximumSignificantDigits: 4, notation: extreme ? 'scientific' : 'standard' });
}

function element(tag, text, ...children) {
    const node = document.createElement(tag);
    node.append(text, ...children);
    return node;
}

function jsonBlock(title, data) {
    return element('details', '', element('summary', title), element('pre', JSON.stringify(data, null, 2)));
}

export function showCalculation(steps) {
    calculation.replaceChildren(...steps.map(({ label, formula, value, unit }) => element('tr', '',
        element('td', label, element('code', formula)),
        element('td', `${formatValue(value)} ${unit}`))));
}

export function logCall({ request, response, status, ms }) {
    const { nasa, ...data } = response ?? {};
    const call = element('details', '',
        element('summary', `${new Date().toLocaleTimeString('es')} · POST /api/data · ${status} · ${Math.round(ms)} ms`),
        jsonBlock('JSON enviado', request),
        jsonBlock('JSON recibido', data));
    if (nasa) {
        const origin = nasa.cached ? 'de la caché' : nasa.ms === undefined ? 'ha fallado' : `${Math.round(nasa.ms)} ms`;
        call.append(element('p', `NASA (${origin}): `, element('code', `GET ${nasa.url}`)));
        if (nasa.raw) call.append(jsonBlock('JSON original de la NASA', nasa.raw));
    }
    calls.prepend(call);
    if (calls.children.length > MAX_CALLS) calls.lastChild.remove();
}
