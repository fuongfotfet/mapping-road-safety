import requests
import math
import os
from dotenv import load_dotenv
from datetime import datetime

load_dotenv()

# ————————————————
# Hàm tính khoảng cách Haversine
def haversine_distance(lat1, lng1, lat2, lng2):
    """Tính khoảng cách giữa 2 điểm (đơn vị: mét)"""
    R = 6371000  # Bán kính Trái Đất (mét)
    
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lng2 - lng1)
    
    a = math.sin(delta_phi/2)**2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    
    return R * c

# ————————————————
# Thông số
CLIENT_TOKEN = os.getenv("MAPILARY")  # token Mapillary
CENTER_LAT = 20.991848
CENTER_LNG = 105.945138
RADIUS_DEG = 0.0005

# ————————————————
# Bounding box
min_lng = CENTER_LNG - RADIUS_DEG
min_lat = CENTER_LAT - RADIUS_DEG
max_lng = CENTER_LNG + RADIUS_DEG
max_lat = CENTER_LAT + RADIUS_DEG

# API
API_BASE = "https://graph.mapillary.com"
IMAGES_ENDPOINT = f"{API_BASE}/images"

params = {
    "fields": "id,computed_geometry",
    "bbox": f"{min_lng},{min_lat},{max_lng},{max_lat}"
}

headers = {
    "Authorization": f"OAuth {CLIENT_TOKEN}"
}

# ————————————————
# Gửi request
print("Đang tìm kiếm hình ảnh...")
response = requests.get(IMAGES_ENDPOINT, params=params, headers=headers)

# ————————————————
# Ghi kết quả ra file txt
output_file = "mapillary_output.txt"

closest_image = None
min_distance = float('inf')

with open(output_file, "w", encoding="utf-8") as f:
    f.write("MAPILLARY API DEBUG OUTPUT\n")
    f.write("=" * 50 + "\n")
    f.write(f"Time: {datetime.now()}\n")
    f.write(f"Status code: {response.status_code}\n\n")

    if response.status_code == 200:
        data = response.json()
        f.write("FULL JSON RESPONSE:\n")
        f.write("-" * 50 + "\n")
        f.write(str(data) + "\n\n")

        images = data.get("data", [])
        f.write(f"TOTAL IMAGES FOUND: {len(images)}\n\n")

        # Tìm ảnh gần nhất
        for i, img in enumerate(images, start=1):
            img_id = img.get("id")
            coords = img.get("computed_geometry", {}).get("coordinates", [])
            
            if len(coords) == 2:
                lng, lat = coords
                distance = haversine_distance(CENTER_LAT, CENTER_LNG, lat, lng)
                
                f.write(f"[{i}] Image ID: {img_id}\n")
                f.write(f"    Coordinates (lng, lat): {coords}\n")
                f.write(f"    Distance: {distance:.2f} meters\n\n")
                
                if distance < min_distance:
                    min_distance = distance
                    closest_image = {
                        "id": img_id,
                        "lat": lat,
                        "lng": lng,
                        "distance": distance
                    }
    else:
        f.write("REQUEST FAILED\n")
        f.write(response.text)

print(f"Output saved to: {output_file}")

# ————————————————
# Tải ảnh gần nhất
if closest_image:
    print(f"\n{'='*50}")
    print(f"Ảnh gần nhất:")
    print(f"  ID: {closest_image['id']}")
    print(f"  Tọa độ: ({closest_image['lat']:.6f}, {closest_image['lng']:.6f})")
    print(f"  Khoảng cách: {closest_image['distance']:.2f} mét")
    print(f"{'='*50}\n")
    
    # Lấy thông tin ảnh đầy đủ
    print("Đang lấy thông tin ảnh...")
    image_url = f"{API_BASE}/{closest_image['id']}"
    image_params = {
        "fields": "id,thumb_2048_url,thumb_original_url"
    }
    
    img_response = requests.get(image_url, params=image_params, headers=headers)
    
    if img_response.status_code == 200:
        img_data = img_response.json()
        download_url = img_data.get("thumb_2048_url") or img_data.get("thumb_original_url")
        
        if download_url:
            print(f"Đang tải ảnh từ: {download_url}")
            
            # Download ảnh
            img_download = requests.get(download_url, stream=True)
            
            if img_download.status_code == 200:
                filename = f"closest_image_{closest_image['id']}.jpg"
                with open(filename, "wb") as img_file:
                    for chunk in img_download.iter_content(chunk_size=8192):
                        img_file.write(chunk)
                
                print(f"✓ Đã tải ảnh thành công: {filename}")
            else:
                print(f"✗ Lỗi khi tải ảnh: {img_download.status_code}")
        else:
            print("✗ Không tìm thấy URL để tải ảnh")
    else:
        print(f"✗ Lỗi khi lấy thông tin ảnh: {img_response.status_code}")
else:
    print("\n✗ Không tìm thấy ảnh nào")