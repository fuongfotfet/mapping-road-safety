#!/usr/bin/env python3
"""
Embed Mapillary street view for high vibration road segments
Uses Mapillary API to find images and embed interactive street view on map
"""

import pandas as pd
import numpy as np
import requests
import json
import os
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv
import time

# Load environment variables
load_dotenv()
MAPILLARY_ACCESS_TOKEN = os.getenv('MAPILARY')  # Note: typo in .env file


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
        Search for images near a location - similar to test.py logic
        PRIORITY: hn_front_1 if within 5m, then closest available
        
        Args:
            lat: Latitude
            lon: Longitude
            radius: Search radius in meters (default 10m)
            limit_regular: Max regular images (default 3)
            limit_pano: Max 360° images (default 3)
            target_user_id: User ID to prioritize within 5m (default: hn_front_1)
        """
        endpoint = f"{self.base_url}/images"
        
        # Create bounding box - same as test.py
        # Convert radius from meters to degrees
        lat_offset = (radius / 111000)  # 1 degree ≈ 111km
        lon_offset = (radius / (111000 * np.cos(np.radians(lat))))
        
        min_lng = lon - lon_offset
        min_lat = lat - lat_offset
        max_lng = lon + lon_offset
        max_lat = lat + lat_offset
        
        bbox = f"{min_lng},{min_lat},{max_lng},{max_lat}"
        
        # Request with all needed fields including creator info
        # Reduced limit to speed up response and avoid timeout
        params = {
            'fields': 'id,thumb_1024_url,thumb_2048_url,computed_geometry,captured_at,compass_angle,sequence,is_pano,creator',
            'bbox': bbox,
            'limit': 500  # Reduced from 2000 to avoid timeout
        }
        
        # Retry logic with exponential backoff
        max_retries = 3
        all_images = []
        
        for attempt in range(max_retries):
            try:
                timeout = 30 + (attempt * 15)  # 30s, 45s, 60s
                response = self.session.get(endpoint, params=params, timeout=timeout)
                response.raise_for_status()
                data = response.json()
                all_images = data.get('data', [])
                break  # Success, exit retry loop
            except requests.exceptions.Timeout as e:
                if attempt < max_retries - 1:
                    wait_time = 2 ** attempt  # 1s, 2s, 4s
                    print(f"     ⏱️  Timeout, retrying in {wait_time}s... (attempt {attempt+1}/{max_retries})")
                    time.sleep(wait_time)
                    continue
                else:
                    print(f"     ❌ Timeout after {max_retries} attempts")
                    return []
            except requests.exceptions.RequestException as e:
                print(f"     ❌ Error fetching images: {e}")
                return []
        
        # Process results after successful fetch
        if len(all_images) > 0:
            print(f"     ✓ Found {len(all_images)} total images in bbox")
        else:
            print(f"     ⚠️  No images found in bbox")
            return []
        
        # Calculate distance for ALL images first
        for img in all_images:
            coords = img.get('computed_geometry', {}).get('coordinates', [None, None])
            if len(coords) == 2 and coords[0] is not None:
                img_lon, img_lat = coords
                distance = self._calculate_distance(lat, lon, img_lat, img_lon)
                img['distance'] = distance
            else:
                img['distance'] = float('inf')
            
            # Parse timestamp
            captured_at = img.get('captured_at', 0)
            if isinstance(captured_at, int):
                img['timestamp'] = captured_at
            else:
                img['timestamp'] = 0
        
        # Sort ALL images by distance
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
        
        # Select regular images: Prioritize hn_front_1 within 5m, then closest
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
        
        # Sort by distance
        hn_front_close.sort(key=lambda x: x.get('distance', float('inf')))
        other_regular.sort(key=lambda x: x.get('distance', float('inf')))
        
        # Take hn_front_1 (within 5m) first, then others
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
                dist = img.get('distance', 0)
                is_pano = img.get('is_pano', False)
                creator = img.get('creator', {}).get('username', 'unknown')
                creator_id = img.get('creator', {}).get('id', '')
                is_hn_close = (creator_id == target_user_id and dist <= 5)
                priority_mark = "⭐" if is_hn_close else ("🌐" if is_pano else "📍")
                print(f"       {priority_mark} {i}. {dist:.1f}m {'🌐 360°' if is_pano else '📷'} by {creator}")
        else:
            print(f"     ⚠️  No images found")
        
        return selected_images
    
    def _calculate_distance(self, lat1, lon1, lat2, lon2):
        """Calculate distance between two points in meters using Haversine formula"""
        R = 6371000  # Earth radius in meters
        phi1 = np.radians(lat1)
        phi2 = np.radians(lat2)
        delta_phi = np.radians(lat2 - lat1)
        delta_lambda = np.radians(lon2 - lon1)
        
        a = np.sin(delta_phi/2)**2 + np.cos(phi1) * np.cos(phi2) * np.sin(delta_lambda/2)**2
        c = 2 * np.arctan2(np.sqrt(a), np.sqrt(1-a))
        
        return R * c
    
    def get_image_viewer_url(self, image_id):
        """Get Mapillary viewer URL for an image"""
        return f"https://www.mapillary.com/app/?pKey={image_id}"


def load_vibration_data():
    """Load and process vibration data"""
    print("Loading vibration data...")
    
    # Load raw data
    location_df = pd.read_csv('data/bike1-2025-12-16_10-14-04/Location.csv')
    accel_df = pd.read_csv('data/bike1-2025-12-16_10-14-04/Accelerometer.csv')
    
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
            merged_data.append({
                'latitude': loc_row['latitude'],
                'longitude': loc_row['longitude'],
                'vibration': avg_vibration,
                'speed': loc_row['speed'],
                'time': loc_row['seconds_elapsed']
            })
    
    merged_df = pd.DataFrame(merged_data)
    
    # Normalize vibration values
    vib_min = merged_df['vibration'].min()
    vib_max = merged_df['vibration'].max()
    
    if vib_max > vib_min:
        merged_df['vibration_norm'] = (merged_df['vibration'] - vib_min) / (vib_max - vib_min)
    else:
        merged_df['vibration_norm'] = 0.5
    
    print(f"Loaded {len(merged_df)} location points with vibration data")
    
    return merged_df


def filter_high_vibration_points(df, threshold=0.4):
    """
    Filter points with medium-to-high vibration (yellow to red)
    
    Args:
        df: DataFrame with vibration data
        threshold: Normalized vibration threshold (0.4 = yellow, 0.7 = orange, 1.0 = red)
    """
    high_vib_df = df[df['vibration_norm'] >= threshold].copy()
    print(f"\nFound {len(high_vib_df)} points with vibration >= {threshold*100:.0f}%")
    print(f"Vibration range: {high_vib_df['vibration'].min():.4f} to {high_vib_df['vibration'].max():.4f}")
    
    return high_vib_df


def find_images_for_locations(collector, full_locations_df, high_vib_locations_df, radius=10, images_regular=3, images_pano=3):
    """
    Find Mapillary images for high vibration locations with lookback strategy.
    Gets 3 regular images + 3 panoramic images per location.
    
    Args:
        collector: MapillaryImageCollector instance
        full_locations_df: DataFrame with ALL location points (needed for lookback)
        high_vib_locations_df: DataFrame with high vibration locations to process
        radius: Search radius in meters (default 10m = 20m x 20m bbox)
        images_regular: Number of regular images per location (default 3)
        images_pano: Number of 360° images per location (default 3)
    """
    print(f"\n{'='*70}")
    print("FINDING MAPILLARY IMAGES")
    print(f"{'='*70}\n")
    print(f"Priority: hn_front_1 within 5m, then closest available")
    print(f"Strategy: {images_regular} regular + {images_pano} 360° images per point")
    print(f"Search radius: {radius}m (bbox: {radius*2}m x {radius*2}m)\n")
    
    all_images_data = []
    total_images_found = 0
    locations_with_images = 0
    processed_count = 0
    
    for idx, row in high_vib_locations_df.iterrows():
        processed_count += 1
        vibration_lat = row['latitude']
        vibration_lon = row['longitude']
        vibration = row['vibration']
        
        print(f"\n[{processed_count}/{len(high_vib_locations_df)}] High vibration point: ({vibration_lat:.6f}, {vibration_lon:.6f})")
        print(f"   Vibration: {vibration:.4f} | Normalized: {row['vibration_norm']:.2f}")
        
        # Look back 2 points to find images (camera is front-facing)
        # When at point N with vibration, camera at point N-2 was capturing the road ahead (point N)
        # idx is the actual row index in the FULL dataset
        lookback_points = 1
        search_idx = idx - lookback_points
        
        if search_idx < 0:
            print(f"   ⚠️  Cannot look back {lookback_points} points (too early in route), skipping...")
            continue
        
        # Get coordinates of the lookback point from FULL location data
        lookback_row = full_locations_df.loc[search_idx]
        search_lat = lookback_row['latitude']
        search_lon = lookback_row['longitude']
        
        print(f"   🔙 Looking back {lookback_points} points to index {search_idx}: ({search_lat:.6f}, {search_lon:.6f})")
        
        # Search for images at the lookback point
        images = collector.search_images(search_lat, search_lon, radius=radius, limit_regular=images_regular, limit_pano=images_pano)
        
        if not images:
            print(f"   ❌ No matching images found within {radius}m radius")
            continue
        
        locations_with_images += 1
        
        # Process each image
        hn_front_count = 0
        pano_count = 0
        
        for img_idx, image_data in enumerate(images):
            image_id = image_data.get('id')
            thumb_url = image_data.get('thumb_2048_url') or image_data.get('thumb_1024_url')
            is_pano = image_data.get('is_pano', False)
            distance = image_data.get('distance', 0)
            creator = image_data.get('creator', {})
            creator_username = creator.get('username', 'unknown')
            creator_id = creator.get('id', '')
            
            if not image_id:
                continue
            
            # Get image metadata - use computed_geometry like test.py
            computed_coords = image_data.get('computed_geometry', {}).get('coordinates', [None, None])
            if len(computed_coords) == 2:
                img_lon, img_lat = computed_coords
            else:
                img_lat, img_lon = None, None
            
            captured_at = image_data.get('captured_at')
            compass_angle = image_data.get('compass_angle')
            
            viewer_url = collector.get_image_viewer_url(image_id)
            
            total_images_found += 1
            if is_pano:
                pano_count += 1
            if creator_id == "1697992550773727":
                hn_front_count += 1
            
            # Save metadata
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
                'captured_at': captured_at,
                'compass_angle': compass_angle,
                'viewer_url': viewer_url,
                'thumb_url': thumb_url,
                'is_pano': is_pano,
                'distance_meters': round(distance, 1),
                'creator_username': creator_username,
                'creator_id': creator_id
            })
        
        summary = []
        if hn_front_count > 0:
            summary.append(f"👤 {hn_front_count} from hn_front_1")
        if pano_count > 0:
            summary.append(f"🌐 {pano_count} are 360°")
        print(f"   ✓ Got {len(images)} closest images: {', '.join(summary)}")
        
        # Rate limiting - be nice to the API (increased delay to avoid rate limits)
        time.sleep(1.5)
    
    print(f"\n{'='*70}")
    print(f"SEARCH COMPLETE")
    print(f"{'='*70}")
    print(f"Total images collected: {total_images_found}")
    print(f"High vibration locations with images: {locations_with_images}/{len(high_vib_locations_df)}")
    
    # Save metadata to CSV
    if all_images_data:
        metadata_df = pd.DataFrame(all_images_data)
        metadata_df.to_csv('mapillary_images_metadata.csv', index=False)
        print(f"\nMetadata saved to: mapillary_images_metadata.csv")
        
        # Print breakdown
        hn_front_total = len(metadata_df[metadata_df['creator_id'] == "1697992550773727"])
        pano_total = metadata_df['is_pano'].sum()
        print(f"\nBreakdown:")
        print(f"  👤 hn_front_1 images: {hn_front_total}")
        print(f"  🌐 360° images: {pano_total}")
        print(f"  📏 Average distance: {metadata_df['distance_meters'].mean():.1f}m")
        print(f"  📏 Max distance: {metadata_df['distance_meters'].max():.1f}m")
        
        return metadata_df
    
    return None


def create_interactive_map_with_streetview(all_locations_df, images_metadata_df, high_vib_df=None,
                                          output_file='mapillary_streetview_map.html'):
    """
    Create an interactive map with embedded Mapillary Street View
    Shows ALL vibration points, with cameras only at high vibration areas
    """
    print(f"\nCreating interactive map with embedded street view...")
    
    # Calculate center
    center_lat = all_locations_df['latitude'].mean()
    center_lon = all_locations_df['longitude'].mean()
    
    # Prepare ALL vibration points for visualization
    vibration_points = []
    for idx, row in all_locations_df.iterrows():
        vibration_points.append({
            'lat': row['latitude'],
            'lon': row['longitude'],
            'vibration': row['vibration'],
            'vibration_norm': row['vibration_norm'],
            'index': idx
        })
    
    image_points = []
    if images_metadata_df is not None and len(images_metadata_df) > 0:
        for idx, row in images_metadata_df.iterrows():
            if pd.notna(row['image_lat']) and pd.notna(row['image_lon']):
                image_points.append({
                    'lat': row['image_lat'],
                    'lon': row['image_lon'],
                    'image_id': row['image_id'],
                    'vibration': row['vibration_value'],
                    'captured_at': str(row['captured_at']),
                    'compass': row['compass_angle'],
                    'viewer_url': row['viewer_url'],
                    'thumb_url': row['thumb_url'],
                    'is_pano': row.get('is_pano', False),
                    'distance': row.get('distance_meters', 0),
                    'creator_username': row.get('creator_username', 'unknown'),
                    'creator_id': row.get('creator_id', '')
                })
    
    # Create HTML with Mapillary viewer
    html_content = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>Road Vibration - Mapillary Street View</title>
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
    <style>
        body {{
            margin: 0;
            padding: 0;
            font-family: Arial, sans-serif;
        }}
        #container {{
            display: flex;
            height: 100vh;
        }}
        #map {{
            flex: 1;
            height: 100%;
        }}
        #streetview {{
            flex: 1;
            height: 100%;
            background: #f0f0f0;
            display: flex;
            flex-direction: column;
        }}
        #streetview iframe {{
            flex: 1;
            border: none;
        }}
        #streetview-header {{
            padding: 15px;
            background: #2c3e50;
            color: white;
            font-weight: bold;
        }}
        #streetview-info {{
            padding: 10px 15px;
            background: #ecf0f1;
            font-size: 14px;
        }}
        .legend {{
            background: white;
            padding: 15px;
            border-radius: 5px;
            box-shadow: 0 2px 5px rgba(0,0,0,0.2);
        }}
        .legend-title {{
            font-weight: bold;
            margin-bottom: 10px;
        }}
        .legend-item {{
            margin: 5px 0;
            display: flex;
            align-items: center;
        }}
        .legend-color {{
            width: 20px;
            height: 20px;
            border-radius: 50%;
            margin-right: 8px;
            border: 2px solid #333;
        }}
        #no-image-msg {{
            display: flex;
            align-items: center;
            justify-content: center;
            height: 100%;
            color: #7f8c8d;
            font-size: 18px;
        }}
    </style>
</head>
<body>
    <div id="container">
        <div id="map"></div>
        <div id="streetview">
            <div id="streetview-header">Mapillary Street View</div>
            <div id="streetview-info">Click vào camera icon để xem street view</div>
            <div id="no-image-msg">📷 Chọn một camera trên bản đồ</div>
        </div>
    </div>

    <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
    <script>
        // Initialize map
        const map = L.map('map').setView([{center_lat}, {center_lon}], 19);
        
        L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png', {{
            attribution: '© OpenStreetMap contributors',
            maxZoom: 30
        }}).addTo(map);

        // Add legend
        const legend = L.control({{position: 'bottomright'}});
        legend.onAdd = function(map) {{
            const div = L.DomUtil.create('div', 'legend');
            div.innerHTML = `
                <div class="legend-title">Chú thích</div>
                <div class="legend-title" style="margin-top:10px; font-size:13px; font-weight:normal;">Độ rung:</div>
                <div class="legend-item">
                    <div class="legend-color" style="background: #00ff00;"></div>
                    <span>Thấp (&lt;25%)</span>
                </div>
                <div class="legend-item">
                    <div class="legend-color" style="background: #ffff00;"></div>
                    <span>Trung bình (40-55%)</span>
                </div>
                <div class="legend-item">
                    <div class="legend-color" style="background: #ff8c00;"></div>
                    <span>Cao (55-70%)</span>
                </div>
                <div class="legend-item">
                    <div class="legend-color" style="background: #ff0000;"></div>
                    <span>Rất cao (&gt;70%)</span>
                </div>
                <div class="legend-title" style="margin-top:10px; font-size:13px; font-weight:normal;">Camera:</div>
                <div class="legend-item">
                    <div class="legend-color" style="background: #00d4aa;"></div>
                    <span>🌐 360° Panorama</span>
                </div>
                <div class="legend-item">
                    <div class="legend-color" style="background: blue;"></div>
                    <span>📷 Thường</span>
                </div>
            `;
            return div;
        }};
        legend.addTo(map);

        // Vibration points data (ALL points)
        const vibrationPoints = {json.dumps(vibration_points)};
        
        // Function to get color based on vibration intensity
        function getVibrationColor(norm) {{
            // Green -> Yellow -> Orange -> Red gradient
            if (norm < 0.25) return '#00ff00';  // Green (low)
            if (norm < 0.4) return '#7fff00';   // Light green
            if (norm < 0.55) return '#ffff00';  // Yellow (medium)
            if (norm < 0.7) return '#ff8c00';   // Orange
            return '#ff0000';                   // Red (high)
        }}
        
        // Add ALL vibration point markers with color gradient
        vibrationPoints.forEach(point => {{
            const color = getVibrationColor(point.vibration_norm);
            const isHighVibration = point.vibration_norm >= 0.4;
            
            const marker = L.circleMarker([point.lat, point.lon], {{
                radius: isHighVibration ? 8 : 5,
                color: color,
                fillColor: color,
                fillOpacity: 0.7,
                weight: isHighVibration ? 2 : 1
            }}).addTo(map);
            
            const level = point.vibration_norm < 0.4 ? 'Thấp' : 
                         point.vibration_norm < 0.7 ? 'Trung bình' : 'Cao';
            
            marker.bindPopup(`
                <b>Điểm #${{point.index}}</b><br>
                <strong>Độ rung:</strong> ${{point.vibration.toFixed(4)}} (${{level}})<br>
                <strong>Normalized:</strong> ${{point.vibration_norm.toFixed(2)}}<br>
                <strong>Tọa độ:</strong> (${{point.lat.toFixed(6)}}, ${{point.lon.toFixed(6)}})
            `);
        }});
        
        // Draw path connecting all points
        const pathCoords = vibrationPoints.map(p => [p.lat, p.lon]);
        L.polyline(pathCoords, {{
            color: '#3388ff',
            weight: 3,
            opacity: 0.5,
            smoothFactor: 1
        }}).addTo(map);

        // Image points data
        const imagePoints = {json.dumps(image_points)};
        
        // Camera icons - different for 360 vs regular
        const cameraIcon = L.divIcon({{
            html: '<div style="background: blue; width: 30px; height: 30px; border-radius: 50%; display: flex; align-items: center; justify-content: center; color: white; font-size: 16px; border: 2px solid white;">📷</div>',
            className: '',
            iconSize: [30, 30],
            iconAnchor: [15, 15]
        }});
        
        const panoIcon = L.divIcon({{
            html: '<div style="background: #00d4aa; width: 34px; height: 34px; border-radius: 50%; display: flex; align-items: center; justify-content: center; color: white; font-size: 18px; border: 3px solid white; box-shadow: 0 2px 8px rgba(0,212,170,0.5);">🌐</div>',
            className: '',
            iconSize: [34, 34],
            iconAnchor: [17, 17]
        }});

        // Add image markers
        imagePoints.forEach(img => {{
            const icon = img.is_pano ? panoIcon : cameraIcon;
            const imageType = img.is_pano ? '360° Panorama' : 'Regular Image';
            const creatorBadge = img.creator_username === 'hn_front_1' ? 
                '<span style="background: #3498db; color: white; padding: 2px 6px; border-radius: 3px; font-size: 11px; margin-right: 5px;">👤 hn_front_1</span>' : '';
            
            const marker = L.marker([img.lat, img.lon], {{
                icon: icon
            }}).addTo(map);
            
            marker.bindPopup(`
                <b>Mapillary ${{imageType}}</b><br>
                <img src="${{img.thumb_url}}" style="width:200px;margin:5px 0"><br>
                ${{creatorBadge}}
                ${{img.is_pano ? '<span style="background: #00d4aa; color: white; padding: 2px 6px; border-radius: 3px; font-size: 12px;">🌐 360°</span>' : ''}}
                <br>
                <strong>Độ rung:</strong> ${{img.vibration.toFixed(4)}}<br>
                <strong>Khoảng cách:</strong> ${{img.distance.toFixed(1)}}m<br>
                <strong>Chụp lúc:</strong> ${{img.captured_at}}<br>
                <strong>Hướng:</strong> ${{img.compass}}°<br>
                <strong>Người chụp:</strong> ${{img.creator_username}}<br>
                <a href="${{img.viewer_url}}" target="_blank">Mở trong Mapillary</a>
            `);
            
            // Click to show street view
            marker.on('click', function() {{
                showStreetView(img);
            }});
        }});

        // Function to show street view
        function showStreetView(img) {{
            const streetviewDiv = document.getElementById('streetview');
            const noImageMsg = document.getElementById('no-image-msg');
            
            if (noImageMsg) {{
                noImageMsg.remove();
            }}
            
            // Update info
            const info = document.getElementById('streetview-info');
            info.innerHTML = `
                <strong>Độ rung:</strong> ${{img.vibration.toFixed(4)}} | 
                <strong>Chụp:</strong> ${{img.captured_at}} | 
                <strong>Hướng:</strong> ${{img.compass}}° | 
                <a href="${{img.viewer_url}}" target="_blank">Mở full screen ↗</a>
            `;
            
            // Check if iframe exists
            let iframe = streetviewDiv.querySelector('iframe');
            if (!iframe) {{
                iframe = document.createElement('iframe');
                streetviewDiv.appendChild(iframe);
            }}
            
            // Load Mapillary viewer with the image
            iframe.src = `https://www.mapillary.com/embed?image_key=${{img.image_id}}&style=classic`;
        }}
    </script>
</body>
</html>
"""
    
    # Save HTML file
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(html_content)
    
    print(f"Interactive map saved to: {output_file}")


