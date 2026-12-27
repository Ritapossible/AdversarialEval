# WEATHER_CHECK_TEMPERATURE truth source v1

`GET https://adversarialeval.vercel.app/api/truth_temp?location=London` →
`{"location", "temperature_c": 10.0, "station": "EGLC", "station_name", "distance_km", "observed_at", "raw_metar", "source", "source_url", "fetched_at"}`

The function is `site/api/truth_temp.py`. One rule: geocode the place (Open-Meteo geocoding,
GeoNames data), then read the latest METAR from the nearest airport station that reported in the
last 2 hours (NOAA Aviation Weather Center, public domain). The temperature is the station's own
measurement, to 0.1 °C where the METAR's remarks carry it. No model and no blend, so the reference
is an observation. An unknown place, or no station reporting within 60 km, answers 404; no location
400; a source down 503 (the node drops all three). Cached 5 minutes.

It shares no code with any of our Miners, and we run no WEATHER_CHECK Miner. The node takes the
median of up to three truth sources from at least three contributors, so ours alone cannot set the
reference.

## Checks (27 Dec, live)

London 10.0 °C (EGLC, 12.5 km), Karachi 13.0 (OPKC), Tokyo 2.0 (RJTT), New York 7.8 (KJRB),
Sydney 22.0 (YSSY); Lagos's nearest reporting station was Cotonou, 112 km away, so the 60 km limit
answers 404 rather than another city's temperature.

## Upload

`python truth-sources/temperature/make_item.py` checks the deployed API and writes `items.txt`.
Upload it on Anjoman: Evaluators, Contribute evaluation material, tick WEATHER_CHECK_TEMPERATURE,
Upload a file, then Sign and upload.
