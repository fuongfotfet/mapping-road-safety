#!/usr/bin/env python3
"""
3D Mapbox Visualization for Road Safety
- Displays real vibration signals in 3D
- Shows actual accelerometer waveforms
- Popup modal for Mapillary street view
"""

import pandas as pd
import numpy as np
import json
import os
from pathlib import Path
import dotenv   
dotenv.load_dotenv()

def load_vibration_data():
    """Load and process vibration data with raw accelerometer signals"""
    print("📊 Loading vibration and accelerometer data...")
    
    # Load raw data
    location_df = pd.read_csv('data/phuong_test/Location.csv')
    accel_df = pd.read_csv('data/phuong_test/Accelerometer.csv')
    
    # Calculate vibration intensity
    accel_df['magnitude'] = np.sqrt(
        accel_df['x']**2 + 
        accel_df['y']**2 + 
        accel_df['z']**2
    )
    accel_df['vibration'] = accel_df['magnitude'].rolling(window=10, center=True).std()
    accel_df['vibration'].fillna(accel_df['vibration'].mean(), inplace=True)
    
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

def load_mapillary_metadata():
    """Load Mapillary image metadata"""
    metadata_file = 'mapillary_images_metadata.csv'
    
    if not os.path.exists(metadata_file):
        print(f"⚠️  {metadata_file} not found")
        return None
    
    print(f"📷 Loading Mapillary metadata from {metadata_file}...")
    metadata_df = pd.read_csv(metadata_file)
    print(f"✓ Loaded {len(metadata_df)} images")
    
    return metadata_df

def get_color_for_vibration(vibration_norm):
    """Get color based on vibration intensity"""
    if vibration_norm < 0.2:
        return '#00ff00'  # Green - very safe
    elif vibration_norm < 0.4:
        return '#7fff00'  # Lime - safe
    elif vibration_norm < 0.6:
        return '#ffff00'  # Yellow - moderate
    elif vibration_norm < 0.8:
        return '#ff8c00'  # Orange - concerning
    else:
        return '#ff0000'  # Red - dangerous

def create_waveform_along_route(vibration_df):
    """
    Create waveform visualization along the route
    Each segment creates a wave pattern where amplitude = vibration intensity
    """
    waveform_features = []
    
    # Parameters for wave generation
    wave_frequency = 0.0001  # How tight the waves are
    amplitude_scale = 0.0002  # Scale factor for wave amplitude
    
    for i in range(len(vibration_df) - 1):
        row = vibration_df.iloc[i]
        next_row = vibration_df.iloc[i + 1]
        
        lat1, lon1 = row['latitude'], row['longitude']
        lat2, lon2 = next_row['latitude'], next_row['longitude']
        vibration_norm = row['vibration_norm']
        
        # Calculate perpendicular direction for wave
        dx = lon2 - lon1
        dy = lat2 - lat1
        length = np.sqrt(dx**2 + dy**2)
        
        if length < 0.000001:  # Skip if points too close
            continue
        
        # Perpendicular vector (rotated 90 degrees)
        perp_x = -dy / length
        perp_y = dx / length
        
        # Create wave points along segment
        num_points = 10
        coordinates = []
        
        for j in range(num_points + 1):
            t = j / num_points
            base_lat = lat1 + t * (lat2 - lat1)
            base_lon = lon1 + t * (lon2 - lon1)
            
            # Wave amplitude based on vibration
            amplitude = vibration_norm * amplitude_scale
            wave_offset = amplitude * np.sin(t * np.pi * 4)  # Multiple waves per segment
            
            # Apply perpendicular offset
            wave_lat = base_lat + wave_offset * perp_y
            wave_lon = base_lon + wave_offset * perp_x
            
            coordinates.append([wave_lon, wave_lat])
        
        # Create feature for this waveform segment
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

