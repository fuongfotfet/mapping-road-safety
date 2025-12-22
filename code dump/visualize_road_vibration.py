#!/usr/bin/env python3
"""
Visualize road vibration/turbulence on a map
Combines GPS location data with accelerometer data to show vibration intensity
"""

import pandas as pd
import numpy as np
import folium
from folium import plugins
import matplotlib.pyplot as plt
from matplotlib import cm
from datetime import datetime

def load_data():
    """Load location and accelerometer data"""
    print("Loading data...")
    location_df = pd.read_csv('data/Location.csv')
    accel_df = pd.read_csv('data/Accelerometer.csv')
    
    print(f"Loaded {len(location_df)} location points")
    print(f"Loaded {len(accel_df)} accelerometer readings")
    
    return location_df, accel_df

def calculate_vibration_intensity(accel_df, window_size=10):
    """
    Calculate vibration intensity from accelerometer data
    Uses magnitude of acceleration vector and standard deviation over a window
    """
    print("Calculating vibration intensity...")
    
    # Calculate acceleration magnitude (total acceleration)
    accel_df['magnitude'] = np.sqrt(
        accel_df['x']**2 + 
        accel_df['y']**2 + 
        accel_df['z']**2
    )
    
    # Calculate rolling standard deviation as measure of vibration
    accel_df['vibration'] = accel_df['magnitude'].rolling(
        window=window_size, 
        center=True
    ).std()
    
    # Fill NaN values at the start/end
    accel_df['vibration'].fillna(accel_df['vibration'].mean(), inplace=True)
    
    return accel_df

def merge_location_vibration(location_df, accel_df):
    """
    Merge location data with vibration data based on timestamp
    """
    print("Merging location and vibration data...")
    
    # Group accelerometer data by similar timestamps to location data
    merged_data = []
    
    for idx, loc_row in location_df.iterrows():
        loc_time = loc_row['time']
        
        # Find accelerometer readings within a time window (±0.5 seconds)
        time_window = 500000000  # 0.5 seconds in nanoseconds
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
    print(f"Merged data contains {len(merged_df)} points")
    
    return merged_df

def create_vibration_map(merged_df, output_file='vibration_map.html'):
    """
    Create an interactive map with vibration intensity visualization
    """
    print("Creating map...")
    
    if len(merged_df) == 0:
        print("No data to visualize!")
        return
    
    # Calculate center of map
    center_lat = merged_df['latitude'].mean()
    center_lon = merged_df['longitude'].mean()
    
    # Create base map
    m = folium.Map(
        location=[center_lat, center_lon],
        zoom_start=17,
        tiles='OpenStreetMap'
    )
    
    # Normalize vibration values for color mapping
    vib_min = merged_df['vibration'].min()
    vib_max = merged_df['vibration'].max()
    
    if vib_max > vib_min:
        merged_df['vibration_norm'] = (merged_df['vibration'] - vib_min) / (vib_max - vib_min)
    else:
        merged_df['vibration_norm'] = 0.5
    
    # Create color map (green = low vibration, red = high vibration)
    colormap = cm.get_cmap('RdYlGn_r')  # Red-Yellow-Green reversed
    
    # Add points to map
    for idx, row in merged_df.iterrows():
        color_val = colormap(row['vibration_norm'])
        color_hex = '#{:02x}{:02x}{:02x}'.format(
            int(color_val[0]*255),
            int(color_val[1]*255),
            int(color_val[2]*255)
        )
        
        folium.CircleMarker(
            location=[row['latitude'], row['longitude']],
            radius=8,
            popup=f"Vibration: {row['vibration']:.3f}<br>"
                  f"Speed: {row['speed']:.2f} m/s<br>"
                  f"Time: {row['time']:.2f}s",
            color=color_hex,
            fill=True,
            fillColor=color_hex,
            fillOpacity=0.7,
            weight=2
        ).add_to(m)
    
    # Add a path line
    path_coordinates = merged_df[['latitude', 'longitude']].values.tolist()
    folium.PolyLine(
        path_coordinates,
        color='blue',
        weight=2,
        opacity=0.5
    ).add_to(m)
    
    # Add start and end markers
    if len(merged_df) > 0:
        folium.Marker(
            [merged_df.iloc[0]['latitude'], merged_df.iloc[0]['longitude']],
            popup='Start',
            icon=folium.Icon(color='green', icon='play')
        ).add_to(m)
        
        folium.Marker(
            [merged_df.iloc[-1]['latitude'], merged_df.iloc[-1]['longitude']],
            popup='End',
            icon=folium.Icon(color='red', icon='stop')
        ).add_to(m)
    
    # Save map
    m.save(output_file)
    print(f"Map saved to {output_file}")
    
    return m

