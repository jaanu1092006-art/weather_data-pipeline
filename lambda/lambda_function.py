import json
import os
import time
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed

import boto3
import requests

logger = logging.getLogger()
logger.setLevel(logging.INFO)

s3 = boto3.client('s3')

# --- Config ---
BUCKET_NAME = os.environ.get('WEATHER_S3_BUCKET', 'apii-weatherrr')

# Open-Meteo needs lat/lon, not city names -- no API key required.
CITIES = {
    "Kollam":     (8.8932, 76.6141),
    "Kochi":      (9.9312, 76.2673),
    "Bangalore":  (12.9716, 77.5946),
    "Delhi":      (28.6139, 77.2090),
    "Mumbai":     (19.0760, 72.8777),
    "Chennai":    (13.0827, 80.2707),
    "Kashmir":    (34.0837, 74.7973),   # Srinagar as representative point
    "Dehradun":   (30.3165, 78.0322),
    "Hyderabad":  (17.3850, 78.4867),
}

session = requests.Session()


def get_weather_data(city, lat, lon):
    """Fetch current weather for a city from Open-Meteo. Raises on any
    non-200 response or malformed payload instead of silently returning
    stale/bad data."""
    api_url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,wind_direction_10m,surface_pressure",
    }

    # Per-request timeout kept short so one slow city can't eat the whole
    # Lambda timeout budget by itself.
    response = session.get(api_url, params=params, timeout=5)

    if response.status_code != 200:
        raise Exception(
            f"Weather API error for {city}: "
            f"status={response.status_code}, body={response.text}"
        )

    data = response.json()

    # Defensive check: make sure the fields we need are actually present
    # before we trust this payload.
    try:
        current = data["current"]
        _ = current["temperature_2m"]
        _ = current["relative_humidity_2m"]
    except (KeyError, TypeError) as e:
        raise Exception(f"Unexpected payload shape for {city}: {data}") from e

    return data


def lambda_handler(event, context):
    records = []
    errors = []

    def fetch_one(city, lat, lon):
        data = get_weather_data(city, lat, lon)
        current = data['current']
        return {
            "city": city,
            "time": current.get("time"),
            "temperature": current.get("temperature_2m"),
            "humidity": current.get("relative_humidity_2m"),
            "wind_speed": current.get("wind_speed_10m"),
            "wind_dir": current.get("wind_direction_10m"),
            "pressure_mb": current.get("surface_pressure"),
            
        }

    # Fetch all cities concurrently instead of one-by-one.
    with ThreadPoolExecutor(max_workers=len(CITIES)) as executor:
        future_to_city = {
            executor.submit(fetch_one, city, lat, lon): city
            for city, (lat, lon) in CITIES.items()
        }
        for future in as_completed(future_to_city):
            city = future_to_city[future]
            try:
                record = future.result()
                records.append(record)
                logger.info(f"Fetched weather for {city}: {record}")
            except Exception as e:
                logger.error(f"Failed to fetch weather for {city}: {e}")
                errors.append({"city": city, "error": str(e)})

    if not records:
        logger.error(f"No weather data fetched this run. Errors: {errors}")
        return {
            "statusCode": 500,
            "body": json.dumps({"message": "All city fetches failed", "errors": errors})
        }

    # File name must match the Snowpipe COPY INTO pattern:
    #   PATTERN = 'weather-[0-9]{10}\\.json'
    epoch_ts = int(time.time())
    file_name = f"weather-{epoch_ts}.json"

    body = "\n".join(json.dumps(r) for r in records)

    s3.put_object(
        Bucket=BUCKET_NAME,
        Key=file_name,
        Body=body.encode("utf-8"),
        ContentType="application/json"
    )

    logger.info(f"Wrote {len(records)} records to s3://{BUCKET_NAME}/{file_name}")

    result = {
        "statusCode": 200,
        "body": json.dumps({
            "message": "Weather data written to S3",
            "file": file_name,
            "records_written": len(records),
            "errors": errors
        })
    }

    if errors:
        logger.warning(f"Completed with partial failures: {errors}")

    return result