def create_3d_mapbox_visualization(vibration_df, metadata_df=None):
    """
    Create 3D Mapbox visualization with:
    - Waveform patterns showing signal strength
    - Real accelerometer waveforms
    - Sliding sidebar for street view
    """
    print("\n🗺️  Creating 3D Mapbox visualization with waveforms...")
    
    # Calculate map center
    center_lat = vibration_df['latitude'].mean()
    center_lon = vibration_df['longitude'].mean()
    
    # Create waveform visualization along route
    print("   📶 Generating waveform patterns...")
    waveform_features = create_waveform_along_route(vibration_df)
    
    # Also keep point data for click interactions
    vibration_features = []
    for idx, row in vibration_df.iterrows():
        feature = {
            'type': 'Feature',
            'geometry': {
                'type': 'Point',
                'coordinates': [row['longitude'], row['latitude']]
            },
            'properties': {
                'vibration': float(row['vibration']),
                'vibration_norm': float(row['vibration_norm']),
                'speed': float(row['speed']) if pd.notna(row['speed']) else 0,
                'time': float(row['time']),
                'index': int(row['index']),
                'color': get_color_for_vibration(row['vibration_norm']),
                'accel_signals': row['accel_signals']
            }
        }
        vibration_features.append(feature)
    
    # Prepare camera/image data
    camera_features = []
    if metadata_df is not None:
        for idx, row in metadata_df.iterrows():
            feature = {
                'type': 'Feature',
                'geometry': {
                    'type': 'Point',
                    'coordinates': [row['search_point_lon'], row['search_point_lat']]
                },
                'properties': {
                    'image_id': row['image_id'],
                    'captured_at': row['captured_at'],
                    'creator_username': row['creator_username'],
                    'is_pano': bool(row['is_pano']),
                    'distance': float(row['distance_meters']),
                    'vibration': float(row['vibration_value']),
                    'vibration_lat': float(row['vibration_point_lat']),
                    'vibration_lon': float(row['vibration_point_lon'])
                }
            }
            camera_features.append(feature)
    
    # Mapbox requires access token
    mapbox_token = os.getenv('MAPBOX_TOKEN', 'YOUR_MAPBOX_TOKEN_HERE')
    
    html_content = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset='utf-8'>
    <title>3D Road Safety Visualization</title>
    <meta name='viewport' content='initial-scale=1,maximum-scale=1,user-scalable=no'>
    <script src='https://api.mapbox.com/mapbox-gl-js/v3.0.1/mapbox-gl.js'></script>
    <link href='https://api.mapbox.com/mapbox-gl-js/v3.0.1/mapbox-gl.css' rel='stylesheet' />
    <script src='https://cdn.plot.ly/plotly-2.27.0.min.js'></script>
    <style>
        body {{ 
            margin: 0; 
            padding: 0; 
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
        }}
        #map {{ 
            position: absolute; 
            top: 0; 
            bottom: 0; 
            width: 100%; 
        }}
        
        .legend {{
            position: absolute;
            bottom: 30px;
            right: 10px;
            background: rgba(255, 255, 255, 0.95);
            padding: 15px;
            border-radius: 10px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.3);
            font-size: 13px;
            z-index: 1;
        }}
        
        .legend h4 {{
            margin: 0 0 10px 0;
            font-size: 14px;
        }}
        
        .legend-item {{
            display: flex;
            align-items: center;
            margin: 5px 0;
        }}
        
        .legend-color {{
            width: 30px;
            height: 15px;
            margin-right: 8px;
            border-radius: 3px;
        }}
        
        .controls {{
            position: absolute;
            top: 10px;
            left: 10px;
            background: rgba(255, 255, 255, 0.95);
            padding: 15px;
            border-radius: 10px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.3);
            z-index: 1;
        }}
        
        .controls h3 {{
            margin: 0 0 10px 0;
            font-size: 16px;
            color: #333;
        }}
        
        .control-btn {{
            margin: 5px;
            padding: 8px 15px;
            border: none;
            border-radius: 5px;
            cursor: pointer;
            font-size: 13px;
            transition: all 0.3s;
        }}
        
        .control-btn:hover {{
            transform: scale(1.05);
        }}
        
        .btn-3d {{
            background: #4CAF50;
            color: white;
        }}
        
        .btn-2d {{
            background: #2196F3;
            color: white;
        }}
        
        /* Sidebar styles */
        .sidebar {{
            position: fixed;
            top: 0;
            right: -600px;
            width: 600px;
            height: 100%;
            background: white;
            box-shadow: -5px 0 20px rgba(0,0,0,0.3);
            z-index: 1000;
            transition: right 0.4s cubic-bezier(0.4, 0.0, 0.2, 1);
            overflow: hidden;
        }}
        
        .sidebar.open {{
            right: 0;
        }}
        
        .sidebar-header {{
            padding: 20px;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }}
        
        .sidebar-title {{
            margin: 0;
            font-size: 18px;
            font-weight: 600;
        }}
        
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
        
        .close-btn:hover {{
            background: rgba(255,255,255,0.3);
            transform: rotate(90deg);
        }}
        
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
        
        .info-row:last-child {{
            border-bottom: none;
        }}
        
        .info-label {{
            font-weight: 600;
            color: #666;
        }}
        
        .info-value {{
            color: #333;
        }}
        
        .mapboxgl-popup-content {{
            padding: 10px 15px;
            border-radius: 8px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.2);
        }}
        
        .popup-title {{
            font-weight: bold;
            margin-bottom: 8px;
            color: #333;
        }}
        
        .popup-info {{
            font-size: 12px;
            color: #666;
            margin: 3px 0;
        }}
        
        .popup-button {{
            margin-top: 8px;
            padding: 6px 12px;
            background: #667eea;
            color: white;
            border: none;
            border-radius: 5px;
            cursor: pointer;
            font-size: 12px;
            width: 100%;
        }}
        
        .popup-button:hover {{
            background: #764ba2;
        }}
    </style>
