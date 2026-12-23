// api.js - Conexión con el backend Flask
import { logCall } from './debug.js';

export async function callApi(body, signal) {
    const started = performance.now();
    const log = (status, response) => logCall({ request: body, response, status, ms: performance.now() - started });

    let response, data;
    try {
        response = await fetch('/api/data', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body),
            signal
        });
        // The proxy answers with a non-JSON body when Flask is down
        data = await response.json().catch(() => null);
        signal.throwIfAborted();
    } catch (error) {
        log(signal.aborted ? 'cancelada' : 'sin conexión');
        throw error;
    }
    log(response.status, data);
    if (!response.ok || !data) {
        throw new Error(response.status === 429
            ? 'Límite de peticiones de la NASA alcanzado, prueba más tarde'
            : data?.error ?? `Backend no disponible (HTTP ${response.status})`);
    }
    return data;
}
