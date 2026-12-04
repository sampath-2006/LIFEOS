"""Google Maps Places API adapter for appointment & venue discovery (FR-PA-13, §4.2)."""

import httpx

from app.config import get_settings
from app.integrations.base import PlaceCandidate, ProviderIntegrationError

PLACES_SEARCH_URL = "https://places.googleapis.com/v1/places:searchText"
_PLACES_FIELD_MASK = (
    "places.id,places.displayName,places.formattedAddress,places.primaryType,places.rating,"
    "places.websiteUri"
)


class GoogleMapsPlacesAdapter:
    """Async Google Maps Places Text Search adapter with minimal field masks."""

    def __init__(
        self, *, api_key: str | None = None, http_client: httpx.AsyncClient | None = None
    ) -> None:
        self._api_key = api_key
        self._http_client = http_client

    async def search_places(self, *, query: str, max_results: int = 5) -> list[PlaceCandidate]:
        """Discover relevant venues/providers matching ``query``."""
        settings = get_settings()
        key = self._api_key or (
            settings.google_maps_api_key.get_secret_value()
            if settings.google_maps_api_key
            else None
        )
        if not key:
            raise ProviderIntegrationError(
                "GOOGLE_MAPS_API_KEY is not configured on the backend.",
                error_category="unconfigured",
            )

        headers = {
            "Content-Type": "application/json",
            "X-Goog-Api-Key": key,
            "X-Goog-FieldMask": _PLACES_FIELD_MASK,
        }
        payload = {"textQuery": query, "maxResultCount": max(1, min(max_results, 10))}

        async def _post(client: httpx.AsyncClient) -> httpx.Response:
            return await client.post(PLACES_SEARCH_URL, headers=headers, json=payload)

        try:
            if self._http_client is not None:
                resp = await _post(self._http_client)
            else:
                async with httpx.AsyncClient(
                    timeout=settings.external_http_timeout_seconds
                ) as client:
                    resp = await _post(client)
        except httpx.HTTPError as exc:
            raise ProviderIntegrationError(
                "Google Maps Places network error.", error_category="provider_unavailable"
            ) from exc

        if resp.status_code >= 400:
            raise ProviderIntegrationError(
                f"Google Maps Places API error (HTTP {resp.status_code}).",
                error_category="rate_limit" if resp.status_code == 429 else "provider_unavailable",
                status_code=resp.status_code,
            )

        places = resp.json().get("places", [])
        candidates: list[PlaceCandidate] = []
        for item in places:
            display_name = item.get("displayName", {})
            name = (
                display_name.get("text")
                if isinstance(display_name, dict)
                else str(display_name or "Unknown venue")
            )
            candidates.append(
                PlaceCandidate(
                    place_id=str(item.get("id") or ""),
                    name=str(name),
                    formatted_address=str(item.get("formattedAddress") or ""),
                    category=item.get("primaryType"),
                    rating=float(item["rating"]) if item.get("rating") is not None else None,
                    website_uri=item.get("websiteUri"),
                )
            )
        return candidates