def print_summary(high_vib_df, images_metadata_df, all_locations_df=None):
    """Print summary statistics"""
    print("\n" + "="*70)
    print("SEARCH SUMMARY")
    print("="*70)
    
    if all_locations_df is not None:
        print(f"\nTotal vibration data points: {len(all_locations_df)}")
        low_count = len(all_locations_df[all_locations_df['vibration_norm'] < 0.4])
        high_count = len(all_locations_df[all_locations_df['vibration_norm'] >= 0.4])
        print(f"  - Low vibration (<40%): {low_count}")
        print(f"  - High vibration (≥40%): {high_count}")
    
    print(f"\nHigh vibration locations with camera search: {len(high_vib_df)}")
    
    if images_metadata_df is not None and len(images_metadata_df) > 0:
        print(f"Total images found: {len(images_metadata_df)}")
        pano_count = images_metadata_df['is_pano'].sum() if 'is_pano' in images_metadata_df else 0
        print(f"  🌐 360° panoramic images: {pano_count}")
        print(f"  📷 Regular images: {len(images_metadata_df) - pano_count}")
        print(f"Locations with images: {images_metadata_df['location_index'].nunique()}")
        
        if 'distance_meters' in images_metadata_df:
            print(f"\nDistance from vibration points:")
            print(f"  Average: {images_metadata_df['distance_meters'].mean():.1f}m")
            print(f"  Max: {images_metadata_df['distance_meters'].max():.1f}m")
        
        print(f"\nVibration statistics for found images:")
        print(f"  Mean vibration: {images_metadata_df['vibration_value'].mean():.4f}")
        print(f"  Max vibration: {images_metadata_df['vibration_value'].max():.4f}")
        print(f"  Min vibration: {images_metadata_df['vibration_value'].min():.4f}")
    else:
        print("No images were found.")
    
    print("="*70)


