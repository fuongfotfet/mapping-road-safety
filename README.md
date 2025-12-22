# 🚗 Road Safety Analysis System

**Transform mobile sensor data into actionable road quality insights.**

A comprehensive web-based platform that analyzes road surface conditions by processing GPS and accelerometer data, automatically correlating high-vibration segments with street-level imagery from Mapillary for visual context and maintenance planning.

[![Python 3.13+](https://img.shields.io/badge/python-3.13+-blue.svg)](https://www.python.org/downloads/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.29+-FF4B4B.svg)](https://streamlit.io)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

---

## ✨ Features

### 🗺️ **Interactive Visualization**
- **3D Waveform Patterns**: Real-time vibration intensity displayed as sine waves along route
- **Color-Coded Severity**: Green (safe) to Red (dangerous) gradient mapping
- **Transparent Markers**: Clickable vibration points with hover tooltips
- **Dual Camera Icons**: Differentiated 360° panorama (cyan) vs regular photos (blue)

### 📊 **Advanced Data Processing**
- **Time-Synchronized Merging**: Correlates GPS (1Hz) with accelerometer (100Hz) data
- **Rolling Window Analysis**: 10-sample standard deviation for noise reduction
- **Normalized Scaling**: 0-1 range vibration intensity for consistent comparison
- **High-Vibration Detection**: Configurable threshold filtering (30-70%)

### 📷 **Mapillary Integration**
- **Intelligent Image Search**: Lookback strategy for front-facing camera positioning
- **Priority Selection**: Prefers specific users within 5m, then closest available
- **Dual Image Types**: 3 regular + 3 panoramic images per high-vibration point
- **Embedded Street View**: Toggle sidebar with interactive Mapillary viewer

### 📈 **Real-Time Signal Analysis**
- **3-Axis Accelerometer Charts**: Plotly.js interactive X/Y/Z visualization
- **Time-Series Display**: Millisecond-precision signal plotting
- **Click-to-Analyze**: Direct waveform interaction for detailed inspection

### 🌐 **Web Deployment**
- **Streamlit UI**: Drag-and-drop file upload, real-time progress tracking
- **Public Access**: ngrok tunnel for instant sharing (no server setup)
- **Fullscreen Mode**: Immersive map exploration with ESC to exit
- **Export Capability**: Download HTML maps and metadata CSV

---

## 🚀 Quick Start

### Prerequisites

```bash
Python 3.13+
Mapillary API Token (free at https://www.mapillary.com/developer)
```

### Installation

```bash
# Clone repository
git clone https://github.com/yourusername/mapping-road-safety.git
cd mapping-road-safety

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env and add your MAPILARY token
```

### Run Locally

```bash
streamlit run streamlit_app.py
# Access at http://localhost:8501
```

### Deploy Publicly (ngrok)

```bash
# Terminal 1: Start Streamlit
streamlit run streamlit_app.py

# Terminal 2: Create public tunnel
ngrok http 8501
# Share the https://[random].ngrok-free.app URL
```

---

## 📖 Usage Guide

### 1️⃣ **Upload Data Files**

**Location.csv** (GPS data):
```csv
time,latitude,longitude,speed,seconds_elapsed
1638316800000000000,21.028511,105.834160,5.2,0.0
1638316801000000000,21.028523,105.834175,5.5,1.0
```

**Accelerometer.csv** (Sensor data):
```csv
time,x,y,z
1638316800000000000,0.12,-0.05,9.81
1638316800010000000,0.15,-0.03,9.79
```

### 2️⃣ **Configure Parameters**

**Sidebar Settings:**
- ✅ **Enable Mapillary Search**: Toggle image collection
- 📊 **High Vibration Threshold**: 30-70% (default: 40%)
- 📏 **Search Radius**: 5-20m (default: 10m)
- 🔙 **Lookback Points**: 0-5 (default: 2)

### 3️⃣ **Generate Visualization**

Click **"🚀 Generate Visualization"** and wait for 4-stage processing:
1. ✅ Process vibration data (~5s)
2. ✅ Filter high vibration points (~1s)
3. ✅ Collect Mapillary images (~60-90s)
4. ✅ Generate interactive map (~2s)

### 4️⃣ **Explore Results**

**Map Interactions:**
- **Hover waveform**: See vibration percentage
- **Click waveform**: View 3-axis accelerometer signals
- **Hover camera**: See photographer, date, distance
- **Click camera**: Open Mapillary street view
- **Hover points**: See vibration and speed
- **ESC key**: Close sidebar

**Export Options:**
- 📥 **Download HTML Map**: Standalone interactive file
- 📥 **Download Metadata CSV**: Image locations and statistics

---

## 📁 Project Structure

```
mapping-road-safety/
├── streamlit_app.py              # Main Streamlit web application
├── full_road_safety_pipeline.py  # Complete CLI pipeline
├── collect_mapillary_images.py   # Mapillary API integration
├── visualize_mapbox_3d.py        # Standalone visualization
├── visualize_road_vibration.py   # Legacy Folium version
├── requirements.txt              # Python dependencies
├── .env                          # API tokens (not in git)
├── README.md                     # This file
├── TECHNICAL_REPORT.md           # Comprehensive documentation
└── data/                         # Sample datasets
    └── phuong_test/
        ├── Location.csv
        └── Accelerometer.csv
```

---

## 🛠️ Technical Details

### Data Processing Pipeline

```
Location.csv (2,000 pts)  ─┐
                            ├─> Time Window Merge (±0.5s)
Accelerometer.csv (200k) ─┘
                            │
                            ↓
                    Calculate Magnitude
                    √(x² + y² + z²)
                            │
                            ↓
                    Rolling Std Dev (window=10)
                            │
                            ↓
                    Normalize (0-1 range)
                            │
                            ↓
                    Filter High Vibration (≥40%)
                            │
                            ↓
                    Mapillary API Search
                    (Lookback strategy)
                            │
                            ↓
                    Generate Waveforms
                    (Perpendicular sine waves)
                            │
                            ↓
                    Render Interactive Map
                    (Leaflet + Plotly)
```

### Mapillary Image Selection Logic

```
For each high-vibration point at index N:
    1. Search at index (N - lookback_points)
    2. Create 20m × 20m bounding box
    3. Fetch all images via API
    4. Calculate Haversine distance
    5. Priority sort:
       a. hn_front_1 within 5m (3 images)
       b. Closest regular images (fill to 3)
       c. Closest 360° panoramas (3 images)
    6. Total: 6 images per point
```

### Waveform Generation Algorithm

```python
For each segment (point_i → point_i+1):
    direction = (lon₂-lon₁, lat₂-lat₁)
    perpendicular = rotate(direction, 90°)
    
    for t in [0, 0.1, 0.2, ..., 1.0]:
        base_position = interpolate(point_i, point_i+1, t)
        amplitude = vibration_norm × 0.0002
        offset = amplitude × sin(t × 4π)
        wave_position = base_position + offset × perpendicular
        
    create_polyline(wave_positions, color=vibration_color)
```

---

## 🎯 Use Cases

### 🏛️ **Municipal Infrastructure**
- Identify deteriorated road segments for repair prioritization
- Generate evidence-based maintenance budgets
- Track road quality improvements over time

### 🚴 **Cycling Infrastructure**
- Plan safe bike lane routes avoiding high-vibration areas
- Assess road smoothness for cycling network expansion
- Validate pavement improvements for cyclist safety

### 🚌 **Public Transit**
- Optimize bus routes to minimize vehicle wear
- Monitor route conditions for passenger comfort
- Schedule proactive maintenance based on vibration data

### 🚨 **Emergency Response**
- Post-disaster rapid road damage assessment
- Real-time routing updates for emergency vehicles
- Infrastructure resilience evaluation

### 🔬 **Research & Academia**
- Transportation engineering studies
- Multi-modal vibration pattern analysis
- Machine learning training datasets

---

## 📊 Performance Metrics

| Metric | Value | Notes |
|--------|-------|-------|
| Data Processing | 5-10s | 2k locations + 200k accel readings |
| API Collection | 60-90s | 50 high-vib points @ 1.5s/request |
| Map Rendering | 2-3s | 1k waveforms + 300 cameras |
| Total Runtime | 70-100s | End-to-end for typical route |

**Optimization Tips:**
- Reduce search radius for faster API calls
- Increase vibration threshold to limit search points
- Use cached results for repeated area analysis

---

## 🔐 Security & Privacy

### API Key Management
```bash
# .env file (never commit)
MAPILARY=your_token_here
MAPBOX_TOKEN=optional_token
```

### Data Privacy
- ✅ No server-side storage (session-only)
- ✅ HTTPS encryption via ngrok
- ✅ User controls data sharing
- ⚠️ GPS coordinates visible in exports

### Production Recommendations
- Use paid ngrok plan for custom domains
- Implement authentication for sensitive data
- Add rate limiting per user
- Enable audit logging

---

## 🐛 Troubleshooting

### Common Issues

**"No columns to parse from file"**
```bash
# Check CSV format
head -n 5 Location.csv
# Ensure headers exist and file is UTF-8 encoded
```

**"Mapillary token not found"**
```bash
# Verify .env file
cat .env | grep MAPILARY
# Get token at: https://www.mapillary.com/dashboard/developers
```

**"No images found within radius"**
```bash
# Increase search radius (10m → 20m)
# Check Mapillary coverage: https://www.mapillary.com/app
# Verify internet connection
```

**"Timeout errors"**
```bash
# Reduce file size (split large datasets)
# Check API rate limits
# Wait and retry (exponential backoff)
```

---

## 📚 Documentation

- 📖 **[Technical Report](TECHNICAL_REPORT.md)**: Comprehensive system documentation
- 🔧 **[API Reference](TECHNICAL_REPORT.md#appendix-a-api-reference)**: Mapillary integration details
- 🎨 **[Color Scheme](TECHNICAL_REPORT.md#appendix-c-color-scheme-reference)**: Visualization standards
- 📊 **[Data Format](TECHNICAL_REPORT.md#appendix-b-data-format-specifications)**: CSV schema reference

---

## 🛣️ Roadmap

### ✅ Version 1.0 (Current)
- [x] Streamlit web interface
- [x] Waveform visualization
- [x] Mapillary integration
- [x] ngrok deployment

### 🚧 Version 1.1 (Q1 2026)
- [ ] Multi-route comparison
- [ ] PDF report generation
- [ ] Mobile app (iOS/Android)
- [ ] Real-time streaming mode

### 🔮 Version 2.0 (Q2 2026)
- [ ] Machine learning classification
- [ ] Predictive maintenance alerts
- [ ] OpenStreetMap integration
- [ ] Public API for third parties

---

## 🤝 Contributing

Contributions welcome! Please follow these guidelines:

1. Fork the repository
2. Create feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit changes (`git commit -m 'Add AmazingFeature'`)
4. Push to branch (`git push origin feature/AmazingFeature`)
5. Open Pull Request

**Development Setup:**
```bash
# Install dev dependencies
pip install -r requirements-dev.txt

# Run tests
pytest tests/

# Code formatting
black streamlit_app.py
flake8 streamlit_app.py
```

---

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

---

## 👥 Authors

- **Road Safety Analysis Team** - Initial work

---

## 🙏 Acknowledgments

- **Mapillary**: Street-level imagery API
- **OpenStreetMap**: Base map tiles
- **Streamlit**: Web framework
- **Plotly**: Interactive charting
- **Leaflet**: Map visualization library

---

## 📧 Contact

- **Issues**: [GitHub Issues](https://github.com/yourusername/mapping-road-safety/issues)
- **Discussions**: [GitHub Discussions](https://github.com/yourusername/mapping-road-safety/discussions)
- **Email**: road-safety@example.com

---

## 📈 Project Status

🟢 **Active Development** - Regular updates and maintenance

**Latest Release:** v1.0.0 (December 22, 2025)

**Next Milestone:** Multi-route comparison (Target: Q1 2026)

---

**Made with ❤️ for safer roads**