</head>
<body>

<div id='map'></div>

<div class='controls'>
    <h3>🗺️ 3D Road Safety Map</h3>
    <button class='control-btn btn-3d' onclick='toggle3D()'>🏔️ Toggle 3D</button>
    <button class='control-btn btn-2d' onclick='resetView()'>🔄 Reset View</button>
</div>

<div class='legend'>
    <h4>📊 Vibration Intensity</h4>
    <div class='legend-item'>
        <div class='legend-color' style='background: #00ff00;'></div>
        <span>Very Safe (&lt;20%)</span>
    </div>
    <div class='legend-item'>
        <div class='legend-color' style='background: #7fff00;'></div>
        <span>Safe (20-40%)</span>
    </div>
    <div class='legend-item'>
        <div class='legend-color' style='background: #ffff00;'></div>
        <span>Moderate (40-60%)</span>
    </div>
    <div class='legend-item'>
        <div class='legend-color' style='background: #ff8c00;'></div>
        <span>Concerning (60-80%)</span>
    </div>
    <div class='legend-item'>
        <div class='legend-color' style='background: #ff0000;'></div>
        <span>Dangerous (&gt;80%)</span>
    </div>
    <div style='margin-top: 10px; padding-top: 10px; border-top: 1px solid #ddd;'>
        <div class='legend-item'>
            <div style='width: 12px; height: 12px; border-radius: 50%; background: #00d4ff; border: 2px solid #0099cc; margin-right: 8px;'></div>
            <span>🌐 360° Panorama</span>
        </div>
        <div class='legend-item'>
            <div style='width: 9px; height: 9px; border-radius: 50%; background: #ffffff; border: 2px solid #667eea; margin-right: 8px;'></div>
            <span>📷 Regular Photo</span>
        </div>
        <div class='legend-item' style='margin-top: 8px;'>
            <span style='font-size: 11px; color: #888;'>📶 Waveform = Vibration</span>
        </div>
    </div>
</div>

<!-- Sliding Sidebar -->
<div id='sidebar' class='sidebar'>
    <div class='sidebar-header'>
        <h2 class='sidebar-title' id='sidebar-title'>📍 Location Details</h2>
        <button class='close-btn' onclick='closeSidebar()'>×</button>
    </div>
    <div class='sidebar-content'>
        <iframe id='streetview-frame' frameborder='0'></iframe>
        <div id='sidebar-info' class='info-section'></div>
        <div id='signal-chart'></div>
    </div>
</div>

<script>
mapboxgl.accessToken = '{mapbox_token}';

const vibrationData = {json.dumps(vibration_features, indent=2)};
const waveformData = {json.dumps(waveform_features, indent=2)};
const cameraData = {json.dumps(camera_features, indent=2)};

const map = new mapboxgl.Map({{
    container: 'map',
    style: 'mapbox://styles/mapbox/dark-v11',
    center: [{center_lon}, {center_lat}],
    zoom: 13,
    pitch: 60,
    bearing: 0,
    antialias: true
}});

