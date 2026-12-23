# HackatoonNasa
CASIOPEA


## Ejecutar

```sh
# Preparación (una vez)
python3 -m venv venv && venv/bin/pip install -r Backend/requirements.txt
(cd Frontend && npm install)

# Backend (http://127.0.0.1:5001). Sin NASA_API_KEY usa DEMO_KEY, con un límite muy bajo.
cd Backend && NASA_API_KEY=tu_clave ../venv/bin/python main.py

# Frontend, en otra terminal (redirige /api al backend)
cd Frontend && npm run dev

# Tests
(cd Backend && ../venv/bin/python test_main.py)
(cd Frontend && npm test)
```
