# HackatoonNasa
CASIOPEA


## Ejecutar

```sh
# Backend (http://127.0.0.1:5001). Sin NASA_API_KEY usa DEMO_KEY, con un límite muy bajo.
cd Backend && NASA_API_KEY=tu_clave ../venv/bin/python main.py
# Tests: ../venv/bin/python test_main.py

# Frontend (redirige /api al backend)
cd Frontend && npm install && npm run dev
```
