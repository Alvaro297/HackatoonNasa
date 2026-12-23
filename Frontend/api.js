// api.js - Conexión con el backend Flask
export async function callApi(body, signal) {
    const response = await fetch('/api/data', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
        signal
    });
    // The proxy answers with a non-JSON body when Flask is down
    const data = await response.json().catch(() => null);
    if (!response.ok || !data) {
        throw new Error(response.status === 429
            ? 'Límite de peticiones de la NASA alcanzado, prueba más tarde'
            : data?.error ?? `Backend no disponible (HTTP ${response.status})`);
    }
    return data;
}
