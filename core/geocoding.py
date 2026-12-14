"""Búsqueda explícita de direcciones; no registra direcciones en la base de datos."""
import hashlib
import json
from math import isfinite
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.cache import cache


class GeocodingUnavailable(Exception):
    pass


def buscar_direccion(query):
    key = "direccion:" + hashlib.sha256(query.casefold().encode("utf-8")).hexdigest()
    cached = cache.get(key)
    if cached is not None:
        return cached
    params = urlencode({"q": query, "countrycode": "CL", "limit": 5,
                        "lat": -33.45, "lon": -70.65})
    endpoint = getattr(settings, "GEOCODING_URL", "https://photon.komoot.io/api/")
    request = Request(endpoint + "?" + params, headers={
        "User-Agent": "UBIMED-academic/1.0 (https://ubimed.vercel.app)",
        "Accept": "application/json",
    })
    try:
        with urlopen(request, timeout=8) as response:
            raw = response.read(131073)
        if len(raw) > 131072:
            raise ValueError("Respuesta excesiva")
        payload = json.loads(raw)
        if not isinstance(payload, dict) or not isinstance(payload.get("features"), list):
            raise ValueError("Respuesta inválida")
    except (OSError, ValueError, TypeError) as exc:
        raise GeocodingUnavailable() from exc

    results, seen = [], set()
    for feature in payload["features"][:20]:
        try:
            props = feature["properties"]
            if str(props.get("countrycode", "")).upper() != "CL":
                continue
            lon, lat = map(float, feature["geometry"]["coordinates"])
            if not (isfinite(lat) and isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180):
                continue
            street = " ".join(str(props.get(k) or "").strip() for k in ("street", "housenumber")).strip()
            parts = [street, props.get("name"), props.get("district"),
                     props.get("city"), props.get("state"), "Chile"]
            unique = []
            for part in parts:
                if isinstance(part, str) and part.strip() and part.strip() not in unique:
                    unique.append(part.strip())
            if len(unique) < 2:
                continue
            label = ", ".join(unique)[:250]
            identity = (label, round(lat, 4), round(lon, 4))
            if identity in seen:
                continue
            seen.add(identity)
            results.append({"label": label, "lat": lat, "lon": lon,
                            "aproximada": not bool(props.get("housenumber"))})
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
        if len(results) == 5:
            break
    cache.set(key, results, 60 * 60 * 6)
    return results
