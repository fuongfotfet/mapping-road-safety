#!/usr/bin/env python3
"""
Full Road Safety Pipeline
Input: Raw CSV files (Location.csv, Accelerometer.csv)
Output: Interactive 3D Mapbox visualization with Mapillary street views

Combines:
- Vibration data processing
- Mapillary API image collection
- 3D waveform visualization
- Sliding sidebar with street view
"""

import pandas as pd
import numpy as np
import requests
import json
import os
import time
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()
MAPILLARY_ACCESS_TOKEN = os.getenv('MAPILARY')
MAPBOX_TOKEN = os.getenv('MAPBOX_TOKEN', 'YOUR_MAPBOX_TOKEN_HERE')


class MapillaryImageCollector:
    """Collect images from Mapillary API"""
    
    def __init__(self, access_token):
        self.access_token = access_token
        self.base_url = "https://graph.mapillary.com"
        self.session = requests.Session()
        self.session.headers.update({
            'Authorization': f'OAuth {access_token}'
        })
        
    def search_images(self, lat, lon, radius=10, limit_regular=3, limit_pano=3, target_user_id="1697992550773727"):
        """
        Search for images near a location
        PRIORITY: hn_front_1 if within 5m, then closest available
        """
        endpoint = f"{self.base_url}/images"
        
        # Create bounding box
        lat_offset = (radius / 111000)
        lon_offset = (radius / (111000 * np.cos(np.radians(lat))))
        
        min_lng = lon - lon_offset
        min_lat = lat - lat_offset
        max_lng = lon + lon_offset
        max_lat = lat + lat_offset
        
        bbox = f"{min_lng},{min_lat},{max_lng},{max_lat}"
        
        params = {
            'fields': 'id,thumb_1024_url,thumb_2048_url,computed_geometry,captured_at,compass_angle,sequence,is_pano,creator',
            'bbox': bbox,
            'limit': 500
        }
        
        # Retry logic with exponential backoff
        max_retries = 3
        all_images = []
        
        for attempt in range(max_retries):
            try:
                timeout = 30 + (attempt * 15)
                response = self.session.get(endpoint, params=params, timeout=timeout)
                response.raise_for_status()
                data = response.json()
                all_images = data.get('data', [])
                break
            except requests.exceptions.Timeout as e:
                if attempt < max_retries - 1:
                    wait_time = 2 ** attempt
                    print(f"     ⏱️  Timeout (attempt {attempt + 1}/{max_retries}), retrying in {wait_time}s...")
                    time.sleep(wait_time)
                else:
                    print(f"     ❌ Timeout after {max_retries} attempts")
                    return []
            except requests.exceptions.RequestException as e:
                print(f"     ❌ Error fetching images: {e}")
                return []
        
        if len(all_images) > 0:
            print(f"     ✓ Found {len(all_images)} total images in bbox")
        else:
            print(f"     ⚠️  No images found in bbox")
            return []
        
        # Calculate distance for ALL images
        for img in all_images:
            coords = img.get('computed_geometry', {}).get('coordinates', [None, None])
            if len(coords) == 2 and coords[0] is not None:
                img_lon, img_lat = coords
                img['distance'] = self._calculate_distance(lat, lon, img_lat, img_lon)
            else:
                img['distance'] = float('inf')
            
            # Parse timestamp
            captured_at = img.get('captured_at', 0)
            if isinstance(captured_at, int):
                img['captured_at'] = datetime.fromtimestamp(captured_at / 1000).strftime('%Y-%m-%d %H:%M:%S')
            else:
                img['captured_at'] = str(captured_at)
        
        # Sort by distance
        all_images.sort(key=lambda x: x.get('distance', float('inf')))
        
        # Separate into regular and 360° images
        regular_images = []
        pano_images = []
        
        for img in all_images:
            is_pano = img.get('is_pano', False)
            if is_pano:
                pano_images.append(img)
            else:
                regular_images.append(img)
        
        print(f"     Regular images: {len(regular_images)}, 360° images: {len(pano_images)}")
        
        # Select regular images: Prioritize hn_front_1 within 5m
        selected_regular = []
        hn_front_close = []
        other_regular = []
        
        for img in regular_images:
            creator_id = img.get('creator', {}).get('id', '')
            distance = img.get('distance', 0)
            
            if creator_id == target_user_id and distance <= 5:
                hn_front_close.append(img)
            else:
                other_regular.append(img)
        
        hn_front_close.sort(key=lambda x: x.get('distance', float('inf')))
        other_regular.sort(key=lambda x: x.get('distance', float('inf')))
        
        selected_regular = hn_front_close[:limit_regular]
        if len(selected_regular) < limit_regular:
            needed = limit_regular - len(selected_regular)
            selected_regular.extend(other_regular[:needed])
        
        # Select 360° images: closest first
        selected_pano = pano_images[:limit_pano]
        
        # Combine results
        selected_images = selected_regular + selected_pano
        
        if selected_images:
            print(f"     Selected {len(selected_images)} images ({len(selected_regular)} regular + {len(selected_pano)} 360°):")
            for i, img in enumerate(selected_images, 1):
                creator_name = img.get('creator', {}).get('username', 'unknown')
                distance = img.get('distance', 0)
                is_pano = img.get('is_pano', False)
                is_hn_front = img.get('creator', {}).get('id', '') == target_user_id
                
                icon = "⭐" if is_hn_front else "🌐" if is_pano else "📍"
                type_str = "🌐 360°" if is_pano else "📷"
                print(f"       {icon} {i}. {distance:.1f}m {type_str} by {creator_name}")
        
        return selected_images
    
    def _calculate_distance(self, lat1, lon1, lat2, lon2):
        """Calculate distance using Haversine formula"""
        R = 6371000
        phi1 = np.radians(lat1)
        phi2 = np.radians(lat2)
        delta_phi = np.radians(lat2 - lat1)
        delta_lambda = np.radians(lon2 - lon1)
        
        a = np.sin(delta_phi/2)**2 + np.cos(phi1) * np.cos(phi2) * np.sin(delta_lambda/2)**2
        c = 2 * np.arctan2(np.sqrt(a), np.sqrt(1-a))
        
        return R * c


