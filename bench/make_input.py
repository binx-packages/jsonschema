# Writes fleet.json: 500 made-up GPS provider profiles for Montreal and
# Quebec delivery fleets, the input of the "fleet" benchmarks (BinX and Go).
import json, random

random.seed(7)
cities = ["Montreal", "Quebec", "Laval", "Gatineau", "Longueuil", "Sherbrooke"]
postal = ["H2X 1Y4", "G1R 4P5", "H7N 5H9", "J8X 3X2", "J4K 2T5", "J1H 4A7"]
profiles = []
for i in range(500):
    c = random.randrange(len(cities))
    profiles.append({
        "provider": f"provider-{i:03d}",
        "city": cities[c],
        "postal_code": postal[c],
        "interval_s": random.choice([5, 10, 15, 30, 60]),
        "contact": f"dispatch{i}@fleet.example",
        "zone": {"lat": round(45.4 + random.random(), 5), "lon": round(-73.9 + random.random() * 2, 5)},
        "stops": [
            {"name": f"stop {j}", "lat": round(45.4 + random.random(), 5), "lon": round(-73.9 + random.random() * 2, 5)}
            for j in range(random.randrange(1, 6))
        ],
        "tags": random.sample(["food", "parcels", "pharmacy", "night", "refrigerated"], 2),
        "x-vendor": {"model": "T-100", "firmware": "2.4.1"},
    })
with open("fleet.json", "w") as f:
    json.dump({"fleet": "Montreal deliveries", "profiles": profiles}, f, indent=1)
