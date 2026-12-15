# Bquick Geolocation

Technical helpers for reverse geocoding and future location-related logic.

## Dependencies

- **base**
- **queue_job** (for modules that enqueue background work; this module itself only exposes API helpers)

Python: **requests** (same as `queue_job`).

## Reverse geocoding

Abstract model **`bquick.geolocation`** exposes **`reverse_geocode(latitude, longitude, …)`**, which uses the company **Map Provider**:

| Provider | Behaviour |
|----------|-----------|
| OpenStreetMap (Leaflet) | Nominatim reverse |
| Google Maps | Geocoding reverse **+ Places** (business / factory name) |

Return keys include `display_name`, `city`, `country_name`, `location_type`, and for Google also `place_name` / `place_id`.

### Google Maps (Geocoding + Places)

Flow for `reverse_geocode_google`:

1. `GET …/geocode/json?latlng=…`
2. Prefer POI / establishment over bare `route` (avoids storing **Unnamed Road**)
3. **Places Details** on the Geocoding `place_id` (e.g. `ChIJ…`) → business `name`
4. If Details fails → **Nearby Search** (`radius=75m`, `type=establishment`)
5. Compose display as `Place Name, Ashulia, Bangladesh` (not Plus Code / Unnamed Road)

Enable in Google Cloud for the company API key:

- Geocoding API
- **Places API** (Place Details + Nearby Search)

Configure the key under **Settings → Companies → Maps**.

### Nominatim

- **`reverse_geocode_nominatim(latitude, longitude, timeout=15)`** — OpenStreetMap public Nominatim reverse endpoint.

#### User-Agent (required by Nominatim)

Headers must identify your application. Behaviour:

1. If **`ir.config_parameter`** key **`bquick_geolocation.nominatim_user_agent`** is set (non-empty), that value is used.
2. Otherwise the default is built from **`env.company`**: **`Company Name (company@email)`** using the company’s linked email; if email is missing, **company name only** is used.

Set the company **name** and **email** under **Settings → Companies** so the fallback is valid. For production compliance with [Nominatim usage policy](https://operations.osmfoundation.org/policies/nominatim/), prefer a stable, identifiable string and respect rate limits (e.g. **~1 request per second** aggregate for the public instance).

### Used by

- **`customer_visit_plan`** / employee movement (Odoo 13) — queue jobs to resolve coordinates into addresses
- **`bquick_hr_attendance_api`** — check-in/out localisation on HRMS

## Operational notes

- For the public Nominatim instance, keep concurrency low and prefer running geocoding jobs serially (e.g. `root:1`) unless you operate a private geocoder or add caching.
- Google Places adds one extra HTTP call per reverse geocode when a POI `place_id` is present (or Nearby as fallback).
