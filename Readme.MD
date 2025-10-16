# Geographic Analysis API

API REST para análisis geográfico utilizando datos de REST Countries.

## Endpoints

1. **Análisis de Vecindad**
   - `GET /countries/{code}/neighbors`
   - Obtiene información sobre países vecinos

2. **Rutas Terrestres**
   - `GET /route?from={code}&to={code}`
   - Encuentra la ruta terrestre más corta entre países

3. **Estadísticas Regionales**
   - `GET /regions/{region}/stats`
   - Proporciona estadísticas agregadas por región

4. **Búsqueda Avanzada**
   - `POST /countries/search`
   - Busca países con múltiples filtros

## Ejecutar con Docker

1. Construir la imagen:
```bash
docker build -t geo-analysis-api .