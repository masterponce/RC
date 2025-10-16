# api de consulta de paises --Oscar Ponce Nunez 15/10/2025
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import List, Optional, Set
import httpx
import asyncio
from collections import deque

app = FastAPI(title="World Countries API", version="1.0.0")

# Configuración de la API externa
BASE_URL = "https://restcountries.com/v3.1"
FIELDS = "name,capital,population,borders,region,languages,cca3"

# Modelos Pydantic
class CountryBasic(BaseModel):
    name: str
    cca3: str

class SearchRequest(BaseModel):
    minPopulation: Optional[int] = None
    maxPopulation: Optional[int] = None
    languages: Optional[List[str]] = None
    region: Optional[str] = None

# Funciones auxiliares
async def fetch_country_data(country_code: str) -> dict:
    """Obtiene datos de un país específico desde la API externa"""
    url = f"{BASE_URL}/alpha/{country_code}?fields={FIELDS}"
    async with httpx.AsyncClient() as client:
        response = await client.get(url)
        if response.status_code != 200:
            raise HTTPException(status_code=404, detail="Country not found")
        return response.json()[0]

async def fetch_region_countries(region: str) -> List[dict]:
    """Obtiene todos los países de una región específica"""
    url = f"{BASE_URL}/region/{region}?fields={FIELDS}"
    async with httpx.AsyncClient() as client:
        response = await client.get(url)
        if response.status_code != 200:
            raise HTTPException(status_code=404, detail="Region not found")
        return response.json()

async def fetch_all_countries() -> List[dict]:
    """Obtiene todos los países del mundo"""
    url = f"{BASE_URL}/all?fields={FIELDS}"
    async with httpx.AsyncClient() as client:
        response = await client.get(url)
        return response.json()

def get_country_name(country_data: dict) -> str:
    """Extrae el nombre común del país"""
    return country_data['name']['common']

def get_country_languages(country_data: dict) -> Set[str]:
    """Extrae los idiomas oficiales del país"""
    languages = country_data.get('languages', {})
    return set(languages.values()) if languages else set()

# Endpoints
@app.get("/countries/{code}/neighbors")
async def get_neighbors(code: str):
    # Obtener datos del país principal
    main_country = await fetch_country_data(code)
    main_name = get_country_name(main_country)
    main_population = main_country.get('population', 0)
    main_languages = get_country_languages(main_country)
    
    # Obtener códigos de países vecinos
    neighbor_codes = main_country.get('borders', [])
    
    # Obtener datos de los vecinos
    neighbors_data = await asyncio.gather(
        *[fetch_country_data(neighbor_code) for neighbor_code in neighbor_codes]
    )
    
    # Procesar información de vecinos
    neighbors = []
    shared_language_neighbors = []
    total_region_population = main_population
    
    for neighbor in neighbors_data:
        neighbor_name = get_country_name(neighbor)
        neighbor_population = neighbor.get('population', 0)
        neighbor_languages = get_country_languages(neighbor)
        
        # Agregar a lista general de vecinos
        neighbors.append({
            "name": neighbor_name,
            "capital": neighbor.get('capital', ['N/A'])[0],
            "population": neighbor_population
        })
        
        # Verificar si comparten idioma
        if main_languages.intersection(neighbor_languages):
            shared_language_neighbors.append(neighbor_name)
        
        total_region_population += neighbor_population
    
    return {
        "country": main_name,
        "neighbors": neighbors,
        "total_region_population": total_region_population,
        "shared_language_neighbors": shared_language_neighbors
    }

@app.get("/route")
async def get_route(from_code: str = Query(..., alias="from"), to_code: str = Query(..., alias="to")):
    # Obtener todos los países para construir el grafo
    all_countries = await fetch_all_countries()
    
    # Construir grafo de conexiones terrestres
    graph = {}
    country_data = {}
    
    for country in all_countries:
        cca3 = country['cca3']
        borders = country.get('borders', [])
        graph[cca3] = borders
        country_data[cca3] = get_country_name(country)
    
    # Verificar si los países existen
    if from_code not in graph or to_code not in graph:
        raise HTTPException(status_code=404, detail="One or both countries not found")
    
    # Algoritmo BFS para encontrar ruta más corta
    visited = set()
    queue = deque([(from_code, [from_code])])
    
    while queue:
        current, path = queue.popleft()
        
        if current == to_code:
            # Convertir códigos a nombres
            route_names = [country_data[code] for code in path]
            return {
                "exists": True,
                "route": route_names,
                "message": f"Land route exists from {country_data[from_code]} to {country_data[to_code]}"
            }
        
        if current not in visited:
            visited.add(current)
            for neighbor in graph[current]:
                if neighbor not in visited:
                    queue.append((neighbor, path + [neighbor]))
    
    return {
        "exists": False,
        "route": [],
        "message": f"No land route exists between {country_data[from_code]} and {country_data[to_code]}"
    }

@app.get("/regions/{region}/stats")
async def get_region_stats(region: str):
    countries = await fetch_region_countries(region)
    
    if not countries:
        raise HTTPException(status_code=404, detail="Region not found")
    
    total_countries = len(countries)
    total_population = sum(country.get('population', 0) for country in countries)
    avg_population = total_population / total_countries if total_countries > 0 else 0
    
    # Calcular idiomas únicos
    all_languages = set()
    for country in countries:
        languages = get_country_languages(country)
        all_languages.update(languages)
    
    # Obtener top 5 países por población
    sorted_countries = sorted(countries, key=lambda x: x.get('population', 0), reverse=True)
    top_countries = [
        {
            "name": get_country_name(country),
            "population": country.get('population', 0)
        }
        for country in sorted_countries[:5]
    ]
    
    return {
        "region": region,
        "total_countries": total_countries,
        "total_population": total_population,
        "average_population": round(avg_population, 2),
        "total_languages": len(all_languages),
        "top_5_most_populous": top_countries
    }

@app.post("/countries/search")
async def search_countries(search_params: SearchRequest):
    # Obtener todos los países
    all_countries = await fetch_all_countries()
    
    # Aplicar filtros
    filtered_countries = []
    
    for country in all_countries:
        # Filtro de región
        if search_params.region and country.get('region', '').lower() != search_params.region.lower():
            continue
        
        # Filtros de población
        population = country.get('population', 0)
        if search_params.minPopulation is not None and population < search_params.minPopulation:
            continue
        if search_params.maxPopulation is not None and population > search_params.maxPopulation:
            continue
        
        # Filtro de idiomas
        if search_params.languages:
            country_languages = get_country_languages(country)
            if not any(lang.lower() in [cl.lower() for cl in country_languages] for lang in search_params.languages):
                continue
        
        # Si pasa todos los filtros, agregar a resultados
        filtered_countries.append({
            "name": get_country_name(country),
            "cca3": country['cca3']
        })
    
    return {
        "total_results": len(filtered_countries),
        "countries": filtered_countries
    }

# Manejo de errores
@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.detail, "status_code": exc.status_code}
    )