def load_and_process_vibration_data(location_file, accelerometer_file):
    """Load and process vibration data from raw CSV files"""
    print("📊 Loading vibration and accelerometer data...")
    
    # Load raw data
    location_df = pd.read_csv(location_file)
    accel_df = pd.read_csv(accelerometer_file)
    
    # Calculate vibration intensity
    accel_df['magnitude'] = np.sqrt(
        accel_df['x']**2 + 
        accel_df['y']**2 + 
        accel_df['z']**2
    )
    accel_df['vibration'] = accel_df['magnitude'].rolling(window=10, center=True).std()
    accel_df['vibration'] = accel_df['vibration'].fillna(accel_df['vibration'].mean())
    
    # Merge with location data
    merged_data = []
    for idx, loc_row in location_df.iterrows():
        loc_time = loc_row['time']
        time_window = 500000000  # 0.5 seconds
        
        mask = (accel_df['time'] >= loc_time - time_window) & \
               (accel_df['time'] <= loc_time + time_window)
        accel_subset = accel_df[mask]
        
        if len(accel_subset) > 0:
            avg_vibration = accel_subset['vibration'].mean()
            
            # Store raw accelerometer data for signal visualization
            accel_signals = {
                'x': accel_subset['x'].tolist(),
                'y': accel_subset['y'].tolist(),
                'z': accel_subset['z'].tolist(),
                'time_offset': (accel_subset['time'] - loc_time).tolist()
            }
            
            merged_data.append({
                'latitude': loc_row['latitude'],
                'longitude': loc_row['longitude'],
                'vibration': avg_vibration,
                'speed': loc_row['speed'],
                'time': loc_row['seconds_elapsed'],
                'index': idx,
                'accel_signals': accel_signals
            })
    
    merged_df = pd.DataFrame(merged_data)
    
    # Normalize vibration
    min_vib = merged_df['vibration'].min()
    max_vib = merged_df['vibration'].max()
    merged_df['vibration_norm'] = (merged_df['vibration'] - min_vib) / (max_vib - min_vib)
    
    print(f"✓ Loaded {len(merged_df)} location points with vibration and signal data")
    return merged_df