// Add 3D terrain
map.on('load', () => {{
    // Add 3D terrain
    map.addSource('mapbox-dem', {{
        'type': 'raster-dem',
        'url': 'mapbox://mapbox.mapbox-terrain-dem-v1',
        'tileSize': 512,
        'maxzoom': 14
    }});
    map.setTerrain({{ 'source': 'mapbox-dem', 'exaggeration': 1.5 }});
    
    // Add sky
    map.addLayer({{
        'id': 'sky',
        'type': 'sky',
        'paint': {{
            'sky-type': 'atmosphere',
            'sky-atmosphere-sun': [0.0, 90.0],
            'sky-atmosphere-sun-intensity': 15
        }}
    }});
    
    // Add waveform visualization
    map.addSource('waveforms', {{
        'type': 'geojson',
        'data': {{
            'type': 'FeatureCollection',
            'features': waveformData
        }}
    }});
    
    map.addLayer({{
        'id': 'waveforms',
        'type': 'line',
        'source': 'waveforms',
        'paint': {{
            'line-color': ['get', 'color'],
            'line-width': 4,
            'line-opacity': 0.9
        }}
    }});
    
    // Add invisible clickable points for vibration data
    map.addSource('vibration', {{
        'type': 'geojson',
        'data': {{
            'type': 'FeatureCollection',
            'features': vibrationData
        }}
    }});
    
    map.addLayer({{
        'id': 'vibration-points',
        'type': 'circle',
        'source': 'vibration',
        'paint': {{
            'circle-radius': 8,
            'circle-color': ['get', 'color'],
            'circle-opacity': 0,
            'circle-stroke-width': 0,
            'circle-stroke-color': 'transparent'
        }}
    }});
    
    // Camera locations
    if (cameraData.length > 0) {{
        map.addSource('cameras', {{
            'type': 'geojson',
            'data': {{
                'type': 'FeatureCollection',
                'features': cameraData
            }}
        }});
        
        // Camera layer with different styles for pano vs regular
        map.addLayer({{
            'id': 'cameras',
            'type': 'circle',
            'source': 'cameras',
            'paint': {{
                'circle-radius': [
                    'case',
                    ['get', 'is_pano'],
                    12,  // Larger for 360° panorama
                    9    // Smaller for regular photo
                ],
                'circle-color': [
                    'case',
                    ['get', 'is_pano'],
                    '#00d4ff',  // Cyan for 360° panorama
                    '#ffffff'   // White for regular photo
                ],
                'circle-stroke-width': 3,
                'circle-stroke-color': [
                    'case',
                    ['get', 'is_pano'],
                    '#0099cc',  // Darker cyan border for panorama
                    '#667eea'   // Purple border for regular
                ],
                'circle-opacity': 0.9
            }}
        }});
        
        // Click on camera to show street view
        map.on('click', 'cameras', (e) => {{
            const properties = e.features[0].properties;
            showStreetView(properties);
        }});
        
        // Hover on camera to show info
        map.on('mouseenter', 'cameras', (e) => {{
            map.getCanvas().style.cursor = 'pointer';
            
            const properties = e.features[0].properties;
            const coordinates = e.features[0].geometry.coordinates.slice();
            
            // Format date
            const capturedDate = new Date(properties.captured_at);
            const formattedDate = capturedDate.toLocaleDateString('vi-VN', {{
                year: 'numeric',
                month: '2-digit',
                day: '2-digit',
                hour: '2-digit',
                minute: '2-digit'
            }});
            
            const cameraPopup = new mapboxgl.Popup({{
                closeButton: false,
                closeOnClick: false,
                offset: 15
            }})
            .setLngLat(coordinates)
            .setHTML(`
                <div class='popup-title'>📷 Camera Image</div>
                <div class='popup-info'><strong>👤 Photographer:</strong> ${{properties.creator_username}}</div>
                <div class='popup-info'><strong>📅 Captured:</strong> ${{formattedDate}}</div>
                <div class='popup-info'><strong>🎥 Type:</strong> ${{properties.is_pano ? '360° Panorama' : 'Regular Photo'}}</div>
                <div class='popup-info'><strong>📏 Distance:</strong> ${{properties.distance.toFixed(1)}}m</div>
                <div style='margin-top: 8px; padding-top: 8px; border-top: 1px solid #ddd; font-size: 11px; color: #888;'>
                    Click to view street view
                </div>
            `)
            .addTo(map);
            
            // Store popup reference to remove on mouseleave
            map._cameraPopup = cameraPopup;
        }});
        
        map.on('mouseleave', 'cameras', () => {{
            map.getCanvas().style.cursor = '';
            if (map._cameraPopup) {{
                map._cameraPopup.remove();
                map._cameraPopup = null;
            }}
        }});
    }}
    
    // Click on waveform to show signal
    map.on('click', 'waveforms', (e) => {{
        const properties = e.features[0].properties;
        showSignalChart(properties);
    }});
    
    map.on('mouseenter', 'waveforms', () => {{
        map.getCanvas().style.cursor = 'pointer';
    }});
    
    map.on('mouseleave', 'waveforms', () => {{
        map.getCanvas().style.cursor = '';
    }});
    
    // Click on vibration point to show signal
    map.on('click', 'vibration-points', (e) => {{
        const properties = e.features[0].properties;
        showSignalChart(properties);
    }});
    
    map.on('mouseenter', 'vibration-3d', () => {{
        map.getCanvas().style.cursor = 'pointer';
    }});
    
    map.on('mouseleave', 'vibration-3d', () => {{
        map.getCanvas().style.cursor = '';
    }});
    
    // Popup on hover
    map.on('mouseenter', 'vibration-3d', (e) => {{
        const properties = e.features[0].properties;
        const coordinates = e.features[0].geometry.coordinates.slice();
        
        const popup = new mapboxgl.Popup({{
            closeButton: false,
            closeOnClick: false
        }})
        .setLngLat(coordinates)
        .setHTML(`
            <div class='popup-title'>📶 Vibration Signal</div>
            <div class='popup-info'>Intensity: ${{properties.vibration.toFixed(4)}}</div>
            <div class='popup-info'>Level: ${{(properties.vibration_norm * 100).toFixed(1)}}%</div>
            <div class='popup-info'>Speed: ${{properties.speed.toFixed(1)}} m/s</div>
            <button class='popup-button' onclick='showSignalFromPopup(${{properties.index}})'>
                📈 View Signal Waveform
            </button>
        `)
        .addTo(map);
        
        map.getCanvas().dataset.popup = 'true';
        map.on('mouseleave', 'vibration-3d', () => {{
            if (map.getCanvas().dataset.popup === 'true') {{
                popup.remove();
                delete map.getCanvas().dataset.popup;
            }}
        }});
    }});
}});

