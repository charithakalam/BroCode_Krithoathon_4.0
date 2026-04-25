"""WebSocket event handlers for real-time updates"""
from flask_socketio import emit, join_room, leave_room
from realtime_service import (
    OccupancySensor, TrafficDataService, WeatherService, 
    DynamicPricingService, VehicleTracker, NotificationService
)
from datetime import datetime

# Initialize services
sensor = OccupancySensor()
traffic = TrafficDataService()
weather = WeatherService()
pricing = DynamicPricingService()
tracker = VehicleTracker()


def register_websocket_events(socketio):
    """Register all WebSocket event handlers"""
    
    @socketio.on('connect')
    def handle_connect():
        print(f"Client connected: {socketio.request.sid}")
        emit('response', {'data': 'Connected to real-time server'})
    
    @socketio.on('disconnect')
    def handle_disconnect():
        print(f"Client disconnected: {socketio.request.sid}")
    
    # ============ Occupancy Updates ============
    @socketio.on('subscribe_occupancy')
    def handle_occupancy_subscription(data):
        """Subscribe to real-time occupancy updates for a parking area"""
        parking_id = data.get('parking_id')
        room = f"parking_{parking_id}"
        join_room(room)
        
        # Send initial occupancy data
        occupancy_data = sensor.update_all_occupancy(parking_id)
        emit('occupancy_update', {
            'parking_id': parking_id,
            'slots': occupancy_data,
            'timestamp': datetime.now().isoformat()
        })
    
    @socketio.on('unsubscribe_occupancy')
    def handle_unsubscribe_occupancy(data):
        """Unsubscribe from occupancy updates"""
        parking_id = data.get('parking_id')
        room = f"parking_{parking_id}"
        leave_room(room)
    
    # ============ Traffic Updates ============
    @socketio.on('get_traffic')
    def handle_traffic_request(data):
        """Get traffic data for a location"""
        lat = data.get('lat')
        lng = data.get('lng')
        
        if lat is None or lng is None:
            emit('error', {'message': 'Missing coordinates'})
            return
        
        traffic_data = traffic.get_traffic_data(lat, lng)
        emit('traffic_data', traffic_data)
    
    @socketio.on('get_route')
    def handle_route_request(data):
        """Get route information to parking"""
        origin_lat = data.get('origin_lat')
        origin_lng = data.get('origin_lng')
        dest_lat = data.get('dest_lat')
        dest_lng = data.get('dest_lng')
        
        if None in [origin_lat, origin_lng, dest_lat, dest_lng]:
            emit('error', {'message': 'Missing coordinates'})
            return
        
        route_data = traffic.get_route_info(origin_lat, origin_lng, dest_lat, dest_lng)
        emit('route_data', route_data)
    
    # ============ Weather Updates ============
    @socketio.on('get_weather')
    def handle_weather_request(data):
        """Get weather data for a location"""
        lat = data.get('lat')
        lng = data.get('lng')
        
        if lat is None or lng is None:
            emit('error', {'message': 'Missing coordinates'})
            return
        
        weather_data = weather.get_weather(lat, lng)
        emit('weather_data', weather_data)
    
    # ============ Pricing Updates ============
    @socketio.on('get_pricing')
    def handle_pricing_request(data):
        """Get dynamic pricing for a parking area"""
        parking_id = data.get('parking_id')
        
        if parking_id is None:
            emit('error', {'message': 'Missing parking_id'})
            return
        
        pricing_data = pricing.get_pricing_info(parking_id)
        if pricing_data:
            emit('pricing_data', pricing_data)
        else:
            emit('error', {'message': 'Parking area not found'})
    
    # ============ Vehicle Tracking ============
    @socketio.on('update_location')
    def handle_location_update(data):
        """Update vehicle location during parking session"""
        booking_id = data.get('booking_id')
        lat = data.get('lat')
        lng = data.get('lng')
        
        if None in [booking_id, lat, lng]:
            emit('error', {'message': 'Missing data'})
            return
        
        success = tracker.update_vehicle_location(booking_id, lat, lng)
        if success:
            emit('location_updated', {'booking_id': booking_id, 'timestamp': datetime.now().isoformat()})
        else:
            emit('error', {'message': 'Failed to update location'})
    
    @socketio.on('get_vehicle_location')
    def handle_get_location(data):
        """Get current vehicle location"""
        booking_id = data.get('booking_id')
        
        if booking_id is None:
            emit('error', {'message': 'Missing booking_id'})
            return
        
        location = tracker.get_vehicle_location(booking_id)
        emit('vehicle_location', location)
    
    # ============ Notifications ============
    @socketio.on('subscribe_notifications')
    def handle_notification_subscription(data):
        """Subscribe to user notifications"""
        user_id = data.get('user_id')
        room = f"user_{user_id}"
        join_room(room)
        emit('notification_subscribed', {'user_id': user_id})
    
    # ============ Live Occupancy Simulation (for testing) ============
    @socketio.on('start_simulation')
    def handle_start_simulation(data):
        """Start real-time occupancy simulation"""
        parking_id = data.get('parking_id')
        
        def simulate():
            import time
            import threading
            
            def run_simulation():
                for _ in range(10):  # Run for 10 iterations
                    sensor.simulate_sensor_update(parking_id)
                    occupancy_data = sensor.update_all_occupancy(parking_id)
                    socketio.emit('occupancy_update', {
                        'parking_id': parking_id,
                        'slots': occupancy_data,
                        'timestamp': datetime.now().isoformat()
                    }, room=f"parking_{parking_id}")
                    time.sleep(2)  # Update every 2 seconds
            
            thread = threading.Thread(target=run_simulation)
            thread.daemon = True
            thread.start()
        
        simulate()
        emit('simulation_started', {'parking_id': parking_id})
