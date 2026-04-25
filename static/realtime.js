/**
 * SmartPark Real-time Data Client
 * Handles WebSocket connections and real-time updates
 */

class SmartParkRealtimeClient {
    constructor(url = null) {
        this.url = url || window.location.href;
        this.socket = null;
        this.subscriptions = {};
        this.userLocation = null;
        this.initSocket();
        this.initGeolocation();
    }

    initGeolocation() {
        // Request user's location on app start
        if ('geolocation' in navigator) {
            navigator.geolocation.getCurrentPosition(
                (position) => {
                    this.userLocation = {
                        lat: position.coords.latitude,
                        lng: position.coords.longitude,
                        accuracy: position.coords.accuracy
                    };
                    console.log('Location obtained:', this.userLocation);
                    // Auto-load weather for user's location
                    this.getWeather(this.userLocation.lat, this.userLocation.lng);
                },
                (error) => {
                    console.warn('Geolocation error:', error.message);
                    // Use default coordinates (Hyderabad)
                    this.userLocation = {
                        lat: 17.4483,
                        lng: 78.3915,
                        accuracy: null
                    };
                }
            );
        } else {
            console.warn('Geolocation not supported');
        }
    }

    getUserLocation() {
        return this.userLocation;
    }

    trackLocation(callback, interval = 30000) {
        /**
         * Continuously track user's location
         * @param callback Function to call with location updates
         * @param interval Update interval in milliseconds (default 30 seconds)
         */
        if (!('geolocation' in navigator)) {
            console.error('Geolocation not supported');
            return;
        }

        setInterval(() => {
            navigator.geolocation.getCurrentPosition(
                (position) => {
                    this.userLocation = {
                        lat: position.coords.latitude,
                        lng: position.coords.longitude,
                        accuracy: position.coords.accuracy,
                        timestamp: new Date().toISOString()
                    };
                    if (callback) callback(this.userLocation);
                },
                (error) => {
                    console.warn('Location tracking error:', error.message);
                }
            );
        }, interval);
    }

    initSocket() {
        // Import socketio library - add to your HTML: <script src="https://cdn.socket.io/4.5.4/socket.io.min.js"></script>
        if (typeof io === 'undefined') {
            console.error('Socket.IO library not loaded. Add: <script src="https://cdn.socket.io/4.5.4/socket.io.min.js"></script>');
            return;
        }

        this.socket = io();

        this.socket.on('connect', () => {
            console.log('Connected to real-time server');
            this.onConnect();
        });

        this.socket.on('disconnect', () => {
            console.log('Disconnected from real-time server');
        });

        this.socket.on('error', (error) => {
            console.error('WebSocket error:', error);
        });

        // Occupancy updates
        this.socket.on('occupancy_update', (data) => {
            this.onOccupancyUpdate(data);
        });

        // Traffic data
        this.socket.on('traffic_data', (data) => {
            this.onTrafficData(data);
        });

        // Route info
        this.socket.on('route_data', (data) => {
            this.onRouteData(data);
        });

        // Weather data
        this.socket.on('weather_data', (data) => {
            this.onWeatherData(data);
        });

        // Pricing data
        this.socket.on('pricing_data', (data) => {
            this.onPricingData(data);
        });

        // Vehicle location
        this.socket.on('vehicle_location', (data) => {
            this.onVehicleLocation(data);
        });

        // Notifications
        this.socket.on('notification_subscribed', (data) => {
            console.log('Notifications subscribed');
        });
    }

    // ============ Occupancy ============
    subscribeOccupancy(parkingId, callback) {
        this.subscriptions[`occupancy_${parkingId}`] = callback;
        this.socket.emit('subscribe_occupancy', { parking_id: parkingId });
    }

    unsubscribeOccupancy(parkingId) {
        this.socket.emit('unsubscribe_occupancy', { parking_id: parkingId });
        delete this.subscriptions[`occupancy_${parkingId}`];
    }

    startOccupancySimulation(parkingId) {
        this.socket.emit('start_simulation', { parking_id: parkingId });
    }

    onOccupancyUpdate(data) {
        const key = `occupancy_${data.parking_id}`;
        if (this.subscriptions[key]) {
            this.subscriptions[key](data);
        }
        // Update UI
        this.updateOccupancyUI(data);
    }

    // ============ Traffic ============
    getTraffic(lat, lng) {
        this.socket.emit('get_traffic', { lat, lng });
    }

