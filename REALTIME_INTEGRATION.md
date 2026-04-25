# SmartPark Real-Time Integration Guide

## Overview
Your SmartPark application now includes full real-time data integration with:
- **Live occupancy updates** from IoT sensors
- **Dynamic pricing** based on demand
- **Weather data** for parking areas
- **Traffic information** to parking locations
- **Vehicle GPS tracking** during parking sessions
- **Push notifications** for alerts

## Installation

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure API Keys
Edit `.env` file with your API keys:
```env
# Weather uses free Open-Meteo API (no key needed)
GOOGLE_MAPS_API_KEY=your_api_key_here
```

**Get API Keys:**
- Google Maps: https://developers.google.com/maps (Optional - uses simulated data if not provided)

### 3. Run the Application
```bash
python app.py
```

The app runs on `http://localhost:5001` with WebSocket support enabled.

## Features

### 1. Live Occupancy Updates
**What it does:** Monitors parking slot availability in real-time

**How to use:**
```javascript
// Subscribe to occupancy updates
smartparkClient.subscribeOccupancy(parkingId, (data) => {
    console.log('Available slots:', data.available_slots);
    console.log('Occupancy rate:', data.occupancy_rate + '%');
});
```

**API Endpoint:**
```bash
GET /api/occupancy/<parking_id>
```

**Response:**
```json
{
    "parking_id": 1,
    "total_slots": 24,
    "occupied_slots": 18,
    "available_slots": 6,
    "occupancy_rate": 75.0,
    "slots": [
        {
            "slot_id": 1,
            "occupied": false,
            "status": "available",
            "timestamp": "2024-04-25T10:30:00"
        }
    ]
}
```

### 2. Dynamic Pricing
**What it does:** Adjusts parking rates based on occupancy, time of day, and demand

**How to use:**
```javascript
// Get current pricing
smartparkClient.getPricing(parkingId);
```

**Pricing Logic:**
- **Occupancy > 85%:** 1.5x base price (peak)
- **Occupancy 70-85%:** 1.25x base price
- **Occupancy 50-70%:** 1.1x base price
- **Occupancy < 50%:** 1.0x base price (base)
- **Rush hours (8-10 AM, 5-7 PM):** +20% multiplier
- **Off-peak (10 PM - 6 AM):** -20% multiplier
- **Minimum:** 50% of base price

**API Endpoint:**
```bash
GET /api/pricing/<parking_id>
```

**Response:**
```json
{
    "base_price": 50,
    "current_price": 62.5,
    "surge_multiplier": 1.25,
    "timestamp": "2024-04-25T10:30:00"
}
```

### 3. Weather Data
**What it does:** Provides real-time weather for parking areas (using free Open-Meteo API)

**How to use:**
```javascript
// Get weather for location (uses navigator.geolocation automatically)
smartparkClient.getWeather(latitude, longitude);
```

**API Endpoint:**
```bash
GET /api/weather/<latitude>/<longitude>
```

**Response:**
```json
{
    "temp": 28,
    "condition": "Clear",
    "humidity": "N/A",
    "wind_speed": 12.5,
    "source": "open-meteo",
    "timestamp": "2024-04-25T10:30:00"
}
```

**Note:** Weather automatically updates based on user's device location (navigator.geolocation). No API key required!

### 4. Traffic Information
**What it does:** Gets traffic conditions and ETAs to parking locations

**How to use:**
```javascript
// Get traffic data
smartparkClient.getTraffic(latitude, longitude);

// Get route to parking
smartparkClient.getRoute(
    originLat, originLng,
    destLat, destLng
);
```

**API Endpoints:**
```bash
GET /api/traffic/<latitude>/<longitude>
GET /api/route?origin_lat=X&origin_lng=Y&dest_lat=Z&dest_lng=W
```

**Response:**
```json
{
    "distance": "5.2 km",
    "duration": "15 mins",
    "traffic_level": "moderate",
    "estimated_time": 18,
    "source": "google_maps",
    "timestamp": "2024-04-25T10:30:00"
}
```

### 5. Vehicle GPS Tracking
**What it does:** Tracks vehicle location during parking sessions

**How to use:**
```javascript
// Update vehicle location
smartparkClient.updateVehicleLocation(bookingId, latitude, longitude);

// Get vehicle location
smartparkClient.getVehicleLocation(bookingId);
```

### 6. Push Notifications
**What it does:** Sends real-time alerts to users

**Types of notifications:**
- **Slot available:** When preferred parking slots become free
- **Price drops:** When parking rates decrease
- **Time warnings:** When parking session is expiring
- **Booking reminders:** Reservation confirmations

**How to subscribe:**
```javascript
smartparkClient.subscribeNotifications(userId);
```

## Browser Geolocation (navigator.geolocation)

**What it does:** Automatically detects user's location for weather, traffic, and nearby parking

**Features:**
- **Auto-init:** Location requested when page loads
- **Continuous tracking:** Optional periodic location updates
- **Fallback:** Uses default coordinates if user denies permission
- **Accuracy:** Includes accuracy estimate in meters

**How to use:**

```javascript
// Get current user location
const location = smartparkClient.getUserLocation();
console.log(location);
// Output: { lat: 17.45, lng: 78.39, accuracy: 25 }

// Track location continuously (every 60 seconds)
smartparkClient.trackLocation((location) => {
    console.log('User moved to:', location);
}, 60000);

// Update pricing/weather based on user location
if (location) {
    fetch(`/api/weather/${location.lat}/${location.lng}`)
        .then(r => r.json())
        .then(data => console.log('Local weather:', data));
}
```

**Browser Permission:**
- User will see permission popup on first visit
- Choose "Allow" to enable location features
- Can be changed in browser settings anytime

