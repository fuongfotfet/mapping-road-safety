#!/usr/bin/env python3
"""
Streamlit App for Road Safety Analysis
Upload Accelerometer.csv and Location.csv to generate interactive vibration map
"""

import streamlit as st
import pandas as pd
import numpy as np
import requests
import json
import os
import time
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv
import tempfile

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
        """Search for images near a location"""
        endpoint = f"{self.base_url}/images"
        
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
                    time.sleep(wait_time)
                else:
                    return []
            except requests.exceptions.RequestException as e:
                return []
        
        if len(all_images) == 0:
            return []
        
        for img in all_images:
            coords = img.get('computed_geometry', {}).get('coordinates', [None, None])
            if len(coords) == 2 and coords[0] is not None:
                img_lon, img_lat = coords
                img['distance'] = self._calculate_distance(lat, lon, img_lat, img_lon)
            else:
                img['distance'] = float('inf')
            
            captured_at = img.get('captured_at', 0)
            if isinstance(captured_at, int):
                img['captured_at'] = datetime.fromtimestamp(captured_at / 1000).strftime('%Y-%m-%d %H:%M:%S')
            else:
                img['captured_at'] = str(captured_at)
        
        all_images.sort(key=lambda x: x.get('distance', float('inf')))
        
        regular_images = []
        pano_images = []
        
        for img in all_images:
            is_pano = img.get('is_pano', False)
            if is_pano:
                pano_images.append(img)
            else:
                regular_images.append(img)
        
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
        
        selected_pano = pano_images[:limit_pano]
        
        selected_images = selected_regular + selected_pano
        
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


def load_and_process_vibration_data(location_df, accel_df):
    """Load and process vibration data from DataFrames"""
    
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
    
    return merged_df


def collect_mapillary_images(collector, full_locations_df, high_vib_locations_df, radius=10, images_regular=3, images_pano=3):
    """Collect Mapillary images for high vibration locations"""
    
    all_images_data = []
    
    progress_bar = st.progress(0)
    status_text = st.empty()
    
    for idx, (i, row) in enumerate(high_vib_locations_df.iterrows()):
        progress = (idx + 1) / len(high_vib_locations_df)
        progress_bar.progress(progress)
        status_text.text(f"🔍 Searching images for point {idx+1}/{len(high_vib_locations_df)}...")
        
        vibration_lat = row['latitude']
        vibration_lon = row['longitude']
        vibration = row['vibration']
        
        lookback_points = 2
        search_idx = i - lookback_points
        
        if search_idx < 0:
            continue
        
        lookback_row = full_locations_df.loc[search_idx]
        search_lat = lookback_row['latitude']
        search_lon = lookback_row['longitude']
        
        images = collector.search_images(search_lat, search_lon, radius=radius, limit_regular=images_regular, limit_pano=images_pano)
        
        if not images:
            continue
        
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
                'location_index': i,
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
        
        time.sleep(1.5)
    
    progress_bar.empty()
    status_text.empty()
    
    if all_images_data:
        metadata_df = pd.DataFrame(all_images_data)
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


