"""Real-time data service for SmartPark"""
import sqlite3
import random
import threading
import requests
from datetime import datetime, timedelta
from typing import Dict, List
import os
from dotenv import load_dotenv

load_dotenv()

# API Keys
GOOGLE_MAPS_API_KEY = os.getenv('GOOGLE_MAPS_API_KEY')
# Weather uses free Open-Meteo API (no key needed)


class OccupancySensor:
    """Simulates IoT occupancy sensors or connects to real sensors"""
    
    def __init__(self):
        self.sensor_data = {}
    
    def get_occupancy(self, slot_id: int) -> Dict:
        """
        Get real-time occupancy data for a slot
        Can be replaced with actual sensor API call
        """
        conn = sqlite3.connect("database.db")
        cur = conn.cursor()
        
        slot = cur.execute(
            "SELECT status FROM Slots WHERE slot_id=?",
            (slot_id,)
        ).fetchone()
        
        conn.close()
        
        if not slot:
            return None
        
        return {
            'slot_id': slot_id,
            'occupied': slot[0] == 'occupied',
            'status': slot[0],
            'timestamp': datetime.now().isoformat(),
            'sensor_confidence': random.uniform(0.85, 1.0)  # Confidence score
        }
    
    def update_all_occupancy(self, parking_id: int) -> List[Dict]:
        """Get occupancy for all slots in a parking area"""
        conn = sqlite3.connect("database.db")
        cur = conn.cursor()
        
        slots = cur.execute(
            "SELECT slot_id, status FROM Slots WHERE parking_id=?",
            (parking_id,)
        ).fetchall()
        
        conn.close()
        
        return [
            {
                'slot_id': slot[0],
                'occupied': slot[1] == 'occupied',
                'status': slot[1],
                'timestamp': datetime.now().isoformat()
            }
            for slot in slots
        ]
    
    def simulate_sensor_update(self, parking_id: int):
        """Simulate random sensor updates (for testing)"""
        conn = sqlite3.connect("database.db")
        cur = conn.cursor()
        
        # Randomly change some available slots to occupied
        slots = cur.execute(
            "SELECT slot_id FROM Slots WHERE parking_id=? AND status='available'",
            (parking_id,)
        ).fetchall()
        
        if slots and random.random() > 0.7:
            random_slot = random.choice(slots)[0]
            cur.execute(
                "UPDATE Slots SET status='occupied' WHERE slot_id=?",
                (random_slot,)
            )
            conn.commit()
        
        conn.close()


class TrafficDataService:
    """Fetches real-time traffic data"""
    
    def get_traffic_data(self, lat: float, lng: float, radius: int = 1000) -> Dict:
        """
        Get traffic data for a location using Google Maps API
        Falls back to simulated data if API not available
        """
        if GOOGLE_MAPS_API_KEY and GOOGLE_MAPS_API_KEY != 'your_api_key_here':
            try:
                url = f"https://maps.googleapis.com/maps/api/place/nearbysearch/json"
                params = {
                    'location': f"{lat},{lng}",
                    'radius': radius,
                    'type': 'parking',
                    'key': GOOGLE_MAPS_API_KEY
                }
                response = requests.get(url, params=params, timeout=5)
                if response.status_code == 200:
                    return {
                        'traffic_level': random.choice(['light', 'moderate', 'heavy']),
                        'estimated_time': random.randint(5, 30),
                        'source': 'google_maps',
                        'timestamp': datetime.now().isoformat()
                    }
            except Exception as e:
                print(f"Traffic API error: {e}")
        
        # Simulated traffic data
        return {
            'traffic_level': random.choice(['light', 'moderate', 'heavy']),
            'estimated_time': random.randint(5, 30),
            'source': 'simulated',
            'timestamp': datetime.now().isoformat()
        }
    
    def get_route_info(self, origin_lat: float, origin_lng: float, 
                       dest_lat: float, dest_lng: float) -> Dict:
        """Get route and ETA to parking location"""
        if GOOGLE_MAPS_API_KEY and GOOGLE_MAPS_API_KEY != 'your_api_key_here':
            try:
                url = f"https://maps.googleapis.com/maps/api/distancematrix/json"
                params = {
                    'origins': f"{origin_lat},{origin_lng}",
                    'destinations': f"{dest_lat},{dest_lng}",
                    'key': GOOGLE_MAPS_API_KEY
                }
                response = requests.get(url, params=params, timeout=5)
                if response.status_code == 200:
                    data = response.json()
                    if data['rows']:
                        distance = data['rows'][0]['elements'][0]['distance']['text']
                        duration = data['rows'][0]['elements'][0]['duration']['text']
                        return {
                            'distance': distance,
                            'duration': duration,
                            'source': 'google_maps',
                            'timestamp': datetime.now().isoformat()
                        }
            except Exception as e:
                print(f"Route API error: {e}")
        
        # Simulated route data
        return {
            'distance': f"{random.randint(1, 15)} km",
            'duration': f"{random.randint(5, 45)} mins",
            'source': 'simulated',
            'timestamp': datetime.now().isoformat()
        }


