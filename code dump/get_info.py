import requests
import os
from dotenv import load_dotenv
from datetime import datetime
import json

load_dotenv()

# =========================
# CONFIG
# =========================
IMAGE_ID = "1695297107826575"
CLIENT_TOKEN = os.getenv("MAPILARY")

API_URL = f"https://graph.mapillary.com/{IMAGE_ID}"

FIELDS = ",".join([
    "id",
    "geometry",
    "computed_geometry",
    "captured_at",
    "sequence",
    "altitude",
    "compass_angle",
    "is_pano",
    "quality_score",
    "thumb_256_url",
    "thumb_1024_url",
    "thumb_2048_url",
    "creator"
])

params = {
    "fields": FIELDS
}

headers = {
    "Authorization": f"OAuth {CLIENT_TOKEN}"
}

# =========================
# REQUEST
# =========================
response = requests.get(API_URL, params=params, headers=headers)

# =========================
# SAVE TO FILE
# =========================
output_file = "mapillary_image_1695297107826575.txt"

with open(output_file, "w", encoding="utf-8") as f:
    f.write("MAPILLARY IMAGE METADATA\n")
    f.write("=" * 60 + "\n")
    f.write(f"Image ID: {IMAGE_ID}\n")
    f.write(f"Time: {datetime.now()}\n")
    f.write(f"Status code: {response.status_code}\n\n")

    if response.status_code == 200:
        data = response.json()
        f.write("FULL JSON RESPONSE:\n")
        f.write("-" * 60 + "\n")
        f.write(json.dumps(data, indent=2))
    else:
        f.write("REQUEST FAILED\n")
        f.write(response.text)

print(f"Done. Output saved to: {output_file}")