def collect_mapillary_images(collector, full_locations_df, high_vib_locations_df, radius=10, images_regular=3, images_pano=3):
    """
    Collect Mapillary images for high vibration locations with lookback strategy
    """
    print(f"\n{'='*70}")
    print("COLLECTING MAPILLARY IMAGES")
    print(f"{'='*70}\n")
    print(f"Priority: hn_front_1 within 5m, then closest available")
    print(f"Strategy: {images_regular} regular + {images_pano} 360° images per point")
    print(f"Search radius: {radius}m (bbox: {radius*2}m x {radius*2}m)\n")
    
    all_images_data = []
    locations_with_images = 0
    processed_count = 0
    
    for idx, row in high_vib_locations_df.iterrows():
        processed_count += 1
        vibration_lat = row['latitude']
        vibration_lon = row['longitude']
        vibration = row['vibration']
        
        print(f"\n[{processed_count}/{len(high_vib_locations_df)}] High vibration point: ({vibration_lat:.6f}, {vibration_lon:.6f})")
        print(f"   Vibration: {vibration:.4f} | Normalized: {row['vibration_norm']:.2f}")
        
        # Look back 2 points (front-facing camera)
        lookback_points = 2
        search_idx = idx - lookback_points
        
        if search_idx < 0:
            print(f"   ⚠️  Cannot look back {lookback_points} points (too early in route), skipping...")
            continue
        
        # Get coordinates of the lookback point
        lookback_row = full_locations_df.loc[search_idx]
        search_lat = lookback_row['latitude']
        search_lon = lookback_row['longitude']
        
        print(f"   🔙 Looking back {lookback_points} points to index {search_idx}: ({search_lat:.6f}, {search_lon:.6f})")
        
        # Search for images
        images = collector.search_images(search_lat, search_lon, radius=radius, limit_regular=images_regular, limit_pano=images_pano)
        
        if not images:
            print(f"   ❌ No matching images found within {radius}m radius")
            continue
        
        locations_with_images += 1
        
        # Process each image
        for image_data in images:
            image_id = image_data.get('id')
            thumb_url = image_data.get('thumb_2048_url') or image_data.get('thumb_1024_url')
            is_pano = image_data.get('is_pano', False)
            distance = image_data.get('distance', 0)
            creator = image_data.get('creator', {})
            
            computed_coords = image_data.get('computed_geometry', {}).get('coordinates', [None, None])
            if len(computed_coords) == 2:
                img_lon, img_lat = computed_coords
            else:
                img_lon, img_lat = search_lon, search_lat
            
            all_images_data.append({
                'location_index': idx,
                'vibration_point_lat': vibration_lat,
                'vibration_point_lon': vibration_lon,
                'search_point_lat': search_lat,
                'search_point_lon': search_lon,
                'lookback_points': lookback_points,
                'vibration_value': vibration,
                'vibration_normalized': row['vibration_norm'],
                'image_id': image_id,
                'image_lat': img_lat,
                'image_lon': img_lon,
                'captured_at': image_data.get('captured_at'),
                'compass_angle': image_data.get('compass_angle'),
                'viewer_url': f"https://www.mapillary.com/app/?pKey={image_id}",
                'thumb_url': thumb_url,
                'is_pano': is_pano,
                'distance_meters': round(distance, 1),
                'creator_username': creator.get('username', 'unknown'),
                'creator_id': creator.get('id', '')
            })
        
        # Rate limiting
        time.sleep(1.5)
    
    print(f"\n{'='*70}")
    print(f"COLLECTION COMPLETE")
    print(f"{'='*70}")
    print(f"Locations with images: {locations_with_images}/{len(high_vib_locations_df)}")
    print(f"Total images collected: {len(all_images_data)}")
    
    if all_images_data:
        metadata_df = pd.DataFrame(all_images_data)
        hn_front_count = len(metadata_df[metadata_df['creator_id'] == "1697992550773727"])
        pano_count = metadata_df['is_pano'].sum()
        print(f"  👤 hn_front_1 images: {hn_front_count}")
        print(f"  🌐 360° images: {pano_count}")
        print(f"  📏 Average distance: {metadata_df['distance_meters'].mean():.1f}m")
        
        return metadata_df
    
    return None


def get_color_for_vibration(vibration_norm):
    """Get color based on vibration intensity"""
    if vibration_norm < 0.2:
        return '#00ff00'
    elif vibration_norm < 0.4:
        return '#7fff00'
    elif vibration_norm < 0.6:
        return '#ffff00'
    elif vibration_norm < 0.8:
        return '#ff8c00'
    else:
        return '#ff0000'


def create_waveform_along_route(vibration_df):
    """Create waveform visualization along the route"""
    waveform_features = []
    
    amplitude_scale = 0.0002
    
    for i in range(len(vibration_df) - 1):
        row = vibration_df.iloc[i]
        next_row = vibration_df.iloc[i + 1]
        
        lat1, lon1 = row['latitude'], row['longitude']
        lat2, lon2 = next_row['latitude'], next_row['longitude']
        vibration_norm = row['vibration_norm']
        
        dx = lon2 - lon1
        dy = lat2 - lat1
        length = np.sqrt(dx**2 + dy**2)
        
        if length < 0.000001:
            continue
        
        perp_x = -dy / length
        perp_y = dx / length
        
        num_points = 10
        coordinates = []
        
        for j in range(num_points + 1):
            t = j / num_points
            base_lat = lat1 + t * (lat2 - lat1)
            base_lon = lon1 + t * (lon2 - lon1)
            
            amplitude = vibration_norm * amplitude_scale
            wave_offset = amplitude * np.sin(t * np.pi * 4)
            
            wave_lat = base_lat + wave_offset * perp_y
            wave_lon = base_lon + wave_offset * perp_x
            
            coordinates.append([wave_lon, wave_lat])
        
        feature = {
            'type': 'Feature',
            'geometry': {
                'type': 'LineString',
                'coordinates': coordinates
            },
            'properties': {
                'vibration': float(row['vibration']),
                'vibration_norm': float(vibration_norm),
                'color': get_color_for_vibration(vibration_norm),
                'index': int(row['index']),
                'speed': float(row['speed']) if pd.notna(row['speed']) else 0,
                'accel_signals': row['accel_signals']
            }
        }
        waveform_features.append(feature)
    
    return waveform_features