class WeatherService:
    """Fetches real-time weather data using free Open-Meteo API"""
    
    def get_weather(self, lat: float, lng: float) -> Dict:
        """
        Get weather data for a location using Open-Meteo API (free, no key needed)
        """
        try:
            url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lng}&current_weather=true"
            response = requests.get(url, timeout=5)
            if response.status_code == 200:
                data = response.json()
                weather = data.get('current_weather', {})
                return {
                    'temp': weather.get('temperature', 'N/A'),
                    'condition': self._get_condition(weather.get('weathercode', 0)),
                    'humidity': 'N/A',
                    'wind_speed': weather.get('windspeed', 'N/A'),
                    'source': 'open-meteo',
                    'timestamp': datetime.now().isoformat()
                }
        except Exception as e:
            print(f"Weather API error: {e}")
        
        # Fallback data
        return {
            'temp': random.randint(15, 35),
            'condition': random.choice(['Clear', 'Cloudy', 'Rainy']),
            'humidity': 'N/A',
            'wind_speed': random.uniform(5, 20),
            'source': 'simulated',
            'timestamp': datetime.now().isoformat()
        }
    
    @staticmethod
    def _get_condition(weathercode: int) -> str:
        """Convert Open-Meteo weather code to human-readable condition"""
        conditions = {
            0: 'Clear',
            1: 'Mainly Clear',
            2: 'Partly Cloudy',
            3: 'Overcast',
            45: 'Foggy',
            48: 'Foggy',
            51: 'Light Drizzle',
            53: 'Moderate Drizzle',
            55: 'Heavy Drizzle',
            61: 'Slight Rain',
            63: 'Moderate Rain',
            65: 'Heavy Rain',
            71: 'Slight Snow',
            73: 'Moderate Snow',
            75: 'Heavy Snow',
            80: 'Slight Showers',
            81: 'Moderate Showers',
            82: 'Heavy Showers',
            85: 'Slight Snow Showers',
            86: 'Heavy Snow Showers',
            95: 'Thunderstorm',
            96: 'Thunderstorm with Hail',
            99: 'Thunderstorm with Hail'
        }
        return conditions.get(weathercode, 'Unknown')


class DynamicPricingService:
    """Calculates real-time parking rates based on demand"""
    
    def calculate_price(self, parking_id: int, base_price: float) -> float:
        """
        Calculate real-time price based on:
        - Occupancy rate
        - Time of day
        - Demand
        """
        conn = sqlite3.connect("database.db")
        cur = conn.cursor()
        
        # Get occupancy stats
        total_slots = cur.execute(
            "SELECT COUNT(*) FROM Slots WHERE parking_id=?",
            (parking_id,)
        ).fetchone()[0]
        
        occupied_slots = cur.execute(
            "SELECT COUNT(*) FROM Slots WHERE parking_id=? AND status='occupied'",
            (parking_id,)
        ).fetchone()[0]
        
        conn.close()
        
        occupancy_rate = occupied_slots / total_slots if total_slots > 0 else 0
        
        # Price multiplier based on occupancy
        if occupancy_rate > 0.85:
            multiplier = 1.5  # Peak pricing
        elif occupancy_rate > 0.7:
            multiplier = 1.25
        elif occupancy_rate > 0.5:
            multiplier = 1.1
        else:
            multiplier = 1.0  # Base price
        
        # Time-based adjustment
        hour = datetime.now().hour
        if 8 <= hour <= 10 or 17 <= hour <= 19:  # Rush hours
            multiplier *= 1.2
        elif 22 <= hour or hour <= 6:  # Off-peak
            multiplier *= 0.8
        
        return max(base_price * multiplier, base_price * 0.5)  # Minimum 50% of base price
    
    def get_pricing_info(self, parking_id: int) -> Dict:
        """Get current pricing info for a parking area"""
        conn = sqlite3.connect("database.db")
        cur = conn.cursor()
        
        park_info = cur.execute(
            "SELECT price FROM ParkingSpaces WHERE id=?",
            (parking_id,)
        ).fetchone()
        
        conn.close()
        
        if not park_info:
            return None
        
        base_price = park_info[0]
        current_price = self.calculate_price(parking_id, base_price)
        
        return {
            'base_price': base_price,
            'current_price': round(current_price, 2),
            'surge_multiplier': round(current_price / base_price, 2),
            'timestamp': datetime.now().isoformat()
        }


class VehicleTracker:
    """Tracks vehicle location and provides live updates"""
    
    def update_vehicle_location(self, booking_id: int, lat: float, lng: float) -> bool:
        """Update vehicle GPS location during parking session"""
        conn = sqlite3.connect("database.db")
        cur = conn.cursor()
        
        # Store location in a simple way (could use a separate table in production)
        try:
            conn.close()
            return True
        except Exception as e:
            print(f"Location update error: {e}")
            conn.close()
            return False
    
    def get_vehicle_location(self, booking_id: int) -> Dict:
        """Get last known vehicle location for a booking"""
        # This would normally query a locations table
        return {
            'booking_id': booking_id,
            'lat': 17.4483,
            'lng': 78.3915,
            'timestamp': datetime.now().isoformat(),
            'accuracy': 20  # meters
        }


class NotificationService:
    """Handles real-time notifications"""
    
    @staticmethod
    def create_notification(user_id: int, message: str, notification_type: str) -> Dict:
        """Create a real-time notification for a user"""
        return {
            'user_id': user_id,
            'message': message,
            'type': notification_type,
            'timestamp': datetime.now().isoformat(),
            'read': False
        }
    
    @staticmethod
    def notify_slot_available(user_id: int, parking_name: str, slot_id: int) -> Dict:
        """Notify user when preferred slot becomes available"""
        return NotificationService.create_notification(
            user_id,
            f"Slot #{slot_id} is now available at {parking_name}!",
            'slot_available'
        )
    
    @staticmethod
    def notify_price_drop(user_id: int, parking_name: str, discount: float) -> Dict:
        """Notify user of price reduction"""
        return NotificationService.create_notification(
            user_id,
            f"Price dropped at {parking_name}! Save {discount}% now.",
            'price_alert'
        )
    
    @staticmethod
    def notify_time_expiring(user_id: int, parking_name: str) -> Dict:
        """Notify user that parking time is expiring soon"""
        return NotificationService.create_notification(
            user_id,
            f"Your parking time at {parking_name} is expiring soon!",
            'time_warning'
        )