// Toggle 3D view
let is3D = true;
function toggle3D() {{
    is3D = !is3D;
    map.easeTo({{
        pitch: is3D ? 60 : 0,
        duration: 1000
    }});
}}

// Reset view
function resetView() {{
    map.easeTo({{
        center: [{center_lon}, {center_lat}],
        zoom: 13,
        pitch: 60,
        bearing: 0,
        duration: 1000
    }});
}}

// Show/hide sidebar
function openSidebar() {{
    document.getElementById('sidebar').classList.add('open');
}}

function closeSidebar() {{
    document.getElementById('sidebar').classList.remove('open');
}}

// Show street view in sidebar
function showStreetView(properties) {{
    const sidebar = document.getElementById('sidebar');
    const title = document.getElementById('sidebar-title');
    const iframe = document.getElementById('streetview-frame');
    const infoDiv = document.getElementById('sidebar-info');
    const chartDiv = document.getElementById('signal-chart');
    
    title.textContent = `📷 ${{properties.creator_username}}`;
    
    // Mapillary embed URL
    const embedUrl = `https://www.mapillary.com/embed?image_key=${{properties.image_id}}`;
    iframe.src = embedUrl;
    iframe.style.display = 'block';
    
    // Show info
    infoDiv.innerHTML = `
        <div class='info-row'>
            <span class='info-label'>Type:</span>
            <span class='info-value'>${{properties.is_pano ? '360° Panorama' : 'Regular Photo'}}</span>
        </div>
        <div class='info-row'>
            <span class='info-label'>Captured:</span>
            <span class='info-value'>${{properties.captured_at}}</span>
        </div>
        <div class='info-row'>
            <span class='info-label'>Distance:</span>
            <span class='info-value'>${{properties.distance.toFixed(1)}} meters</span>
        </div>
        <div class='info-row'>
            <span class='info-label'>Vibration Point:</span>
            <span class='info-value'>${{properties.vibration_lat.toFixed(6)}}, ${{properties.vibration_lon.toFixed(6)}}</span>
        </div>
        <div class='info-row'>
            <span class='info-label'>Vibration:</span>
            <span class='info-value'>${{properties.vibration.toFixed(4)}}</span>
        </div>
    `;
    
    // Clear signal chart
    chartDiv.innerHTML = '';
    
    openSidebar();
}}