def generate_3d_visualization(vibration_df, metadata_df, output_file='mapbox_3d_visualization.html'):
    """Generate Leaflet visualization with waveforms and sliding sidebar"""
    print("\n🗺️  Generating Leaflet visualization with waveforms...")
    
    center_lat = vibration_df['latitude'].mean()
    center_lon = vibration_df['longitude'].mean()
    
    print("   📶 Creating waveform patterns...")
    waveform_features = create_waveform_along_route(vibration_df)
    
    # Vibration points (transparent but clickable)
    vibration_features = []
    for idx, row in vibration_df.iterrows():
        vibration_features.append({
            'lat': float(row['latitude']),
            'lon': float(row['longitude']),
            'vibration': float(row['vibration']),
            'vibration_norm': float(row['vibration_norm']),
            'speed': float(row['speed']) if pd.notna(row['speed']) else 0,
            'time': float(row['time']),
            'index': int(row['index']),
            'color': get_color_for_vibration(row['vibration_norm']),
            'accel_signals': row['accel_signals']
        })
    
    print(f"   ✓ Created {len(vibration_features)} vibration points")
    
    # Camera features from metadata
    camera_features = []
    if metadata_df is not None and len(metadata_df) > 0:
        for idx, row in metadata_df.iterrows():
            if pd.notna(row['image_lat']) and pd.notna(row['image_lon']):
                camera_features.append({
                    'lat': float(row['image_lat']),
                    'lon': float(row['image_lon']),
                    'search_lat': float(row['search_point_lat']),
                    'search_lon': float(row['search_point_lon']),
                    'image_id': row['image_id'],
                    'captured_at': str(row['captured_at']),
                    'creator_username': row['creator_username'],
                    'creator_id': row.get('creator_id', ''),
                    'is_pano': bool(row['is_pano']),
                    'distance': float(row['distance_meters']),
                    'vibration': float(row['vibration_value']),
                    'vibration_lat': float(row['vibration_point_lat']),
                    'vibration_lon': float(row['vibration_point_lon']),
                    'thumb_url': row.get('thumb_url', ''),
                    'compass_angle': row.get('compass_angle', 0)
                })
        print(f"   ✓ Created {len(camera_features)} camera markers")
    
    # Convert waveform features to Leaflet polylines
    waveform_lines = []
    for feat in waveform_features:
        coords = feat['geometry']['coordinates']
        # Convert [lon, lat] to [lat, lon] for Leaflet
        leaflet_coords = [[c[1], c[0]] for c in coords]
        waveform_lines.append({
            'coords': leaflet_coords,
            'color': feat['properties']['color'],
            'vibration': feat['properties']['vibration'],
            'vibration_norm': feat['properties']['vibration_norm'],
            'index': feat['properties']['index'],
            'accel_signals': feat['properties']['accel_signals']
        })
    
    print(f"   ✓ Created {len(waveform_lines)} waveform segments")
    
    # Generate HTML with Leaflet (giống collect_mapillary_images.py)
    html_content = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>Road Safety - Vibration Visualization</title>
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
    <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
    <script src='https://cdn.plot.ly/plotly-2.27.0.min.js'></script>
    <style>
        body {{ margin: 0; padding: 0; font-family: 'Segoe UI', sans-serif; }}
        #map {{ position: absolute; top: 0; bottom: 0; width: 100%; }}
        
        /* Sidebar - starts closed */
        .sidebar {{ 
            position: fixed; 
            top: 0; 
            right: -650px; 
            width: 650px; 
            height: 100%; 
            background: white; 
            box-shadow: -5px 0 20px rgba(0,0,0,0.3); 
            z-index: 1000; 
            transition: right 0.4s cubic-bezier(0.4, 0.0, 0.2, 1); 
            overflow: hidden; 
        }}
        .sidebar.open {{ right: 0; }}
        
        .sidebar-header {{ 
            padding: 20px; 
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); 
            color: white; 
            display: flex; 
            justify-content: space-between; 
            align-items: center; 
        }}
        .sidebar-title {{ margin: 0; font-size: 18px; font-weight: 600; }}
        .close-btn {{ 
            background: rgba(255,255,255,0.2); 
            border: none; 
            color: white; 
            font-size: 24px; 
            cursor: pointer; 
            width: 35px; 
            height: 35px; 
            border-radius: 50%; 
            display: flex; 
            align-items: center; 
            justify-content: center; 
            transition: all 0.3s; 
        }}
        .close-btn:hover {{ background: rgba(255,255,255,0.3); transform: rotate(90deg); }}
        
        .sidebar-content {{ 
            padding: 20px; 
            height: calc(100% - 75px); 
            overflow-y: auto; 
        }}
        
        #streetview-frame {{ 
            width: 100%; 
            height: 400px; 
            border: none; 
            border-radius: 8px; 
            margin-bottom: 20px; 
        }}
        
        #signal-chart {{ 
            width: 100%; 
            height: 350px; 
            margin-top: 20px; 
            background: white; 
        }}
        
        .info-section {{ 
            background: #f5f5f5; 
            padding: 15px; 
            border-radius: 8px; 
            margin-bottom: 15px; 
        }}
        .info-row {{ 
            display: flex; 
            justify-content: space-between; 
            padding: 8px 0; 
            border-bottom: 1px solid #ddd; 
        }}
        .info-row:last-child {{ border-bottom: none; }}
        .info-label {{ font-weight: 600; color: #666; }}
        .info-value {{ color: #333; }}
        
        /* Legend */
        .legend {{ 
            position: absolute;
            bottom: 30px;
            right: 10px;
            background: white; 
            padding: 15px; 
            border-radius: 10px; 
            box-shadow: 0 2px 10px rgba(0,0,0,0.3); 
            z-index: 1;
        }}
        .legend-title {{ font-weight: bold; margin-bottom: 10px; font-size: 14px; }}
        .legend-item {{ margin: 5px 0; display: flex; align-items: center; font-size: 13px; }}
        .legend-color {{ width: 30px; height: 15px; border-radius: 3px; margin-right: 8px; }}
        .legend-circle {{ width: 12px; height: 12px; border-radius: 50%; margin-right: 8px; }}
        
        /* Leaflet popup customization */
        .leaflet-popup-content {{ font-family: 'Segoe UI', sans-serif; font-size: 13px; }}
        .popup-title {{ font-weight: bold; margin-bottom: 8px; color: #333; font-size: 14px; }}
        .popup-info {{ margin: 4px 0; color: #666; }}
        .popup-button {{ 
            margin-top: 10px; 
            padding: 8px 12px; 
            background: #667eea; 
            color: white; 
            border: none; 
            border-radius: 5px; 
            cursor: pointer; 
            font-size: 12px; 
            width: 100%; 
            transition: all 0.3s;
        }}
        .popup-button:hover {{ background: #764ba2; transform: translateY(-1px); }}
    </style>
</head>
<body>
    <div id="map"></div>
    
    <!-- Legend -->
    <div class='legend'>
        <div class="legend-title">📊 Vibration Intensity</div>
        <div class="legend-item"><div class="legend-color" style="background: #00ff00;"></div><span>Very Safe (&lt;20%)</span></div>
        <div class="legend-item"><div class="legend-color" style="background: #7fff00;"></div><span>Safe (20-40%)</span></div>
        <div class="legend-item"><div class="legend-color" style="background: #ffff00;"></div><span>Moderate (40-60%)</span></div>
        <div class="legend-item"><div class="legend-color" style="background: #ff8c00;"></div><span>Concerning (60-80%)</span></div>
        <div class="legend-item"><div class="legend-color" style="background: #ff0000;"></div><span>Dangerous (&gt;80%)</span></div>
        <div style="margin-top: 10px; padding-top: 10px; border-top: 1px solid #ddd;">
            <div class="legend-item"><div class="legend-circle" style="background: #00d4ff; border: 2px solid #0099cc;"></div><span>🌐 360° Panorama</span></div>
            <div class="legend-item"><div class="legend-circle" style="background: blue; border: 2px solid white; width: 10px; height: 10px;"></div><span>📷 Regular Photo</span></div>
            <div class="legend-item" style="margin-top: 8px;"><span style="font-size: 11px; color: #888;">Click camera/waveform to view details</span></div>
        </div>
    </div>

    <!-- Sliding Sidebar (starts closed) -->
    <div id='sidebar' class='sidebar'>
        <div class='sidebar-header'>
            <h2 class='sidebar-title' id='sidebar-title'>📍 Details</h2>
            <button class='close-btn' onclick='closeSidebar()'>×</button>
        </div>
        <div class='sidebar-content'>
            <iframe id='streetview-frame' style='display:none;'></iframe>
            <div id='sidebar-info' class='info-section' style='display:none;'></div>
            <div id='signal-chart' style='display:none;'></div>
        </div>
    </div>

    <script>
        // Initialize map
        const map = L.map('map').setView([{center_lat}, {center_lon}], 17);
        
        L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png', {{
            attribution: '© OpenStreetMap contributors',
            maxZoom: 30
        }}).addTo(map);

        // Data
        const vibrationPoints = {json.dumps(vibration_features)};
        const waveformLines = {json.dumps(waveform_lines)};
        const cameraPoints = {json.dumps(camera_features)};

        // Draw waveform lines (clickable)
        waveformLines.forEach((line, idx) => {{
            const polyline = L.polyline(line.coords, {{
                color: line.color,
                weight: 4,
                opacity: 0.9,
                smoothFactor: 1
            }}).addTo(map);
            
            polyline.on('click', function() {{
                showSignalChart(line);
            }});
            
            // Hover tooltip
            polyline.bindTooltip(`
                <strong>Vibration:</strong> ${{(line.vibration_norm * 100).toFixed(1)}}%<br>
                <small>Click to view signal</small>
            `, {{
                sticky: true
            }});
        }});

        // Add transparent vibration points (clickable for signal chart)
        vibrationPoints.forEach((point, idx) => {{
            const marker = L.circleMarker([point.lat, point.lon], {{
                radius: 8,
                color: point.color,
                fillColor: point.color,
                fillOpacity: 0,  // Transparent
                opacity: 0,      // Transparent border
                weight: 0
            }}).addTo(map);
            
            marker.on('click', function() {{
                showSignalChart(point);
            }});
            
            // Hover tooltip for ALL vibration points
            const vibLevel = point.vibration_norm < 0.4 ? 'Low' : 
                           point.vibration_norm < 0.7 ? 'Medium' : 'High';
            const vibPercent = (point.vibration_norm * 100).toFixed(1);
            
            marker.bindTooltip(`
                <div class='popup-title'>📶 Point #${{point.index}}</div>
                <div class='popup-info'><strong>Vibration:</strong> ${{vibPercent}}% (${{vibLevel}})</div>
                <div class='popup-info'><strong>Intensity:</strong> ${{point.vibration.toFixed(4)}}</div>
                <div class='popup-info'><strong>Speed:</strong> ${{point.speed.toFixed(1)}} m/s</div>
                <div class='popup-info'><strong>Coords:</strong> (${{point.lat.toFixed(6)}}, ${{point.lon.toFixed(6)}})</div>
                <div style='margin-top: 5px; padding-top: 5px; border-top: 1px solid #ddd; font-size: 11px; color: #888;'>
                    Click to view signal chart
                </div>
            `, {{
                sticky: true,
                direction: 'top',
                offset: [0, -10]
            }});
        }});

        // Camera icons - different for 360 vs regular
        const cameraIcon = L.divIcon({{
            html: '<div style="background: blue; width: 30px; height: 30px; border-radius: 50%; display: flex; align-items: center; justify-content: center; color: white; font-size: 16px; border: 2px solid white; box-shadow: 0 2px 5px rgba(0,0,0,0.3);">📷</div>',
            className: '',
            iconSize: [30, 30],
            iconAnchor: [15, 15]
        }});
        
        const panoIcon = L.divIcon({{
            html: '<div style="background: #00d4ff; width: 34px; height: 34px; border-radius: 50%; display: flex; align-items: center; justify-content: center; color: white; font-size: 18px; border: 3px solid #0099cc; box-shadow: 0 2px 8px rgba(0,212,170,0.5);">🌐</div>',
            className: '',
            iconSize: [34, 34],
            iconAnchor: [17, 17]
        }});

        // Add camera markers
        cameraPoints.forEach(cam => {{
            const icon = cam.is_pano ? panoIcon : cameraIcon;
            const imageType = cam.is_pano ? '360° Panorama' : 'Regular Image';
            const creatorBadge = cam.creator_username === 'hn_front_1' ? 
                '<span style="background: #3498db; color: white; padding: 2px 6px; border-radius: 3px; font-size: 11px; margin-left: 5px;">⭐ hn_front_1</span>' : '';
            
            const marker = L.marker([cam.lat, cam.lon], {{
                icon: icon
            }}).addTo(map);
            
            // Hover tooltip
            const date = new Date(cam.captured_at).toLocaleDateString('vi-VN', {{
                year: 'numeric', month: '2-digit', day: '2-digit', 
                hour: '2-digit', minute: '2-digit'
            }});
            
            marker.bindTooltip(`
                <div class='popup-title'>📷 ${{imageType}}${{creatorBadge}}</div>
                <div class='popup-info'><strong>👤 Photographer:</strong> ${{cam.creator_username}}</div>
                <div class='popup-info'><strong>📅 Captured:</strong> ${{date}}</div>
                <div class='popup-info'><strong>📏 Distance:</strong> ${{cam.distance.toFixed(1)}}m</div>
                <div class='popup-info'><strong>🔧 Compass:</strong> ${{cam.compass_angle}}°</div>
                <div style='margin-top: 5px; padding-top: 5px; border-top: 1px solid #ddd; font-size: 11px; color: #888;'>
                    Click to view street view
                </div>
            `, {{ 
                sticky: true,
                direction: 'top',
                offset: [0, -15]
            }});
            
            // Click to show street view (opens sidebar)
            marker.on('click', function() {{
                showStreetView(cam);
            }});
        }});

        // Sidebar functions
        function openSidebar() {{
            document.getElementById('sidebar').classList.add('open');
        }}

        function closeSidebar() {{
            document.getElementById('sidebar').classList.remove('open');
            
            // Hide all content when closing
            const iframe = document.getElementById('streetview-frame');
            const info = document.getElementById('sidebar-info');
            const chart = document.getElementById('signal-chart');
            
            if (iframe) iframe.style.display = 'none';
            if (info) info.style.display = 'none';
            if (chart) chart.style.display = 'none';
        }}

        function showStreetView(cam) {{
            const title = document.getElementById('sidebar-title');
            const iframe = document.getElementById('streetview-frame');
            const info = document.getElementById('sidebar-info');
            const chart = document.getElementById('signal-chart');
            
            // Update title
            title.textContent = `📷 ${{cam.creator_username}}`;
            
            // Hide signal chart, show street view
            chart.style.display = 'none';
            iframe.style.display = 'block';
            info.style.display = 'block';
            
            // Update info
            const date = new Date(cam.captured_at).toLocaleDateString('vi-VN', {{
                year: 'numeric', month: '2-digit', day: '2-digit',
                hour: '2-digit', minute: '2-digit'
            }});
            
            info.innerHTML = `
                <div class='info-row'>
                    <span class='info-label'>Type:</span>
                    <span class='info-value'>${{cam.is_pano ? '🌐 360° Panorama' : '📷 Regular Photo'}}</span>
                </div>
                <div class='info-row'>
                    <span class='info-label'>Photographer:</span>
                    <span class='info-value'>${{cam.creator_username}}</span>
                </div>
                <div class='info-row'>
                    <span class='info-label'>Captured:</span>
                    <span class='info-value'>${{date}}</span>
                </div>
                <div class='info-row'>
                    <span class='info-label'>Distance:</span>
                    <span class='info-value'>${{cam.distance.toFixed(1)}} meters</span>
                </div>
                <div class='info-row'>
                    <span class='info-label'>Compass:</span>
                    <span class='info-value'>${{cam.compass_angle}}°</span>
                </div>
                <div class='info-row'>
                    <span class='info-label'>Coordinates:</span>
                    <span class='info-value'>${{cam.lat.toFixed(6)}}, ${{cam.lon.toFixed(6)}}</span>
                </div>
                <div style='margin-top: 10px;'>
                    <a href="https://www.mapillary.com/app/?pKey=${{cam.image_id}}" target="_blank" 
                       style='display: inline-block; padding: 8px 12px; background: #667eea; color: white; text-decoration: none; border-radius: 5px; font-size: 12px;'>
                        Open in Mapillary ↗
                    </a>
                </div>
            `;
            
            // Load Mapillary viewer
            iframe.src = `https://www.mapillary.com/embed?image_key=${{cam.image_id}}&style=classic`;
            
            openSidebar();
        }}

        function showSignalChart(point) {{
            const title = document.getElementById('sidebar-title');
            const iframe = document.getElementById('streetview-frame');
            const info = document.getElementById('sidebar-info');
            const chart = document.getElementById('signal-chart');
            
            // Update title
            title.textContent = `📶 Signal - Point ${{point.index}}`;
            
            // Hide street view, show signal chart
            iframe.style.display = 'none';
            info.style.display = 'block';
            chart.style.display = 'block';
            
            // Update info
            const vibLevel = point.vibration_norm < 0.4 ? 'Low' : 
                           point.vibration_norm < 0.7 ? 'Medium' : 'High';
            
            info.innerHTML = `
                <div class='info-row'>
                    <span class='info-label'>Vibration Level:</span>
                    <span class='info-value'>${{(point.vibration_norm * 100).toFixed(1)}}% (${{vibLevel}})</span>
                </div>
                <div class='info-row'>
                    <span class='info-label'>Intensity:</span>
                    <span class='info-value'>${{point.vibration.toFixed(4)}}</span>
                </div>
                <div class='info-row'>
                    <span class='info-label'>Speed:</span>
                    <span class='info-value'>${{point.speed.toFixed(1)}} m/s</span>
                </div>
                <div class='info-row'>
                    <span class='info-label'>Time:</span>
                    <span class='info-value'>${{point.time ? point.time.toFixed(1) : 'N/A'}} seconds</span>
                </div>
                <div class='info-row'>
                    <span class='info-label'>Coordinates:</span>
                    <span class='info-value'>${{point.lat.toFixed(6)}}, ${{point.lon.toFixed(6)}}</span>
                </div>
            `;
            
            // Parse and plot accelerometer data
            const signals = typeof point.accel_signals === 'string' ? 
                JSON.parse(point.accel_signals) : point.accel_signals;
            const timeMs = signals.time_offset.map(t => t / 1000000);
            
            const traces = [
                {{
                    x: timeMs,
                    y: signals.x,
                    name: 'X-axis',
                    type: 'scatter',
                    mode: 'lines',
                    line: {{ color: '#ff0000', width: 2 }}
                }},
                {{
                    x: timeMs,
                    y: signals.y,
                    name: 'Y-axis',
                    type: 'scatter',
                    mode: 'lines',
                    line: {{ color: '#00ff00', width: 2 }}
                }},
                {{
                    x: timeMs,
                    y: signals.z,
                    name: 'Z-axis',
                    type: 'scatter',
                    mode: 'lines',
                    line: {{ color: '#0000ff', width: 2 }}
                }}
            ];
            
            const layout = {{
                title: 'Real-time Accelerometer Data (3-axis)',
                xaxis: {{
                    title: 'Time Offset (ms)',
                    gridcolor: '#ddd'
                }},
                yaxis: {{
                    title: 'Acceleration (m/s²)',
                    gridcolor: '#ddd'
                }},
                plot_bgcolor: '#f9f9f9',
                paper_bgcolor: '#fff',
                font: {{ family: 'Segoe UI' }},
                legend: {{
                    x: 0.02,
                    y: 0.98,
                    bgcolor: 'rgba(255,255,255,0.8)',
                    bordercolor: '#ddd',
                    borderwidth: 1
                }},
                margin: {{ l: 50, r: 20, t: 50, b: 50 }},
                height: 350
            }};
            
            Plotly.newPlot(chart, traces, layout, {{ responsive: true }});
            
            openSidebar();
        }}

        // Keyboard shortcut - ESC to close sidebar
        document.addEventListener('keydown', (e) => {{
            if (e.key === 'Escape') {{
                closeSidebar();
            }}
        }});

        console.log('🗺️ Map loaded:');
        console.log('  - Vibration points:', vibrationPoints.length);
        console.log('  - Waveform segments:', waveformLines.length);
        console.log('  - Camera locations:', cameraPoints.length);
        console.log('');
        console.log('💡 Usage:');
        console.log('  - Hover over any point to see values');
        console.log('  - Click waveform/point to view signal chart');
        console.log('  - Click camera icon to view street view');
        console.log('  - Press ESC to close sidebar');
    </script>
</body>
</html>"""
    
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(html_content)
    
    print(f"✅ Visualization saved to: {output_file}")
    print(f"   - {len(waveform_lines)} waveform segments")
    print(f"   - {len(vibration_features)} vibration points")
    if metadata_df is not None:
        print(f"   - {len(camera_features)} camera locations")
    
    return output_file


def main():
    """Main pipeline execution"""
    print("\n" + "="*70)
    print("🚀 FULL ROAD SAFETY PIPELINE")
    print("="*70 + "\n")
    
    # Check tokens
    if not MAPILLARY_ACCESS_TOKEN:
        print("❌ Error: MAPILARY token not found in .env file")
        return
    
    if not MAPBOX_TOKEN or MAPBOX_TOKEN == 'YOUR_MAPBOX_TOKEN_HERE':
        print("⚠️  Warning: MAPBOX_TOKEN not set. Map may not load properly.")
        print("   Get free token at: https://www.mapbox.com/\n")
    
    # Configuration
    data_folder = 'data/phuong_test'
    location_file = f'{data_folder}/Location.csv'
    accelerometer_file = f'{data_folder}/Accelerometer.csv'
    
    # Step 1: Load and process vibration data
    print("STEP 1: Loading and processing vibration data")
    print("-" * 70)
    all_vibration_df = load_and_process_vibration_data(location_file, accelerometer_file)
    
    # Step 2: Filter high vibration points
    print("\nSTEP 2: Filtering high vibration points")
    print("-" * 70)
    high_vib_df = all_vibration_df[all_vibration_df['vibration_norm'] >= 0.4].copy()
    print(f"Found {len(high_vib_df)} points with vibration ≥ 40%")
    print(f"Vibration range: {high_vib_df['vibration'].min():.4f} to {high_vib_df['vibration'].max():.4f}")
    
    if len(high_vib_df) == 0:
        print("No high vibration points found. Generating visualization without cameras...")
        metadata_df = None
    else:
        # Step 3: Collect Mapillary images
        print("\nSTEP 3: Collecting Mapillary images")
        print("-" * 70)
        collector = MapillaryImageCollector(MAPILLARY_ACCESS_TOKEN)
        metadata_df = collect_mapillary_images(
            collector,
            all_vibration_df,
            high_vib_df,
            radius=10,
            images_regular=3,
            images_pano=3
        )
    
    # Step 4: Generate visualization
    print("\nSTEP 4: Generating 3D visualization")
    print("-" * 70)
    output_file = generate_3d_visualization(all_vibration_df, metadata_df)
    
    # Summary
    print("\n" + "="*70)
    print("✅ PIPELINE COMPLETE!")
    print("="*70)
    print(f"\n📁 Output: {output_file}")
    print("\n💡 Open in browser to:")
    print("   - View waveform patterns showing vibration intensity")
    print("   - Click waveforms to see real accelerometer signals")
    print("   - Click camera icons to view Mapillary street views")
    print("   - Toggle 3D view and explore the route")
    print("\n🎉 Done!")


if __name__ == "__main__":
    main()