    onTrafficData(data) {
        const key = 'traffic_data';
        if (this.subscriptions[key]) {
            this.subscriptions[key](data);
        }
        this.updateTrafficUI(data);
    }

    // ============ Route ============
    getRoute(originLat, originLng, destLat, destLng) {
        this.socket.emit('get_route', {
            origin_lat: originLat,
            origin_lng: originLng,
            dest_lat: destLat,
            dest_lng: destLng
        });
    }

    onRouteData(data) {
        if (this.subscriptions['route_data']) {
            this.subscriptions['route_data'](data);
        }
        this.updateRouteUI(data);
    }

    // ============ Weather ============
    getWeather(lat, lng) {
        this.socket.emit('get_weather', { lat, lng });
    }

    onWeatherData(data) {
        if (this.subscriptions['weather_data']) {
            this.subscriptions['weather_data'](data);
        }
        this.updateWeatherUI(data);
    }

    // ============ Pricing ============
    getPricing(parkingId) {
        this.socket.emit('get_pricing', { parking_id: parkingId });
    }

    onPricingData(data) {
        if (this.subscriptions['pricing_data']) {
            this.subscriptions['pricing_data'](data);
        }
        this.updatePricingUI(data);
    }

    // ============ Vehicle Tracking ============
    updateVehicleLocation(bookingId, lat, lng) {
        this.socket.emit('update_location', {
            booking_id: bookingId,
            lat,
            lng
        });
    }

    getVehicleLocation(bookingId) {
        this.socket.emit('get_vehicle_location', { booking_id: bookingId });
    }

    onVehicleLocation(data) {
        if (this.subscriptions['vehicle_location']) {
            this.subscriptions['vehicle_location'](data);
        }
    }

    // ============ Notifications ============
    subscribeNotifications(userId) {
        this.socket.emit('subscribe_notifications', { user_id: userId });
    }

    // ============ UI Update Methods ============
    updateOccupancyUI(data) {
        // Update slot visualization
        const occupancyElement = document.getElementById('occupancy-display');
        if (occupancyElement) {
            const occupied = data.slots.filter(s => s.occupied).length;
            const total = data.slots.length;
            occupancyElement.innerHTML = `
                <div class="occupancy-info">
                    <div class="occupancy-rate">${Math.round((occupied/total)*100)}%</div>
                    <div class="occupancy-text">${total - occupied}/${total} slots available</div>
                </div>
            `;
        }

        // Update individual slot status
        data.slots.forEach(slot => {
            const slotElement = document.getElementById(`slot-${slot.slot_id}`);
            if (slotElement) {
                slotElement.className = `slot-item ${slot.status}`;
            }
        });
    }

    updateTrafficUI(data) {
        const trafficElement = document.getElementById('traffic-display');
        if (trafficElement) {
            trafficElement.innerHTML = `
                <div class="traffic-info">
                    <strong>Traffic Level:</strong> ${data.traffic_level}
                    <strong>Est. Time:</strong> ${data.estimated_time} mins
                </div>
            `;
        }
    }

    updateRouteUI(data) {
        const routeElement = document.getElementById('route-display');
        if (routeElement) {
            routeElement.innerHTML = `
                <div class="route-info">
                    <strong>Distance:</strong> ${data.distance}
                    <strong>Duration:</strong> ${data.duration}
                </div>
            `;
        }
    }

    updateWeatherUI(data) {
        const weatherElement = document.getElementById('weather-display');
        if (weatherElement) {
            weatherElement.innerHTML = `
                <div class="weather-info">
                    <strong>${data.condition}</strong>
                    <strong>Temp:</strong> ${data.temp}°C
                    <strong>Humidity:</strong> ${data.humidity}%
                </div>
            `;
        }
    }

    updatePricingUI(data) {
        const pricingElement = document.getElementById('pricing-display');
        if (pricingElement) {
            const discount = data.surge_multiplier > 1 ? 'Surge' : 'Discount';
            pricingElement.innerHTML = `
                <div class="pricing-info">
                    <strong>Base:</strong> ₹${data.base_price}
                    <strong>Current:</strong> ₹${data.current_price}
                    <strong>${discount}:</strong> ${data.surge_multiplier}x
                </div>
            `;
        }
    }

    // Hooks for custom implementations
    onConnect() {
        console.log('Override onConnect() for custom behavior');
    }
}

// Global instance
const smartparkClient = new SmartParkRealtimeClient();
