"""
src/tools/weather_lookup.py — DriClaw Weather Forecast Tool

Retorna previsão do tempo atual e próximos 7 dias usando Open-Meteo API (free).
Converte nome da cidade para coordenadas via OpenStreetMap Nominatim.

Workflow:
1. User: "Como está o tempo em São Paulo?"
2. Tool: Converte "São Paulo" → lat/lon
3. Tool: Chama Open-Meteo API
4. Retorna: Current + forecast (7 dias)
"""

import logging
from typing import Any, Optional

import aiohttp

from src.tools.base_tool import BaseTool

logger = logging.getLogger(__name__)

# APIs
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"


class WeatherLookupTool(BaseTool):
    """
    Ferramenta para consultar previsão do tempo.

    Usa:
    - Nominatim (OpenStreetMap) para geocoding (cidade → lat/lon)
    - Open-Meteo API para previsão (gratuita, sem API key)
    """

    def __init__(self):
        self.session: Optional[aiohttp.ClientSession] = None

    async def _get_session(self) -> aiohttp.ClientSession:
        """Reutiliza session HTTP para eficiência."""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
        return self.session

    @property
    def name(self) -> str:
        return "weather_lookup_tool"

    @property
    def description(self) -> str:
        return (
            "Consulta previsão do tempo atual e próximos 7 dias. "
            "Retorna: temperatura, umidade, precipitação, vento."
        )

    async def execute(
        self,
        user_id: str,
        city: str,
        country: str = "BR",
        **kwargs: Any,
    ) -> dict[str, Any]:
        """
        Executa consulta de tempo.

        Args:
            user_id: ID do usuário (para isolamento)
            city: Nome da cidade (ex: "São Paulo")
            country: Código país ISO (ex: "BR", "US")
            **kwargs: Parâmetros adicionais

        Returns:
            {
                "success": bool,
                "data": {
                    "city": str,
                    "coordinates": {"lat": float, "lon": float},
                    "current": {
                        "temperature": float,
                        "humidity": int,
                        "precipitation": float,
                        "weather_code": int,
                        "description": str,
                        "wind_speed": float
                    },
                    "forecast": [
                        {
                            "date": "2026-03-25",
                            "temp_max": float,
                            "temp_min": float,
                            "humidity": int,
                            "precipitation": float,
                            "weather_code": int,
                            "description": str
                        },
                        ...
                    ]
                },
                "message": str
            }
        """
        try:
            logger.info(f"[Weather] Consultando tempo para {city}, {country}")

            # Step 1: Geocoding via Nominatim
            coords = await self._geocode(city, country)
            if not coords:
                return {
                    "success": False,
                    "error": "Cidade não encontrada",
                    "message": f"Não consegui localizar '{city}'. Tente novamente com o nome completo.",
                }

            lat, lon = coords["lat"], coords["lon"]
            city_name = coords["name"]

            # Step 2: Fetching weather from Open-Meteo
            weather_data = await self._fetch_weather(lat, lon)
            if not weather_data:
                return {
                    "success": False,
                    "error": "API indisponível",
                    "message": "Não consegui consultar a previsão agora. Tente novamente.",
                }

            # Step 3: Parse current weather
            current = self._parse_current(weather_data)

            # Step 4: Parse forecast (next 7 days)
            forecast = self._parse_forecast(weather_data)

            logger.info(
                f"[Weather] Sucesso para {city_name}: "
                f"Temp atual {current['temperature']}°C"
            )

            return {
                "success": True,
                "data": {
                    "city": city_name,
                    "coordinates": {"lat": lat, "lon": lon},
                    "current": current,
                    "forecast": forecast,
                },
                "message": (
                    f"🌡️ {city_name}: {current['temperature']}°C, "
                    f"{current['description']}\n"
                    f"Umidade: {current['humidity']}% | "
                    f"Vento: {current['wind_speed']} km/h"
                ),
            }

        except Exception as e:
            logger.error(f"[Weather] Erro ao consultar: {str(e)}", exc_info=True)
            return {
                "success": False,
                "error": str(e),
                "message": "Erro ao consultar previsão do tempo.",
            }

    async def _geocode(
        self, city: str, country: str
    ) -> dict[str, Any] | None:
        """
        Converte nome da cidade para lat/lon via Nominatim.

        Returns: {"name": str, "lat": float, "lon": float} ou None se não encontrar
        """
        try:
            session = await self._get_session()

            headers = {
                "User-Agent": "DriClaw/1.0 (Open-source weather assistant; +https://github.com/driclaw)"
            }

            params = {
                "q": f"{city}, {country}",
                "format": "json",
                "limit": 1,
            }

            async with session.get(
                NOMINATIM_URL, params=params, headers=headers, timeout=aiohttp.ClientTimeout(total=10)
            ) as resp:
                if resp.status != 200:
                    logger.warning(f"[Weather] Nominatim error: {resp.status}")
                    return None

                results = await resp.json()
                if not results:
                    return None

                result = results[0]
                return {
                    "name": result.get("display_name", city),
                    "lat": float(result["lat"]),
                    "lon": float(result["lon"]),
                }

        except Exception as e:
            logger.error(f"[Weather] Geocoding error: {e}")
            return None

    async def _fetch_weather(self, lat: float, lon: float) -> dict | None:
        """
        Fetcha dados de previsão da Open-Meteo API.

        Parâmetros: temperature_2m, relative_humidity_2m, precipitation, weather_code, wind_speed_10m
        """
        try:
            session = await self._get_session()

            params = {
                "latitude": lat,
                "longitude": lon,
                "current": "temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m,precipitation",
                "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,weather_code,relative_humidity_2m_max",
                "timezone": "America/Sao_Paulo",
                "forecast_days": 7,
            }

            async with session.get(OPEN_METEO_URL, params=params) as resp:
                if resp.status != 200:
                    logger.warning(
                        f"[Weather] Open-Meteo error: {resp.status}"
                    )
                    return None

                return await resp.json()

        except Exception as e:
            logger.error(f"[Weather] Fetch weather error: {e}")
            return None

    def _parse_current(self, data: dict) -> dict[str, Any]:
        """Parse dados atuais de weather."""
        current = data.get("current", {})

        temp = current.get("temperature_2m", 0)
        humidity = current.get("relative_humidity_2m", 0)
        weather_code = current.get("weather_code", 0)
        wind_speed = current.get("wind_speed_10m", 0)
        precipitation = current.get("precipitation", 0)

        description = self._weather_code_to_description(weather_code)

        return {
            "temperature": round(temp, 1),
            "humidity": int(humidity),
            "precipitation": round(precipitation, 1),
            "weather_code": weather_code,
            "description": description,
            "wind_speed": round(wind_speed, 1),
        }

    def _parse_forecast(self, data: dict) -> list[dict[str, Any]]:
        """Parse previsão dos próximos 7 dias."""
        daily = data.get("daily", {})
        dates = daily.get("time", [])
        temps_max = daily.get("temperature_2m_max", [])
        temps_min = daily.get("temperature_2m_min", [])
        precipitation = daily.get("precipitation_sum", [])
        weather_codes = daily.get("weather_code", [])
        humidity_max = daily.get("relative_humidity_2m_max", [])

        forecast = []
        for i in range(len(dates)):
            weather_code = weather_codes[i] if i < len(weather_codes) else 0
            forecast.append(
                {
                    "date": dates[i],
                    "temp_max": round(temps_max[i], 1)
                    if i < len(temps_max)
                    else None,
                    "temp_min": round(temps_min[i], 1)
                    if i < len(temps_min)
                    else None,
                    "humidity": int(humidity_max[i])
                    if i < len(humidity_max)
                    else 0,
                    "precipitation": round(precipitation[i], 1)
                    if i < len(precipitation)
                    else 0,
                    "weather_code": weather_code,
                    "description": self._weather_code_to_description(
                        weather_code
                    ),
                }
            )

        return forecast

    def _weather_code_to_description(self, code: int) -> str:
        """
        Converte WMO Weather Code para descrição em português.

        Referência: https://www.open-meteo.com/en/docs
        """
        wmo_mapping = {
            0: "Céu limpo",
            1: "Céu limpo",
            2: "Parcialmente nublado",
            3: "Nublado",
            45: "Neblina",
            48: "Neblina com congelamento",
            51: "Chuvisco leve",
            53: "Chuvisco moderado",
            55: "Chuvisco intenso",
            61: "Chuva leve",
            63: "Chuva moderada",
            65: "Chuva intensa",
            71: "Nevasca leve",
            73: "Nevasca moderada",
            75: "Nevasca intensa",
            77: "Granizo",
            80: "Pancadas de chuva",
            81: "Pancadas de chuva moderada",
            82: "Pancadas de chuva intensa",
            85: "Pancadas de neve",
            86: "Pancadas de neve intensa",
            95: "Trovoada",
            96: "Trovoada com granizo",
            99: "Trovoada com granizo intenso",
        }
        return wmo_mapping.get(code, "Condição desconhecida")