def plot_vibration_statistics(merged_df, accel_df):
    """
    Create statistical plots of vibration data
    """
    print("Creating statistical plots...")
    
    fig, axes = plt.subplots(2, 2, figsize=(15, 10))
    
    # Plot 1: Vibration over time
    ax1 = axes[0, 0]
    ax1.plot(merged_df['time'], merged_df['vibration'], 'b-', linewidth=2)
    ax1.set_xlabel('Time (seconds)')
    ax1.set_ylabel('Vibration Intensity')
    ax1.set_title('Vibration Intensity Over Time')
    ax1.grid(True, alpha=0.3)
    
    # Plot 2: Vibration histogram
    ax2 = axes[0, 1]
    ax2.hist(merged_df['vibration'], bins=30, color='skyblue', edgecolor='black')
    ax2.set_xlabel('Vibration Intensity')
    ax2.set_ylabel('Frequency')
    ax2.set_title('Vibration Intensity Distribution')
    ax2.grid(True, alpha=0.3)
    
    # Plot 3: Raw accelerometer data
    ax3 = axes[1, 0]
    sample_size = min(1000, len(accel_df))  # Plot first 1000 points
    ax3.plot(accel_df['seconds_elapsed'][:sample_size], 
             accel_df['x'][:sample_size], label='X', alpha=0.7)
    ax3.plot(accel_df['seconds_elapsed'][:sample_size], 
             accel_df['y'][:sample_size], label='Y', alpha=0.7)
    ax3.plot(accel_df['seconds_elapsed'][:sample_size], 
             accel_df['z'][:sample_size], label='Z', alpha=0.7)
    ax3.set_xlabel('Time (seconds)')
    ax3.set_ylabel('Acceleration (m/s²)')
    ax3.set_title('Raw Accelerometer Data (First 1000 points)')
    ax3.legend()
    ax3.grid(True, alpha=0.3)
    
    # Plot 4: Vibration vs Speed
    ax4 = axes[1, 1]
    scatter = ax4.scatter(merged_df['speed'], merged_df['vibration'], 
                         c=merged_df['vibration'], cmap='RdYlGn_r', 
                         alpha=0.6, s=50)
    ax4.set_xlabel('Speed (m/s)')
    ax4.set_ylabel('Vibration Intensity')
    ax4.set_title('Vibration vs Speed')
    ax4.grid(True, alpha=0.3)
    plt.colorbar(scatter, ax=ax4, label='Vibration')
    
    plt.tight_layout()
    plt.savefig('vibration_statistics.png', dpi=300, bbox_inches='tight')
    print("Statistics plot saved to vibration_statistics.png")
    plt.show()

def print_summary_statistics(merged_df):
    """Print summary statistics"""
    print("\n" + "="*60)
    print("VIBRATION ANALYSIS SUMMARY")
    print("="*60)
    print(f"Total data points: {len(merged_df)}")
    print(f"Duration: {merged_df['time'].max():.2f} seconds")
    print(f"\nVibration Statistics:")
    print(f"  Mean: {merged_df['vibration'].mean():.4f}")
    print(f"  Std Dev: {merged_df['vibration'].std():.4f}")
    print(f"  Min: {merged_df['vibration'].min():.4f}")
    print(f"  Max: {merged_df['vibration'].max():.4f}")
    print(f"  Median: {merged_df['vibration'].median():.4f}")
    print(f"\nSpeed Statistics:")
    print(f"  Mean speed: {merged_df['speed'].mean():.2f} m/s")
    print(f"  Max speed: {merged_df['speed'].max():.2f} m/s")
    print("="*60 + "\n")

def main():
    """Main execution function"""
    print("\n" + "="*60)
    print("ROAD VIBRATION VISUALIZATION")
    print("="*60 + "\n")
    
    # Load data
    location_df, accel_df = load_data()
    
    # Calculate vibration intensity
    accel_df = calculate_vibration_intensity(accel_df)
    
    # Merge location and vibration data
    merged_df = merge_location_vibration(location_df, accel_df)
    
    if len(merged_df) == 0:
        print("Error: No data could be merged. Check if timestamps align.")
        return
    
    # Print summary statistics
    print_summary_statistics(merged_df)
    
    # Create visualization
    create_vibration_map(merged_df)
    
    # Create statistical plots
    plot_vibration_statistics(merged_df, accel_df)
    
    print("\n✅ Visualization complete!")
    print("📁 Output files:")
    print("   - vibration_map.html (interactive map)")
    print("   - vibration_statistics.png (statistical plots)")
    print("\nOpen vibration_map.html in a web browser to view the interactive map.")

if __name__ == "__main__":
    main()