// Show signal chart for vibration point
function showSignalChart(properties) {{
    const sidebar = document.getElementById('sidebar');
    const title = document.getElementById('sidebar-title');
    const iframe = document.getElementById('streetview-frame');
    const infoDiv = document.getElementById('sidebar-info');
    const chartDiv = document.getElementById('signal-chart');
    
    title.textContent = `📶 Vibration Signal - Point ${{properties.index}}`;
    
    // Hide street view
    iframe.style.display = 'none';
    
    // Show info
    infoDiv.innerHTML = `
        <div class='info-row'>
            <span class='info-label'>Vibration Level:</span>
            <span class='info-value'>${{(properties.vibration_norm * 100).toFixed(1)}}%</span>
        </div>
        <div class='info-row'>
            <span class='info-label'>Intensity:</span>
            <span class='info-value'>${{properties.vibration.toFixed(4)}}</span>
        </div>
        <div class='info-row'>
            <span class='info-label'>Speed:</span>
            <span class='info-value'>${{properties.speed.toFixed(1)}} m/s</span>
        </div>
        <div class='info-row'>
            <span class='info-label'>Location:</span>
            <span class='info-value'>Click on camera icon to view street</span>
        </div>
    `;
    
    // Parse accelerometer signals
    const signals = JSON.parse(properties.accel_signals);
    
    // Create time array (in milliseconds)
    const timeMs = signals.time_offset.map(t => t / 1000000); // nanoseconds to ms
    
    // Plot with Plotly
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
        font: {{ family: 'Segoe UI, sans-serif' }},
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
    
    Plotly.newPlot(chartDiv, traces, layout, {{ responsive: true }});
    
    openSidebar();
}}

// Show signal from popup button
function showSignalFromPopup(index) {{
    // Find the feature with this index
    const feature = vibrationData.find(f => f.properties.index === index);
    if (feature) {{
        showSignalChart(feature.properties);
    }}
}}

// Keyboard shortcut to close sidebar
document.addEventListener('keydown', (e) => {{
    if (e.key === 'Escape') {{
        closeSidebar();
    }}
}});

console.log('🗺️ 3D Map loaded with', vibrationData.length, 'vibration points and', cameraData.length, 'camera locations');
</script>

</body>
</html>
"""
    
    # Save HTML file
    output_file = 'mapbox_3d_visualization.html'
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(html_content)
    
    print(f"✅ 3D visualization saved to: {output_file}")
    print(f"   - {len(waveform_features)} waveform segments along route")
    print(f"   - {len(vibration_features)} vibration points with real signal data")
    if metadata_df is not None:
        print(f"   - {len(camera_features)} camera locations")
    print(f"\n🌐 Open {output_file} in your browser to view!")
    print("\n💡 Features:")
    print("   - 📶 Waveform patterns showing vibration intensity")
    print("   - � Click waveforms/points to see real accelerometer data")
    print("   - 📷 Click camera icons to view Mapillary street view")
    print("   - 🪟 Sliding sidebar from right (press ESC to close)")
    print("   - 🏔️ Toggle 3D/2D view with controls")
    
    return output_file

def main():
    print("\n" + "="*70)
    print("🗺️  3D MAPBOX ROAD SAFETY VISUALIZATION")
    print("="*70 + "\n")
    
    # Check for Mapbox token
    if not os.getenv('MAPBOX_TOKEN'):
        print("⚠️  Warning: MAPBOX_TOKEN not found in environment!")
        print("   Get your free token at: https://www.mapbox.com/")
        print("   Add to .env file: MAPBOX_TOKEN=your_token_here")
        print("\n   Using placeholder - map may not load properly.\n")
    
    # Load data
    vibration_df = load_vibration_data()
    metadata_df = load_mapillary_metadata()
    
    # Create visualization
    output_file = create_3d_mapbox_visualization(vibration_df, metadata_df)
    
    print("\n" + "="*70)
    print("✅ COMPLETE!")
    print("="*70)

if __name__ == "__main__":
    main()