**Privacy:**
- Location stays on user's device
- Only sent to your SmartPark server
- No third-party tracking

## WebSocket Events

### Client → Server
- `subscribe_occupancy` - Subscribe to slot updates
- `unsubscribe_occupancy` - Unsubscribe from updates
- `get_traffic` - Request traffic data
- `get_route` - Request route info
- `get_weather` - Request weather
- `get_pricing` - Request pricing
- `update_location` - Send GPS coordinates
- `get_vehicle_location` - Get current location
- `subscribe_notifications` - Subscribe to alerts
- `start_simulation` - Start demo occupancy simulation

### Server → Client
- `occupancy_update` - Real-time slot availability
- `traffic_data` - Current traffic info
- `route_data` - Route information
- `weather_data` - Weather conditions
- `pricing_data` - Current pricing
- `vehicle_location` - GPS coordinates
- `notification_subscribed` - Subscription confirmed

## Usage Examples

### Example 1: Real-time Slot Monitoring Dashboard
```html
<div id="occupancy-display"></div>
<div id="pricing-display"></div>

<script src="https://cdn.socket.io/4.5.4/socket.io.min.js"></script>
<script src="/static/realtime.js"></script>

<script>
const parkingId = 1;

// Subscribe to real-time updates
smartparkClient.subscribeOccupancy(parkingId, (data) => {
    const html = `
        <h3>Occupancy: ${data.occupancy_rate}%</h3>
        <p>Available: ${data.available_slots}/${data.total_slots}</p>
    `;
    document.getElementById('occupancy-display').innerHTML = html;
});

// Get pricing
fetch(`/api/pricing/${parkingId}`)
    .then(r => r.json())
    .then(data => {
        document.getElementById('pricing-display').innerHTML = 
            `Current Price: ₹${data.current_price}`;
    });
</script>
```

### Example 2: Smart Route Planning
```javascript
// Get user's current location (requires user permission)
navigator.geolocation.getCurrentPosition((position) => {
    const originLat = position.coords.latitude;
    const originLng = position.coords.longitude;

    // Get route to parking
    smartparkClient.getRoute(
        originLat, originLng,
        17.4483, 78.3915  // Parking coordinates
    );
});
```

### Example 3: Location Tracking During Parking
```javascript
// When user enters parking
const bookingId = 123;

// Update location periodically (every 10 seconds)
setInterval(() => {
    navigator.geolocation.getCurrentPosition((position) => {
        smartparkClient.updateVehicleLocation(
            bookingId,
            position.coords.latitude,
            position.coords.longitude
        );
    });
}, 10000);
```

### Example 4: Enable Occupancy Simulation (for testing)
```javascript
// Start demo: slots will randomly change status
smartparkClient.startOccupancySimulation(parkingId);
```

## Architecture

### Services
1. **OccupancySensor** - IoT sensor data integration
2. **TrafficDataService** - Google Maps API integration
3. **WeatherService** - OpenWeather API integration
4. **DynamicPricingService** - Real-time pricing calculations
5. **VehicleTracker** - GPS location management
6. **NotificationService** - Alert management

### Frontend
- `realtime.js` - WebSocket client library
- Socket.IO for real-time communication
- Auto-updating UI elements

### Backend
- Flask WebSocket handlers
- SQLite database for persistence
- API endpoints for HTTP requests

## Fallback Behavior
- **Weather:** Open-Meteo (always works, free API)
- **Traffic:** Random traffic levels if Google Maps API not configured
- **Routes:** Simulated distances and durations if Google Maps API not configured
- **Location:** Default coordinates (Hyderabad) if geolocation denied

Perfect for testing and development!

## Security Considerations
1. **API Keys:** Keep `.env` file secure, never commit to git
2. **User Sessions:** WebSocket events require active Flask session
3. **Data Validation:** All input is validated before processing
4. **Rate Limiting:** Implement in production (use Flask-Limiter)
5. **Geolocation Privacy:** 
   - Only collected with explicit user permission
   - HTTPS required for geolocation (not HTTP)
   - User can disable in browser settings anytime
   - Location never shared with third parties

## Performance Tips
1. **Batch Updates:** Subscribe once, receive multiple updates
2. **Polling Intervals:** Default 30 seconds (adjustable)
3. **WebSocket Compression:** Enabled by default
4. **Database Indexes:** Add on high-query columns for production

## Troubleshooting

### WebSocket Connection Failed
- Check if Flask-SocketIO is installed: `pip install flask-socketio`
- Ensure cors_allowed_origins is set correctly
- Check browser console for errors

### No Occupancy Updates
- Verify parking_id is correct
- Check if OccupancySensor has slot data
- Check browser network tab for WebSocket connection

### Weather Not Showing
- Open-Meteo should always work (free API)
- Check browser console for errors
- Verify coordinates are correct

### Geolocation Not Working
- Use HTTPS (geolocation requires secure context)
- Check if user granted permission (see browser address bar)
- Use developer tools to simulate location: DevTools > Sensors > Location
- Check browser privacy settings

### Location Stuck at Default Coordinates
- User may have denied geolocation permission
- Check browser permission settings
- Ask user to enable location in browser settings
- Manually enter coordinates as fallback

### Database Lock Error
- SQLite has limited concurrent write access
- In production, upgrade to PostgreSQL or MySQL
- Reduce write frequency in high-traffic scenarios

## Next Steps
1. Add real IoT sensor integration
2. Implement push notification service (Firebase, OneSignal)
3. Add machine learning for price optimization
4. Create mobile app with native location tracking
5. Integrate payment gateway for dynamic pricing
6. Add analytics dashboard with real-time metrics

## Support
For issues or questions, check:
- Real-time data logs: Check Flask debug output
- Browser console: Check for JavaScript errors
- API responses: Use browser DevTools Network tab