def main():
    """Main execution"""
    print("\n" + "="*70)
    print("MAPILLARY STREET VIEW FOR HIGH VIBRATION ROADS")
    print("="*70 + "\n")
    
    # Check API token
    if not MAPILLARY_ACCESS_TOKEN:
        print("❌ Error: MAPILARY token not found in .env file")
        print("Please add your Mapillary API token to .env file")
        return
    
    print(f"✓ Mapillary API token loaded")
    
    # Initialize collector
    collector = MapillaryImageCollector(MAPILLARY_ACCESS_TOKEN)
    
    # Load ALL vibration data
    all_vibration_df = load_vibration_data()
    print(f"\nTotal data points: {len(all_vibration_df)}")
    
    # Filter high vibration points for camera search (threshold: 0.4 = yellow and above)
    high_vib_df = filter_high_vibration_points(all_vibration_df, threshold=0.4)
    
    if len(high_vib_df) == 0:
        print("No high vibration points found. Try lowering the threshold.")
        return
    
    # Find images only for high vibration points
    # Get 3 regular + 3 panoramic images per location
    # Pass BOTH full data (for lookback) and filtered data (to process)
    images_metadata = find_images_for_locations(
        collector, 
        all_vibration_df,  # Full location data (needed for lookback)
        high_vib_df,       # High vibration points to process
        radius=10,  # Search within 10m radius (20m x 20m bbox)
        images_regular=3,  # 3 regular images
        images_pano=3  # 3 panoramic images
    )
    
    # Create interactive map with ALL vibration points + cameras at high vibration areas
    if images_metadata is not None:
        create_interactive_map_with_streetview(all_vibration_df, images_metadata, high_vib_df)
    else:
        create_interactive_map_with_streetview(all_vibration_df, None, high_vib_df)
    
    # Print summary
    print_summary(high_vib_df, images_metadata, all_vibration_df)
    
    print("\n✅ Complete!")
    print("\n📁 Output files:")
    print("   - mapillary_images_metadata.csv (image metadata)")
    print("   - mapillary_streetview_map.html (interactive map with street view)")
    print("\n🌐 Open mapillary_streetview_map.html in browser to:")
    print("   - View vibration points on map")
    print("   - Click camera icons to see embedded street view")
    print("   - Navigate street view directly in the browser!")


if __name__ == "__main__":
    main()