def generate_visualization_html(vibration_df, metadata_df):
    """Generate Leaflet visualization HTML"""
    
    center_lat = vibration_df['latitude'].mean()
    center_lon = vibration_df['longitude'].mean()
    
    waveform_features = create_waveform_along_route(vibration_df)
    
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
    
    waveform_lines = []
    for feat in waveform_features:
        coords = feat['geometry']['coordinates']
        leaflet_coords = [[c[1], c[0]] for c in coords]
        waveform_lines.append({
            'coords': leaflet_coords,
            'color': feat['properties']['color'],
            'vibration': feat['properties']['vibration'],
            'vibration_norm': feat['properties']['vibration_norm'],
            'index': feat['properties']['index'],
            'accel_signals': feat['properties']['accel_signals']
        })
    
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
        #map {{ position: absolute; top: 0; bottom: 0; width: 100%; height: 100%; }}
        .custom-icon {{ background: transparent !important; border: none !important; }}
        .fullscreen-btn {{ position: absolute; top: 10px; right: 10px; z-index: 1000; background: white; border: 2px solid rgba(0,0,0,0.2); border-radius: 4px; padding: 5px; cursor: pointer; box-shadow: 0 1px 5px rgba(0,0,0,0.3); transition: all 0.3s; }}
        .fullscreen-btn:hover {{ background: #f4f4f4; }}
        .fullscreen-btn svg {{ display: block; width: 20px; height: 20px; }}
        .legend {{ position: absolute; bottom: 30px; right: 10px; background: white; padding: 15px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.3); z-index: 1000; max-height: 80vh; overflow-y: auto; }}
        .legend-title {{ font-weight: bold; margin-bottom: 10px; font-size: 14px; }}
        .legend-item {{ margin: 5px 0; display: flex; align-items: center; font-size: 13px; }}
        .legend-color {{ width: 30px; height: 15px; border-radius: 3px; margin-right: 8px; }}
        .legend-circle {{ width: 12px; height: 12px; border-radius: 50%; margin-right: 8px; }}
        .sidebar {{ position: fixed; top: 0; right: -650px; width: 650px; height: 100%; background: white; box-shadow: -5px 0 20px rgba(0,0,0,0.3); z-index: 2000; transition: right 0.4s cubic-bezier(0.4, 0.0, 0.2, 1); overflow: hidden; }}
        .sidebar.open {{ right: 0; }}
        .sidebar-header {{ padding: 20px; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; display: flex; justify-content: space-between; align-items: center; }}
        .sidebar-title {{ margin: 0; font-size: 18px; font-weight: 600; }}
        .close-btn {{ background: rgba(255,255,255,0.2); border: none; color: white; font-size: 24px; cursor: pointer; width: 35px; height: 35px; border-radius: 50%; display: flex; align-items: center; justify-content: center; transition: all 0.3s; }}
        .close-btn:hover {{ background: rgba(255,255,255,0.3); transform: rotate(90deg); }}
        .sidebar-content {{ padding: 20px; height: calc(100% - 75px); overflow-y: auto; }}
        #streetview-frame {{ width: 100%; height: 400px; border: none; border-radius: 8px; margin-bottom: 20px; }}
        #signal-chart {{ width: 100%; height: 350px; background: white; }}
        .info-section {{ background: #f5f5f5; padding: 15px; border-radius: 8px; margin-bottom: 15px; }}
        .info-row {{ display: flex; justify-content: space-between; padding: 8px 0; border-bottom: 1px solid #ddd; }}
        .info-row:last-child {{ border-bottom: none; }}
        .info-label {{ font-weight: 600; color: #666; }}
        .info-value {{ color: #333; }}
    </style>
</head>
<body>
    <div id="map"></div>
    
    <button class="fullscreen-btn" onclick="toggleFullscreen()" title="Toggle Fullscreen">
        <svg id="fullscreen-icon" fill="currentColor" viewBox="0 0 20 20">
            <path d="M3 3h4v2H5v2H3V3zm0 12v-2h2v2h2v2H3v-4zm12 2h-2v-2h2v-2h2v4h-4zM15 5V3h-2v2h-2v2h4V5z"/>
        </svg>
    </button>
    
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
        </div>
    </div>
    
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
        const map = L.map('map').setView([{center_lat}, {center_lon}], 17);
        
        L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png', {{
            attribution: '© OpenStreetMap contributors',
            maxZoom: 30
        }}).addTo(map);

        const vibrationPoints = {json.dumps(vibration_features)};
        const waveformLines = {json.dumps(waveform_lines)};
        const cameraPoints = {json.dumps(camera_features)};

        // Draw waveforms
        waveformLines.forEach((line) => {{
            const polyline = L.polyline(line.coords, {{
                color: line.color,
                weight: 4,
                opacity: 0.9
            }}).addTo(map);
            
            polyline.on('click', function() {{
                showSignalChart(line);
            }});
            
            polyline.bindTooltip(`Vibration: ${{(line.vibration_norm * 100).toFixed(1)}}%`, {{sticky: true}});
        }});

        // Add transparent vibration points
        vibrationPoints.forEach((point) => {{
            const marker = L.circleMarker([point.lat, point.lon], {{
                radius: 8,
                fillOpacity: 0,
                opacity: 0,
                weight: 0
            }}).addTo(map);
            
            marker.bindTooltip(`
                <strong>Point #${{point.index}}</strong><br>
                Vibration: ${{(point.vibration_norm * 100).toFixed(1)}}%<br>
                Speed: ${{point.speed.toFixed(1)}} m/s
            `, {{sticky: true}});
        }});

        // Camera icons
        const cameraIcon = L.divIcon({{
            html: '<div style="background: blue; width: 30px; height: 30px; border-radius: 50%; display: flex; align-items: center; justify-content: center; color: white; font-size: 16px; border: 2px solid white; box-shadow: 0 2px 8px rgba(0,0,0,0.3);">📷</div>',
            className: 'custom-icon',
            iconSize: [30, 30],
            iconAnchor: [15, 15]
        }});
        
        const panoIcon = L.divIcon({{
            html: '<div style="background: #00d4ff; width: 34px; height: 34px; border-radius: 50%; display: flex; align-items: center; justify-content: center; color: white; font-size: 18px; border: 3px solid #0099cc; box-shadow: 0 2px 10px rgba(0,212,255,0.5);">🌐</div>',
            className: 'custom-icon',
            iconSize: [34, 34],
            iconAnchor: [17, 17]
        }});

        cameraPoints.forEach(cam => {{
            const icon = cam.is_pano ? panoIcon : cameraIcon;
            const marker = L.marker([cam.lat, cam.lon], {{icon: icon}}).addTo(map);
            
            const date = new Date(cam.captured_at).toLocaleDateString('vi-VN', {{
                year: 'numeric', month: '2-digit', day: '2-digit', 
                hour: '2-digit', minute: '2-digit'
            }});
            
            marker.bindTooltip(`
                <strong>📷 ${{cam.is_pano ? '360° Panorama' : 'Regular Photo'}}</strong><br>
                👤 ${{cam.creator_username}}<br>
                📅 ${{date}}<br>
                📏 ${{cam.distance.toFixed(1)}}m
            `, {{sticky: true}});
            
            marker.on('click', function() {{
                showStreetView(cam);
            }});
        }});

        function openSidebar() {{
            document.getElementById('sidebar').classList.add('open');
        }}

        function closeSidebar() {{
            document.getElementById('sidebar').classList.remove('open');
            document.getElementById('streetview-frame').style.display = 'none';
            document.getElementById('sidebar-info').style.display = 'none';
            document.getElementById('signal-chart').style.display = 'none';
        }}

        function showStreetView(cam) {{
            const iframe = document.getElementById('streetview-frame');
            const info = document.getElementById('sidebar-info');
            
            document.getElementById('sidebar-title').textContent = `📷 ${{cam.creator_username}}`;
            
            iframe.src = `https://www.mapillary.com/embed?image_key=${{cam.image_id}}&style=classic`;
            iframe.style.display = 'block';
            
            const date = new Date(cam.captured_at).toLocaleDateString('vi-VN');
            info.innerHTML = `
                <div class='info-row'><span class='info-label'>Type:</span><span class='info-value'>${{cam.is_pano ? '🌐 360°' : '📷 Regular'}}</span></div>
                <div class='info-row'><span class='info-label'>Captured:</span><span class='info-value'>${{date}}</span></div>
                <div class='info-row'><span class='info-label'>Distance:</span><span class='info-value'>${{cam.distance.toFixed(1)}}m</span></div>
                <div class='info-row'><span class='info-label'>Vibration:</span><span class='info-value'>${{cam.vibration.toFixed(4)}}</span></div>
            `;
            info.style.display = 'block';
            
            document.getElementById('signal-chart').style.display = 'none';
            
            openSidebar();
        }}

        function showSignalChart(point) {{
            document.getElementById('streetview-frame').style.display = 'none';
            document.getElementById('sidebar-info').style.display = 'none';
            
            document.getElementById('sidebar-title').textContent = `📶 Signal - Point ${{point.index}}`;
            
            const signals = typeof point.accel_signals === 'string' ? 
                JSON.parse(point.accel_signals) : point.accel_signals;
            const timeMs = signals.time_offset.map(t => t / 1000000);
            
            const traces = [
                {{x: timeMs, y: signals.x, name: 'X-axis', type: 'scatter', mode: 'lines', line: {{color: '#ff0000', width: 2}}}},
                {{x: timeMs, y: signals.y, name: 'Y-axis', type: 'scatter', mode: 'lines', line: {{color: '#00ff00', width: 2}}}},
                {{x: timeMs, y: signals.z, name: 'Z-axis', type: 'scatter', mode: 'lines', line: {{color: '#0000ff', width: 2}}}}
            ];
            
            const layout = {{
                title: 'Accelerometer Data (3-axis)',
                xaxis: {{title: 'Time (ms)'}},
                yaxis: {{title: 'Acceleration (m/s²)'}},
                height: 350
            }};
            
            const chartDiv = document.getElementById('signal-chart');
            chartDiv.style.display = 'block';
            Plotly.newPlot('signal-chart', traces, layout, {{responsive: true}});
            
            openSidebar();
        }}

        document.addEventListener('keydown', (e) => {{
            if (e.key === 'Escape') closeSidebar();
        }});

        function toggleFullscreen() {{
            if (!document.fullscreenElement) {{
                document.documentElement.requestFullscreen();
            }} else {{
                if (document.exitFullscreen) {{
                    document.exitFullscreen();
                }}
            }}
        }}

        document.addEventListener('fullscreenchange', function() {{
            const icon = document.getElementById('fullscreen-icon');
            if (document.fullscreenElement) {{
                icon.innerHTML = '<path d="M5 13h2v2h2v2H3v-6h2v2zm2-8H5v2H3V3h6v2H7v2zm6 10v-2h2v-2h2v6h-6v-2h2zm2-10V3h-2v2h-2V3h6v4h-2V5z"/>';
            }} else {{
                icon.innerHTML = '<path d="M3 3h4v2H5v2H3V3zm0 12v-2h2v2h2v2H3v-4zm12 2h-2v-2h2v-2h2v4h-4zM15 5V3h-2v2h-2v2h4V5z"/>';
            }}
        }});
    </script>
</body>
</html>"""
    
    return html_content


def main():
    st.set_page_config(
        page_title="Road Safety Analysis",
        page_icon="🚗",
        layout="wide"
    )
    
    st.title("🚗 Road Safety Analysis")
    st.markdown("Upload Accelerometer and Location CSV files to generate interactive vibration map")
    
    # Sidebar configuration
    with st.sidebar:
        st.header("⚙️ Configuration")
        
        enable_mapillary = st.checkbox("Enable Mapillary Image Search", value=True)
        
        if enable_mapillary:
            if not MAPILLARY_ACCESS_TOKEN:
                st.warning("⚠️ MAPILARY token not found in .env file")
            else:
                st.success("✅ Mapillary token loaded")
            
            vibration_threshold = st.slider(
                "High Vibration Threshold (%)",
                min_value=30,
                max_value=70,
                value=40,
                step=5,
                help="Only points above this threshold will search for Mapillary images"
            )
            
            search_radius = st.slider(
                "Search Radius (meters)",
                min_value=5,
                max_value=20,
                value=10,
                step=5
            )
            
            lookback_points = st.slider(
                "Lookback Points",
                min_value=0,
                max_value=5,
                value=2,
                help="Look back N points for camera location (front-facing camera)"
            )
    
    # File upload section
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("📍 Location Data")
        location_file = st.file_uploader(
            "Upload Location.csv",
            type=['csv'],
            help="CSV file containing GPS coordinates and timestamps"
        )
        
        if location_file:
            location_df = pd.read_csv(location_file)
            st.success(f"✅ Loaded {len(location_df)} location points")
            with st.expander("Preview Location Data"):
                st.dataframe(location_df.head())
    
    with col2:
        st.subheader("📊 Accelerometer Data")
        accel_file = st.file_uploader(
            "Upload Accelerometer.csv",
            type=['csv'],
            help="CSV file containing accelerometer readings (x, y, z)"
        )
        
        if accel_file:
            accel_df = pd.read_csv(accel_file)
            st.success(f"✅ Loaded {len(accel_df)} accelerometer readings")
            with st.expander("Preview Accelerometer Data"):
                st.dataframe(accel_df.head())
    
    # Process button
    if location_file and accel_file:
        if st.button("🚀 Generate Visualization", type="primary"):
            
            with st.spinner("Processing data..."):
                
                # Step 1: Process vibration data
                st.info("📊 Step 1/4: Processing vibration data...")
                # Reset file pointers to beginning
                location_file.seek(0)
                accel_file.seek(0)
                location_df = pd.read_csv(location_file)
                accel_df = pd.read_csv(accel_file)
                
                vibration_df = load_and_process_vibration_data(location_df, accel_df)
                st.success(f"✅ Processed {len(vibration_df)} location points")
                
                # Display statistics
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("Total Points", len(vibration_df))
                with col2:
                    st.metric("Avg Vibration", f"{vibration_df['vibration'].mean():.2f}")
                with col3:
                    st.metric("Max Vibration", f"{vibration_df['vibration'].max():.2f}")
                
                # Step 2: Filter high vibration points
                metadata_df = None
                if enable_mapillary and MAPILLARY_ACCESS_TOKEN:
                    threshold = vibration_threshold / 100
                    high_vib_df = vibration_df[vibration_df['vibration_norm'] >= threshold].copy()
                    
                    st.info(f"📊 Step 2/4: Found {len(high_vib_df)} high vibration points (≥{vibration_threshold}%)")
                    
                    if len(high_vib_df) > 0:
                        # Step 3: Collect Mapillary images
                        st.info(f"📷 Step 3/4: Collecting Mapillary images...")
                        
                        collector = MapillaryImageCollector(MAPILLARY_ACCESS_TOKEN)
                        metadata_df = collect_mapillary_images(
                            collector,
                            vibration_df,
                            high_vib_df,
                            radius=search_radius,
                            images_regular=3,
                            images_pano=3
                        )
                        
                        if metadata_df is not None:
                            st.success(f"✅ Collected {len(metadata_df)} images from Mapillary")
                            
                            col1, col2, col3 = st.columns(3)
                            with col1:
                                st.metric("Total Images", len(metadata_df))
                            with col2:
                                pano_count = metadata_df['is_pano'].sum()
                                st.metric("360° Images", int(pano_count))
                            with col3:
                                avg_dist = metadata_df['distance_meters'].mean()
                                st.metric("Avg Distance", f"{avg_dist:.1f}m")
                        else:
                            st.warning("⚠️ No images found")
                    else:
                        st.warning(f"No high vibration points found with threshold {vibration_threshold}%")
                else:
                    st.info("📊 Step 2/4: Skipping Mapillary search (disabled)")
                    st.info("📷 Step 3/4: Skipping Mapillary search (disabled)")
                
                # Step 4: Generate visualization
                st.info("🗺️ Step 4/4: Generating interactive map...")
                
                html_content = generate_visualization_html(vibration_df, metadata_df)
                
                # Save to temporary file
                with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.html', encoding='utf-8') as f:
                    f.write(html_content)
                    temp_file = f.name
                
                st.success("✅ Visualization generated successfully!")
                
                # Display map
                st.subheader("🗺️ Interactive Map")
                st.components.v1.html(html_content, height=600, scrolling=True)
                
                # Download button
                st.download_button(
                    label="📥 Download HTML Map",
                    data=html_content,
                    file_name="road_safety_map.html",
                    mime="text/html"
                )
                
                # Download metadata CSV
                if metadata_df is not None:
                    csv = metadata_df.to_csv(index=False)
                    st.download_button(
                        label="📥 Download Metadata CSV",
                        data=csv,
                        file_name="mapillary_metadata.csv",
                        mime="text/csv"
                    )
    
    else:
        st.info("👆 Please upload both Location.csv and Accelerometer.csv files to start")


if __name__ == "__main__":
    main()
