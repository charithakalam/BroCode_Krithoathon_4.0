from flask import Flask, render_template, request, redirect, session, jsonify
from flask_socketio import SocketIO, emit, join_room, leave_room
from datetime import datetime, timedelta
import sqlite3
import random
import os
from dotenv import load_dotenv
from websocket_events import register_websocket_events
from realtime_service import DynamicPricingService, OccupancySensor, TrafficDataService, WeatherService

load_dotenv()

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'spotease_secret_2026')
socketio = SocketIO(app, cors_allowed_origins="*")

# Initialize real-time services
pricing_service = DynamicPricingService()
sensor_service = OccupancySensor()
traffic_service = TrafficDataService()
weather_service = WeatherService()

# Register WebSocket event handlers
register_websocket_events(socketio)

def get_db():
    return sqlite3.connect("database.db")


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']
        role = request.form.get('role', 'user')  # Default to 'user'

        conn = sqlite3.connect("database.db")
        cur = conn.cursor()

        # Check if email already exists
        existing = cur.execute("SELECT id FROM Users WHERE email=?", (email,)).fetchone()
        if existing:
            conn.close()
            return render_template("register.html", error="Email already registered")

        cur.execute(
            "INSERT INTO Users (name, email, password, role) VALUES (?, ?, ?, ?)",
            (name, email, password, role)
        )

        conn.commit()
        conn.close()

        return redirect('/login')

    return render_template("register.html")

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        conn = sqlite3.connect("database.db")
        cur = conn.cursor()

        user = cur.execute(
            "SELECT id, name, role FROM Users WHERE email=? AND password=?",
            (email, password)
        ).fetchone()

        conn.close()

        if user:
            session['user_id'] = user[0]
            session['name'] = user[1]
            session['role'] = user[2]
            
            # Role-based redirect
            if user[2] == 'admin':
                return redirect('/admin/dashboard')
            elif user[2] == 'owner':
                return redirect('/owner/dashboard')
            else:
                return redirect('/user/dashboard')
        else:
            return render_template("login.html", error="Invalid credentials")

    return render_template("login.html")

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')


# ============ ROLE-BASED DASHBOARDS ============

@app.route('/user/dashboard')
def user_dashboard():
    if 'user_id' not in session or session.get('role') != 'user':
        return redirect('/login')

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    # Stats
    total_bookings = cur.execute(
        "SELECT COUNT(*) FROM Bookings WHERE user_id=?", (session['user_id'],)
    ).fetchone()[0]
    active_count = cur.execute(
        "SELECT COUNT(*) FROM Bookings WHERE user_id=? AND status IN ('active','reserved')",
        (session['user_id'],)
    ).fetchone()[0]
    total_spent = cur.execute(
        "SELECT COALESCE(SUM(amount),0) FROM Bookings WHERE user_id=? AND status='completed'",
        (session['user_id'],)
    ).fetchone()[0]

    # Active booking
    active_booking = cur.execute("""
        SELECT b.id, s.slot_id, p.name, p.address, b.status, b.amount, b.duration_hours
        FROM Bookings b
        JOIN Slots s ON b.slot_id = s.slot_id
        JOIN Parking p ON s.parking_id = p.id
        WHERE b.user_id = ? AND b.status IN ('active', 'reserved')
        LIMIT 1
    """, (session['user_id'],)).fetchone()

    # Upcoming events
    events = cur.execute("""
        SELECT id, name, location, event_date FROM Events
        ORDER BY event_date ASC LIMIT 3
    """).fetchall()

    conn.close()

    return render_template(
        "user_dashboard.html",
        name=session['name'],
        total_bookings=total_bookings,
        active_count=active_count,
        total_spent=round(total_spent, 2),
        active_booking=active_booking,
        events=events
    )


@app.route('/admin/dashboard')
def admin_dashboard():
    if 'user_id' not in session or session.get('role') != 'admin':
        return redirect('/login')

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    total_users    = cur.execute("SELECT COUNT(*) FROM Users WHERE role='user'").fetchone()[0]
    total_owners   = cur.execute("SELECT COUNT(*) FROM Users WHERE role='owner'").fetchone()[0]
    total_parkings = cur.execute("SELECT COUNT(*) FROM Parking").fetchone()[0]
    total_bookings = cur.execute("SELECT COUNT(*) FROM Bookings").fetchone()[0]
    total_events   = cur.execute("SELECT COUNT(*) FROM Events").fetchone()[0]
    pending_req    = cur.execute("SELECT COUNT(*) FROM ParkingRequests WHERE status='pending'").fetchone()[0]
    approved_req   = cur.execute("SELECT COUNT(*) FROM ParkingRequests WHERE status='approved'").fetchone()[0]
    total_req      = cur.execute("SELECT COUNT(*) FROM ParkingRequests").fetchone()[0]
    approval_rate  = round(approved_req / total_req * 100) if total_req > 0 else 0

    # Recent events
    recent_events = cur.execute("""
        SELECT id, name, location, event_date FROM Events ORDER BY created_at DESC LIMIT 5
    """).fetchall()

    # Hotspots — top cities by booking count
    hotspots = cur.execute("""
        SELECT p.city, COUNT(b.id) as cnt
        FROM Bookings b
        JOIN Slots s ON b.slot_id = s.slot_id
        JOIN Parking p ON s.parking_id = p.id
        GROUP BY p.city ORDER BY cnt DESC LIMIT 5
    """).fetchall()

    conn.close()

    return render_template(
        "admin_dashboard.html",
        name=session['name'],
        total_users=total_users, total_owners=total_owners,
        total_parkings=total_parkings, total_bookings=total_bookings,
        total_events=total_events, pending_req=pending_req,
        approved_req=approved_req, approval_rate=approval_rate,
        recent_events=recent_events, hotspots=hotspots
    )


@app.route('/owner/dashboard')
def owner_dashboard():
    if 'user_id' not in session or session.get('role') != 'owner':
        return redirect('/login')

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    pending  = cur.execute("SELECT COUNT(*) FROM ParkingRequests WHERE owner_id=? AND status='pending'",  (session['user_id'],)).fetchone()[0]
    approved = cur.execute("SELECT COUNT(*) FROM ParkingRequests WHERE owner_id=? AND status='approved'", (session['user_id'],)).fetchone()[0]
    rejected = cur.execute("SELECT COUNT(*) FROM ParkingRequests WHERE owner_id=? AND status='rejected'", (session['user_id'],)).fetchone()[0]

    # Recent requests with event name
    requests = cur.execute("""
        SELECT pr.id, pr.location_name, pr.status, pr.created_at,
               e.name as event_name, e.event_date
        FROM ParkingRequests pr
        JOIN Events e ON pr.event_id = e.id
        WHERE pr.owner_id = ?
        ORDER BY pr.created_at DESC LIMIT 10
    """, (session['user_id'],)).fetchall()

    conn.close()

    return render_template(
        "owner_dashboard.html",
        name=session['name'],
        pending=pending, approved=approved, rejected=rejected,
        requests=requests
    )


@app.route('/')
def home():
    if 'user_id' not in session:
        return redirect('/login')
    
    # Redirect based on role
    role = session.get('role', 'user')
    if role == 'admin':
        return redirect('/admin/dashboard')
    elif role == 'owner':
        return redirect('/owner/dashboard')
    else:
        return redirect('/user/dashboard')


# ============ PHASE 2: BACKEND APIs ============

@app.route('/api/parking-spots', methods=['GET'])
def get_parking_spots():
    """Get all parking spots with availability and dynamic pricing"""
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    city = request.args.get('city', '')
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    
    if city:
        parkings = cur.execute("""
            SELECT id, name, address, city, latitude, longitude, total_slots, available_slots, price_per_hour
            FROM Parking WHERE city = ?
        """, (city,)).fetchall()
    else:
        parkings = cur.execute("""
            SELECT id, name, address, city, latitude, longitude, total_slots, available_slots, price_per_hour
            FROM Parking
        """).fetchall()
    
    conn.close()
    
    result = []
    for p in parkings:
        # Calculate dynamic pricing based on occupancy
        occupancy_rate = (p[6] - p[7]) / p[6] if p[6] > 0 else 0
        base_price = p[8]
        
        # Dynamic pricing: increase price as occupancy increases
        if occupancy_rate > 0.8:
            dynamic_price = int(base_price * 1.5)  # 50% increase
        elif occupancy_rate > 0.6:
            dynamic_price = int(base_price * 1.25)  # 25% increase
        elif occupancy_rate > 0.4:
            dynamic_price = int(base_price * 1.1)  # 10% increase
        else:
            dynamic_price = base_price
        
        result.append({
            'id': p[0],
            'name': p[1],
            'address': p[2],
            'city': p[3],
            'latitude': p[4],
            'longitude': p[5],
            'total_slots': p[6],
            'available_slots': p[7],
            'base_price': base_price,
            'dynamic_price': dynamic_price,
            'occupancy_rate': round(occupancy_rate * 100, 1),
            'availability_status': 'Available' if p[7] > 0 else 'Full'
        })
    
    return jsonify(result)


@app.route('/api/parking-spots/<int:parking_id>', methods=['GET'])
def get_parking_detail(parking_id):
    """Get parking spot details with dynamic pricing"""
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    
    parking = cur.execute("""
        SELECT id, name, address, city, latitude, longitude, total_slots, available_slots, price_per_hour
        FROM Parking WHERE id = ?
    """, (parking_id,)).fetchone()
    
    conn.close()
    
    if not parking:
        return jsonify({'error': 'Parking not found'}), 404
    
    # Calculate dynamic pricing
    occupancy_rate = (parking[6] - parking[7]) / parking[6] if parking[6] > 0 else 0
    base_price = parking[8]
    
    if occupancy_rate > 0.8:
        dynamic_price = int(base_price * 1.5)
    elif occupancy_rate > 0.6:
        dynamic_price = int(base_price * 1.25)
    elif occupancy_rate > 0.4:
        dynamic_price = int(base_price * 1.1)
    else:
        dynamic_price = base_price
    
    return jsonify({
        'id': parking[0],
        'name': parking[1],
        'address': parking[2],
        'city': parking[3],
        'latitude': parking[4],
        'longitude': parking[5],
        'total_slots': parking[6],
        'available_slots': parking[7],
        'base_price': base_price,
        'dynamic_price': dynamic_price,
        'occupancy_rate': round(occupancy_rate * 100, 1),
        'availability_status': 'Available' if parking[7] > 0 else 'Full'
    })


@app.route('/api/events', methods=['GET'])
def get_events():
    """Get all events"""
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    
    events = cur.execute("""
        SELECT id, name, location, latitude, longitude, event_date, created_at
        FROM Events ORDER BY event_date DESC
    """).fetchall()
    
    conn.close()
    
    result = []
    for e in events:
        result.append({
            'id': e[0],
            'name': e[1],
            'location': e[2],
            'latitude': e[3],
            'longitude': e[4],
            'event_date': e[5],
            'created_at': e[6]
        })
    
    return jsonify(result)


@app.route('/api/create-event', methods=['POST'])
def create_event():
    """Create new event (admin only)"""
    if 'user_id' not in session or session.get('role') != 'admin':
        return jsonify({'error': 'Unauthorized'}), 401
    
    data = request.get_json()
    
    if not all(k in data for k in ['name', 'location', 'latitude', 'longitude', 'event_date']):
        return jsonify({'error': 'Missing required fields'}), 400
    
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    
    cur.execute("""
        INSERT INTO Events (name, location, latitude, longitude, event_date, created_by, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        data['name'],
        data['location'],
        data['latitude'],
        data['longitude'],
        data['event_date'],
        session['user_id'],
        datetime.now().isoformat()
    ))
    
    conn.commit()
    event_id = cur.lastrowid
    conn.close()
    
    return jsonify({'id': event_id, 'message': 'Event created'}), 201


@app.route('/api/request-parking', methods=['POST'])
def request_parking():
    """Request parking from owner (admin only)"""
    if 'user_id' not in session or session.get('role') != 'admin':
        return jsonify({'error': 'Unauthorized'}), 401
    
    data = request.get_json()
    
    if not all(k in data for k in ['event_id', 'owner_id', 'location_name']):
        return jsonify({'error': 'Missing required fields'}), 400
    
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    
    cur.execute("""
        INSERT INTO ParkingRequests (event_id, owner_id, location_name, request_type, status, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        data['event_id'],
        data['owner_id'],
        data['location_name'],
        data.get('request_type', 'temporary'),
        'pending',
        datetime.now().isoformat(),
        datetime.now().isoformat()
    ))
    
    conn.commit()
    request_id = cur.lastrowid
    conn.close()

    print(f"[REQUEST] Admin {session['user_id']} sent parking request #{request_id} to owner {data['owner_id']} for event {data['event_id']}")
    return jsonify({'id': request_id, 'message': 'Request sent'}), 201


@app.route('/api/respond-request/<int:request_id>', methods=['POST'])
def respond_request(request_id):
    """Respond to parking request (owner only)"""
    if 'user_id' not in session or session.get('role') != 'owner':
        return jsonify({'error': 'Unauthorized'}), 401
    
    data = request.get_json()
    
    if 'status' not in data or data['status'] not in ['approved', 'rejected']:
        return jsonify({'error': 'Invalid status'}), 400
    
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    
    cur.execute("""
        UPDATE ParkingRequests SET status = ?, updated_at = ?
        WHERE id = ? AND owner_id = ?
    """, (data['status'], datetime.now().isoformat(), request_id, session['user_id']))

    # If approved, mark the parking as active (available_slots > 0)
    if data['status'] == 'approved':
        req = cur.execute(
            "SELECT location_name FROM ParkingRequests WHERE id=?", (request_id,)
        ).fetchone()
        if req:
            cur.execute("""
                UPDATE Parking SET available_slots = total_slots
                WHERE name = ? AND available_slots = 0
            """, (req[0],))
    
    conn.commit()
    conn.close()

    print(f"[REQUEST] Owner {session['user_id']} {data['status']} request #{request_id}")
    return jsonify({'message': f'Request {data["status"]}'}), 200


@app.route('/api/chat/<int:request_id>', methods=['GET'])
def get_chat(request_id):
    return jsonify([])  # Chat removed — kept for backward compat


@app.route('/api/chat/send', methods=['POST'])
def send_chat():
    return jsonify({'error': 'Chat system removed'}), 410


@app.route('/api/book-slot', methods=['POST'])
def book_slot():
    """Book a parking slot via API with time validation"""
    if 'user_id' not in session or session.get('role') != 'user':
        return jsonify({'error': 'Unauthorized'}), 401

    data = request.get_json(silent=True)
    if not data:
        return jsonify({'error': 'Invalid JSON body'}), 400

    parking_id = data.get('parking_id')
    if not parking_id:
        return jsonify({'error': 'Please select a parking location first'}), 400

    try:
        parking_id = int(parking_id)
    except (TypeError, ValueError):
        return jsonify({'error': 'Invalid parking_id'}), 400

    # Time fields
    booking_date  = data.get('booking_date', '')
    booking_time  = data.get('booking_time', '')
    duration_hours = float(data.get('duration_hours', 1))

    if not booking_date or not booking_time:
        return jsonify({'error': 'Please select a date and start time'}), 400

    try:
        start_dt = datetime.fromisoformat(f"{booking_date}T{booking_time}")
    except ValueError:
        return jsonify({'error': 'Invalid date or time format'}), 400

    if start_dt < datetime.now():
        return jsonify({'error': 'Booking time must be in the future'}), 400

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    # Validate parking exists and get timing
    parking = cur.execute(
        "SELECT id, name, available_slots, available_from, available_to, price_per_hour FROM Parking WHERE id=?",
        (parking_id,)
    ).fetchone()
    if not parking:
        conn.close()
        return jsonify({'error': 'Parking location not found'}), 404

    if parking[2] <= 0:
        conn.close()
        return jsonify({'error': 'No available slots at this location'}), 400

    # Validate booking time is within parking availability window
    avail_from = parking[3] or '00:00'
    avail_to   = parking[4] or '23:59'
    book_hhmm  = booking_time[:5]  # HH:MM

    if not (avail_from <= book_hhmm <= avail_to):
        conn.close()
        return jsonify({
            'error': f'Selected time is outside parking availability ({avail_from} – {avail_to})'
        }), 400

    # Check overlap with existing bookings for this user
    end_dt = start_dt + timedelta(hours=duration_hours)
    overlap = cur.execute("""
        SELECT COUNT(*) FROM Bookings
        WHERE user_id=? AND status IN ('reserved','active')
          AND start_time IS NOT NULL
          AND datetime(start_time) < datetime(?)
          AND datetime(start_time, '+' || CAST(CAST(duration_hours AS INTEGER) AS TEXT) || ' hours') > datetime(?)
    """, (session['user_id'], end_dt.isoformat(), start_dt.isoformat())).fetchone()[0]

    if overlap > 0:
        conn.close()
        return jsonify({'error': 'You already have a booking that overlaps with this time'}), 400

    # Get available slot
    slot = cur.execute(
        "SELECT slot_id FROM Slots WHERE parking_id=? AND status='available' LIMIT 1",
        (parking_id,)
    ).fetchone()
    if not slot:
        conn.close()
        return jsonify({'error': 'No available slots'}), 400

    slot_id = slot[0]
    now_iso = datetime.now().isoformat()
    amount  = round(duration_hours * (parking[5] or 20), 2)

    cur.execute("""
        INSERT INTO Bookings (user_id, slot_id, status, booking_time, start_time,
                              duration_hours, amount, minutes, extended_minutes, payment_status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (session['user_id'], slot_id, 'reserved', now_iso,
          start_dt.isoformat(), duration_hours, amount,
          int(duration_hours * 60), 0, 'pending'))

    cur.execute("UPDATE Slots SET status='reserved' WHERE slot_id=?", (slot_id,))
    cur.execute("UPDATE Parking SET available_slots = available_slots - 1 WHERE id=? AND available_slots > 0",
                (parking_id,))

    conn.commit()
    booking_id = cur.lastrowid
    conn.close()

    print(f"[BOOKING] #{booking_id} user={session['user_id']} parking={parking_id} ({parking[1]}) start={start_dt} dur={duration_hours}h")
    return jsonify({
        'id': booking_id, 'slot_id': slot_id,
        'amount': amount, 'message': 'Booking created'
    }), 201


@app.route('/api/search-parking', methods=['GET'])
def search_parking():
    """Search parking by name, city, or address"""
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401

    q = request.args.get('q', '').strip()
    city = request.args.get('city', '').strip()
    avail_only = request.args.get('available', '') == '1'

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    conditions = []
    params = []

    if q:
        conditions.append("(name LIKE ? OR city LIKE ? OR address LIKE ?)")
        like = f'%{q}%'
        params += [like, like, like]

    if city:
        conditions.append("city = ?")
        params.append(city)

    if avail_only:
        conditions.append("available_slots > 0")

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""

    rows = cur.execute(f"""
        SELECT id, name, address, city, latitude, longitude,
               total_slots, available_slots, price_per_hour,
               available_from, available_to
        FROM Parking {where}
        ORDER BY name
    """, params).fetchall()
    conn.close()

    import math
    user_lat = float(request.args.get('lat', 0) or 0)
    user_lng = float(request.args.get('lng', 0) or 0)

    def haversine(lat1, lng1, lat2, lng2):
        R = 6371
        dlat = math.radians(lat2 - lat1)
        dlng = math.radians(lng2 - lng1)
        a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlng/2)**2
        return round(R * 2 * math.atan2(math.sqrt(a), math.sqrt(1-a)), 2)

    result = []
    for p in rows:
        occ = (p[6] - p[7]) / p[6] if p[6] > 0 else 0
        base = p[8] or 20
        if occ > 0.8:   dyn = int(base * 1.5)
        elif occ > 0.6: dyn = int(base * 1.25)
        elif occ > 0.4: dyn = int(base * 1.1)
        else:           dyn = base
        dist = haversine(user_lat, user_lng, p[4], p[5]) if user_lat else 0
        result.append({
            'id': p[0], 'name': p[1], 'address': p[2], 'city': p[3],
            'latitude': p[4], 'longitude': p[5],
            'total_slots': p[6], 'available_slots': p[7],
            'base_price': base, 'dynamic_price': dyn,
            'occupancy_rate': round(occ * 100, 1),
            'available_from': p[9] or '00:00',
            'available_to':   p[10] or '23:59',
            'distance_km': dist,
            'maps_url': f"https://www.google.com/maps/search/?api=1&query={p[4]},{p[5]}"
        })

    return jsonify(result)


@app.route('/api/owner/bookings', methods=['GET'])
def owner_bookings():
    """Get bookings for parking owned by current owner"""
    if 'user_id' not in session or session.get('role') != 'owner':
        return jsonify({'error': 'Unauthorized'}), 401

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    rows = cur.execute("""
        SELECT b.id, b.status, b.start_time, b.duration_hours, b.amount,
               b.payment_status, b.booking_time,
               u.name as user_name, u.email as user_email,
               p.name as parking_name, p.id as parking_id
        FROM Bookings b
        JOIN Slots s ON b.slot_id = s.slot_id
        JOIN Parking p ON s.parking_id = p.id
        JOIN Users u ON b.user_id = u.id
        WHERE p.owner_id = ?
        ORDER BY b.booking_time DESC
        LIMIT 50
    """, (session['user_id'],)).fetchall()
    conn.close()

    return jsonify([{
        'id': r[0], 'status': r[1], 'start_time': r[2],
        'duration_hours': r[3], 'amount': r[4],
        'payment_status': r[5], 'booking_time': r[6],
        'user_name': r[7], 'user_email': r[8],
        'parking_name': r[9], 'parking_id': r[10]
    } for r in rows])


@app.route('/api/dynamic-pricing/<int:parking_id>', methods=['GET'])
def get_dynamic_pricing(parking_id):
    """Get dynamic pricing information for a parking spot"""
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    
    parking = cur.execute("""
        SELECT total_slots, available_slots, price_per_hour FROM Parking WHERE id = ?
    """, (parking_id,)).fetchone()
    
    conn.close()
    
    if not parking:
        return jsonify({'error': 'Parking not found'}), 404
    
    total_slots, available_slots, base_price = parking
    occupancy_rate = (total_slots - available_slots) / total_slots if total_slots > 0 else 0
    
    # Calculate dynamic price
    if occupancy_rate > 0.8:
        dynamic_price = int(base_price * 1.5)
        surge_level = "High"
    elif occupancy_rate > 0.6:
        dynamic_price = int(base_price * 1.25)
        surge_level = "Medium"
    elif occupancy_rate > 0.4:
        dynamic_price = int(base_price * 1.1)
        surge_level = "Low"
    else:
        dynamic_price = base_price
        surge_level = "Normal"
    
    return jsonify({
        'parking_id': parking_id,
        'base_price': base_price,
        'dynamic_price': dynamic_price,
        'occupancy_rate': round(occupancy_rate * 100, 1),
        'available_slots': available_slots,
        'total_slots': total_slots,
        'surge_level': surge_level,
        'price_multiplier': round(dynamic_price / base_price, 2)
    })


@app.route('/api/parking-requests', methods=['GET'])
def get_parking_requests():
    """Get parking requests for owner — filtered by owner_id"""
    if 'user_id' not in session or session.get('role') != 'owner':
        return jsonify({'error': 'Unauthorized'}), 401

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    rows = cur.execute("""
        SELECT pr.id, pr.event_id, pr.owner_id, pr.location_name,
               pr.request_type, pr.status, pr.created_at,
               e.name as event_name, e.event_date
        FROM ParkingRequests pr
        JOIN Events e ON pr.event_id = e.id
        WHERE pr.owner_id = ?
        ORDER BY pr.created_at DESC
    """, (session['user_id'],)).fetchall()

    conn.close()

    return jsonify([{
        'id': r[0], 'event_id': r[1], 'owner_id': r[2],
        'location_name': r[3], 'request_type': r[4] or 'temporary',
        'status': r[5], 'created_at': r[6],
        'event_name': r[7], 'event_date': r[8]
    } for r in rows])

@app.route('/chat')
def chat():
    if 'user_id' not in session:
        return redirect('/login')
    # Chat removed — redirect to requests page
    role = session.get('role', 'user')
    if role == 'owner':
        return redirect('/manage-requests')
    return redirect('/user/dashboard')


@app.route('/pricing-dashboard')
def pricing_dashboard():
    if 'user_id' not in session or session.get('role') != 'user':
        return redirect('/login')
    
    return render_template('pricing_dashboard.html', name=session['name'])


@app.route('/analytics')
def analytics():
    if 'user_id' not in session or session.get('role') != 'admin':
        return redirect('/login')
    
    return render_template('analytics.html', name=session['name'])


@app.route('/manage-requests')
def manage_requests():
    if 'user_id' not in session or session.get('role') != 'owner':
        return redirect('/login')
    return render_template('manage_requests.html', name=session['name'])


@app.route('/admin/manage-requests')
def admin_manage_requests():
    if 'user_id' not in session or session.get('role') != 'admin':
        return redirect('/login')

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    requests = cur.execute("""
        SELECT pr.id, pr.location_name, pr.status, pr.created_at, pr.request_type,
               e.name as event_name, e.event_date,
               u.name as owner_name, u.email as owner_email
        FROM ParkingRequests pr
        JOIN Events e ON pr.event_id = e.id
        JOIN Users u ON pr.owner_id = u.id
        ORDER BY pr.created_at DESC
    """).fetchall()
    owners = cur.execute("SELECT id, name, email FROM Users WHERE role='owner'").fetchall()
    events = cur.execute("SELECT id, name, location, event_date FROM Events ORDER BY event_date DESC").fetchall()
    conn.close()
    return render_template('admin_manage_requests.html', name=session['name'],
                           requests=requests, owners=owners, events=events)


@app.route('/cancel-booking/<int:booking_id>')
def cancel_booking(booking_id):
    if 'user_id' not in session:
        return redirect('/login')
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    booking = cur.execute(
        "SELECT slot_id, status FROM Bookings WHERE id=? AND user_id=?",
        (booking_id, session['user_id'])
    ).fetchone()
    if booking and booking[1] in ('reserved',):
        cur.execute("UPDATE Bookings SET status='cancelled' WHERE id=?", (booking_id,))
        cur.execute("UPDATE Slots SET status='available', hold_expiry=NULL WHERE slot_id=?", (booking[0],))
        conn.commit()
    conn.close()
    return redirect('/profile')


@app.route('/manage-events')
def manage_events():
    if 'user_id' not in session or session.get('role') != 'admin':
        return redirect('/login')
    return render_template('manage_events.html', name=session['name'])


# Alias so both /manage-events and /admin/events work
@app.route('/admin/events')
def admin_events():
    return manage_events()


@app.route('/events')
def events():
    if 'user_id' not in session or session.get('role') != 'user':
        return redirect('/login')
    return render_template('events.html', name=session['name'])


@app.route('/event-parking/<int:event_id>')
def event_parking(event_id):
    """Show approved parking for a specific event"""
    if 'user_id' not in session:
        return redirect('/login')

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    event = cur.execute(
        "SELECT id, name, location, latitude, longitude, event_date FROM Events WHERE id=?",
        (event_id,)
    ).fetchone()

    if not event:
        conn.close()
        return redirect('/events')

    # Get approved parking requests for this event joined with Parking details
    approved_parking = cur.execute("""
        SELECT pr.id, pr.location_name,
               p.id, p.name, p.address, p.city,
               p.latitude, p.longitude,
               p.available_slots, p.total_slots, p.price_per_hour
        FROM ParkingRequests pr
        JOIN Parking p ON p.name = pr.location_name
        WHERE pr.event_id = ? AND pr.status = 'approved'
    """, (event_id,)).fetchall()

    conn.close()
    return render_template('event_parking.html',
                           name=session['name'],
                           event=event,
                           parking_list=approved_parking)


@app.route('/profile')
def profile():
    if 'user_id' not in session:
        return redirect('/login')
    
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    
    # Get user info
    user_info = cur.execute(
        "SELECT name, email, phone, photo FROM Users WHERE id=?", (session['user_id'],)
    ).fetchone()
    
    # Get current active or reserved booking
    active_booking = cur.execute("""
        SELECT b.id, s.slot_id, p.name, p.address, s.hold_expiry, b.booking_time,
               b.status, b.reservation_time, b.enter_time, b.extended_minutes,
               b.duration_hours, b.amount, b.payment_status, p.latitude, p.longitude
        FROM Bookings b
        JOIN Slots s ON b.slot_id = s.slot_id
        JOIN Parking p ON s.parking_id = p.id
        WHERE b.user_id = ? AND b.status IN ('active', 'reserved')
        ORDER BY CASE b.status WHEN 'active' THEN 0 WHEN 'reserved' THEN 1 ELSE 2 END, b.booking_time DESC
        LIMIT 1
    """, (session['user_id'],)).fetchone()
    
    # Get booking history
    history = cur.execute("""
        SELECT b.id, s.slot_id, p.name, p.address, b.booking_time, b.reservation_time,
               b.enter_time, b.exit_time, b.status, b.amount, b.minutes, b.extended_minutes,
               b.duration_hours, b.payment_status
        FROM Bookings b
        JOIN Slots s ON b.slot_id = s.slot_id
        JOIN Parking p ON s.parking_id = p.id
        WHERE b.user_id = ?
        ORDER BY b.booking_time DESC
    """, (session['user_id'],)).fetchall()
    
    # Analytics
    total_bookings = len(history)
    total_spent = sum(h[9] or 0 for h in history)
    most_used = None
    if history:
        from collections import Counter
        loc_counts = Counter(h[2] for h in history)
        most_used = loc_counts.most_common(1)[0][0]
    
    conn.close()
    
    return render_template('profile.html',
                           name=session['name'],
                           user_info=user_info,
                           active_booking=active_booking,
                           history=history,
                           total_bookings=total_bookings,
                           total_spent=total_spent,
                           most_used=most_used)


def init_db():
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    
    # Users table with role
    cur.execute("""
    CREATE TABLE IF NOT EXISTS Users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        email TEXT,
        password TEXT,
        role TEXT DEFAULT 'user',
        phone TEXT,
        photo TEXT
    )
    """)
    
    cur.execute("PRAGMA table_info(Users)")
    user_columns = [row[1] for row in cur.fetchall()]
    if 'role' not in user_columns:
        cur.execute("ALTER TABLE Users ADD COLUMN role TEXT DEFAULT 'user'")
    if 'phone' not in user_columns:
        cur.execute("ALTER TABLE Users ADD COLUMN phone TEXT")
    if 'photo' not in user_columns:
        cur.execute("ALTER TABLE Users ADD COLUMN photo TEXT")
    
    # Parking table - parking locations
    cur.execute("""
    CREATE TABLE IF NOT EXISTS Parking (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        address TEXT NOT NULL,
        city TEXT NOT NULL,
        latitude REAL NOT NULL,
        longitude REAL NOT NULL,
        total_slots INTEGER DEFAULT 0,
        available_slots INTEGER DEFAULT 0,
        price_per_hour INTEGER DEFAULT 50,
        created_at TEXT,
        owner_id INTEGER,
        FOREIGN KEY(owner_id) REFERENCES Users(id)
    )
    """)
    
    # Add price_per_hour column if it doesn't exist
    cur.execute("PRAGMA table_info(Parking)")
    parking_columns = [row[1] for row in cur.fetchall()]
    if 'price_per_hour' not in parking_columns:
        cur.execute("ALTER TABLE Parking ADD COLUMN price_per_hour INTEGER DEFAULT 50")
    if 'available_from' not in parking_columns:
        cur.execute("ALTER TABLE Parking ADD COLUMN available_from TEXT DEFAULT '00:00'")
    if 'available_to' not in parking_columns:
        cur.execute("ALTER TABLE Parking ADD COLUMN available_to TEXT DEFAULT '23:59'")
    
    # Events table - event-based parking
    cur.execute("""
    CREATE TABLE IF NOT EXISTS Events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        location TEXT NOT NULL,
        latitude REAL NOT NULL,
        longitude REAL NOT NULL,
        event_date TEXT NOT NULL,
        created_by INTEGER,
        created_at TEXT,
        FOREIGN KEY(created_by) REFERENCES Users(id)
    )
    """)
    
    # ParkingRequests table - admin to owner communication
    cur.execute("""
    CREATE TABLE IF NOT EXISTS ParkingRequests (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        event_id INTEGER NOT NULL,
        owner_id INTEGER NOT NULL,
        location_name TEXT NOT NULL,
        request_type TEXT,
        status TEXT DEFAULT 'pending',
        created_at TEXT,
        updated_at TEXT,
        FOREIGN KEY(event_id) REFERENCES Events(id),
        FOREIGN KEY(owner_id) REFERENCES Users(id)
    )
    """)
    
    # Chat table - messaging between admin and owner
    cur.execute("""
    CREATE TABLE IF NOT EXISTS Chat (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        request_id INTEGER NOT NULL,
        sender_id INTEGER NOT NULL,
        message TEXT NOT NULL,
        timestamp TEXT,
        FOREIGN KEY(request_id) REFERENCES ParkingRequests(id),
        FOREIGN KEY(sender_id) REFERENCES Users(id)
    )
    """)
    
    # Bookings table
    cur.execute("""
    CREATE TABLE IF NOT EXISTS Bookings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        slot_id INTEGER,
        status TEXT,
        booking_time TEXT,
        reservation_time TEXT,
        enter_time TEXT,
        exit_time TEXT,
        amount REAL DEFAULT 0,
        minutes INTEGER DEFAULT 0,
        extended_minutes INTEGER DEFAULT 0
    )
    """)
    
    cur.execute("PRAGMA table_info(Bookings)")
    booking_columns = [row[1] for row in cur.fetchall()]
    if 'reservation_time' not in booking_columns:
        cur.execute("ALTER TABLE Bookings ADD COLUMN reservation_time TEXT")
    if 'enter_time' not in booking_columns:
        cur.execute("ALTER TABLE Bookings ADD COLUMN enter_time TEXT")
    if 'amount' not in booking_columns:
        cur.execute("ALTER TABLE Bookings ADD COLUMN amount REAL DEFAULT 0")
    if 'minutes' not in booking_columns:
        cur.execute("ALTER TABLE Bookings ADD COLUMN minutes INTEGER DEFAULT 0")
    if 'extended_minutes' not in booking_columns:
        cur.execute("ALTER TABLE Bookings ADD COLUMN extended_minutes INTEGER DEFAULT 0")
    if 'duration_hours' not in booking_columns:
        cur.execute("ALTER TABLE Bookings ADD COLUMN duration_hours REAL DEFAULT 1")
    if 'start_time' not in booking_columns:
        cur.execute("ALTER TABLE Bookings ADD COLUMN start_time TEXT")
    if 'payment_status' not in booking_columns:
        cur.execute("ALTER TABLE Bookings ADD COLUMN payment_status TEXT DEFAULT 'pending'")
    
    # Slots table
    cur.execute("""
    CREATE TABLE IF NOT EXISTS Slots (
        slot_id INTEGER PRIMARY KEY AUTOINCREMENT,
        parking_id INTEGER,
        status TEXT,
        hold_expiry TEXT
    )
    """)
    
    # ParkingSpaces table
    cur.execute("""
    CREATE TABLE IF NOT EXISTS ParkingSpaces (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        location TEXT,
        price INTEGER,
        lat REAL,
        lng REAL
    )
    """)
    
    # Waitlist table
    cur.execute("""
    CREATE TABLE IF NOT EXISTS Waitlist (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        parking_id INTEGER,
        user_name TEXT
    )
    """)

    conn.commit()
    conn.close()

def add_sample_data():
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    # Only seed if Parking table is empty (don't wipe on every restart)
    existing = cur.execute("SELECT COUNT(*) FROM Parking").fetchone()[0]
    if existing > 0:
        conn.close()
        return

    # Seed default test accounts if they don't exist
    test_accounts = [
        ('Admin User', 'admin@spotease.com', 'admin123', 'admin'),
        ('Owner User', 'owner@spotease.com', 'owner123', 'owner'),
        ('Test User',  'user@spotease.com',  'user123',  'user'),
    ]
    for name, email, pwd, role in test_accounts:
        exists = cur.execute("SELECT id FROM Users WHERE email=?", (email,)).fetchone()
        if not exists:
            cur.execute("INSERT INTO Users (name, email, password, role) VALUES (?,?,?,?)",
                        (name, email, pwd, role))

    # Sample parking data for 10 Indian cities
    parking_data = [
        # Hyderabad
        ("Charminar Parking", "Charminar, Old City, Hyderabad", "Hyderabad", 17.3616, 78.4747, 40, 40, 60),
        ("Gachibowli IT Hub Parking", "Gachibowli, Hyderabad", "Hyderabad", 17.4401, 78.3489, 80, 80, 45),
        ("Banjara Hills Mall Parking", "Road No.12, Banjara Hills, Hyderabad", "Hyderabad", 17.4126, 78.4347, 60, 60, 55),
        ("HITEC City Parking", "HITEC City, Madhapur, Hyderabad", "Hyderabad", 17.4483, 78.3915, 100, 100, 50),
        # Bangalore
        ("MG Road Parking", "MG Road, Bangalore", "Bangalore", 12.9716, 77.6099, 50, 50, 60),
        ("Whitefield Tech Park Parking", "Whitefield, Bangalore", "Bangalore", 12.9698, 77.7499, 120, 120, 40),
        ("Indiranagar Parking", "100 Feet Road, Indiranagar, Bangalore", "Bangalore", 12.9784, 77.6408, 70, 70, 55),
        ("Koramangala Forum Mall", "Forum Mall, Koramangala, Bangalore", "Bangalore", 12.9352, 77.6245, 90, 90, 65),
        # Mumbai
        ("Bandra Kurla Complex Parking", "BKC, Bandra East, Mumbai", "Mumbai", 19.0596, 72.8656, 150, 150, 80),
        ("Dadar Station Parking", "Dadar West, Mumbai", "Mumbai", 19.0176, 72.8479, 80, 80, 60),
        ("Andheri Metro Parking", "Andheri West, Mumbai", "Mumbai", 19.1136, 72.8697, 100, 100, 55),
        ("Nariman Point Parking", "Nariman Point, South Mumbai", "Mumbai", 18.9256, 72.8242, 60, 60, 90),
        # Delhi
        ("Connaught Place Parking", "Connaught Place, New Delhi", "Delhi", 28.6328, 77.2197, 80, 80, 70),
        ("Karol Bagh Parking", "Karol Bagh, New Delhi", "Delhi", 28.6505, 77.1833, 90, 90, 55),
        ("Saket Mall Parking", "Saket, New Delhi", "Delhi", 28.5245, 77.2066, 120, 120, 60),
        ("Cyber City Gurugram Parking", "DLF Cyber City, Gurugram", "Delhi", 28.4950, 77.0890, 200, 200, 50),
        # Chennai
        ("T Nagar Pondy Bazaar Parking", "Pondy Bazaar, T Nagar, Chennai", "Chennai", 13.0418, 80.2341, 60, 60, 45),
        ("Anna Salai Parking", "Anna Salai, Chennai", "Chennai", 13.0499, 80.2624, 70, 70, 50),
        ("Velachery Phoenix Mall", "Velachery, Chennai", "Chennai", 12.9815, 80.2180, 150, 150, 55),
        ("Guindy Industrial Parking", "Guindy, Chennai", "Chennai", 13.0011, 80.2107, 80, 80, 40),
        # Pune
        ("Koregaon Park Parking", "Koregaon Park, Pune", "Pune", 18.5362, 73.8938, 55, 55, 50),
        ("Hinjewadi IT Park Parking", "Hinjewadi Phase 1, Pune", "Pune", 18.5912, 73.7380, 120, 120, 40),
        ("FC Road Parking", "Fergusson College Road, Pune", "Pune", 18.5204, 73.8567, 50, 50, 45),
        ("Viman Nagar Parking", "Viman Nagar, Pune", "Pune", 18.5674, 73.9127, 70, 70, 48),
        # Kolkata
        ("Park Street Parking", "Park Street, Kolkata", "Kolkata", 22.5520, 88.3520, 60, 60, 45),
        ("Salt Lake Sector V Parking", "Sector V, Salt Lake, Kolkata", "Kolkata", 22.5726, 88.4271, 100, 100, 40),
        ("New Market Parking", "New Market, Kolkata", "Kolkata", 22.5626, 88.3503, 50, 50, 50),
        ("Rajarhat New Town Parking", "New Town, Rajarhat, Kolkata", "Kolkata", 22.5958, 88.4785, 80, 80, 35),
        # Ahmedabad
        ("CG Road Parking", "CG Road, Navrangpura, Ahmedabad", "Ahmedabad", 23.0225, 72.5714, 70, 70, 40),
        ("Satellite Road Parking", "Satellite, Ahmedabad", "Ahmedabad", 23.0196, 72.5129, 90, 90, 38),
        ("SG Highway Parking", "SG Highway, Ahmedabad", "Ahmedabad", 23.0676, 72.5754, 100, 100, 42),
        ("Maninagar Parking", "Maninagar, Ahmedabad", "Ahmedabad", 22.9964, 72.6049, 60, 60, 35),
        # Jaipur
        ("MI Road Parking", "MI Road, Jaipur", "Jaipur", 26.9124, 75.7873, 60, 60, 40),
        ("Vaishali Nagar Parking", "Vaishali Nagar, Jaipur", "Jaipur", 26.9344, 75.7388, 70, 70, 38),
        ("Malviya Nagar Parking", "Malviya Nagar, Jaipur", "Jaipur", 26.8667, 75.7833, 80, 80, 42),
        ("Mansarovar Parking", "Mansarovar, Jaipur", "Jaipur", 26.8466, 75.7520, 90, 90, 35),
        # Kochi
        ("MG Road Kochi Parking", "MG Road, Ernakulam, Kochi", "Kochi", 9.9816, 76.2999, 50, 50, 45),
        ("Lulu Mall Parking", "NH Bypass, Edapally, Kochi", "Kochi", 10.0269, 76.3082, 200, 200, 50),
        ("Fort Kochi Parking", "Fort Kochi, Kochi", "Kochi", 9.9673, 76.2419, 40, 40, 40),
        ("Kakkanad Infopark Parking", "Infopark, Kakkanad, Kochi", "Kochi", 10.0092, 76.3498, 120, 120, 35),
    ]

    cur.executemany(
        "INSERT INTO Parking (name, address, city, latitude, longitude, total_slots, available_slots, price_per_hour) VALUES (?,?,?,?,?,?,?,?)",
        parking_data
    )

    # ParkingSpaces for backward compat (slots page)
    parking_spaces = [
        ("Charminar Parking", "Old City, Hyderabad", 60, 17.3616, 78.4747),
        ("Gachibowli IT Hub", "Gachibowli, Hyderabad", 45, 17.4401, 78.3489),
        ("Banjara Hills Mall", "Banjara Hills, Hyderabad", 55, 17.4126, 78.4347),
        ("HITEC City Parking", "Madhapur, Hyderabad", 50, 17.4483, 78.3915),
    ]
    cur.executemany(
        "INSERT INTO ParkingSpaces (name, location, price, lat, lng) VALUES (?,?,?,?,?)",
        parking_spaces
    )

    # Create slots for each Parking entry
    parks = cur.execute("SELECT id, total_slots FROM Parking").fetchall()
    for park_id, total_slots in parks:
        for _ in range(total_slots):
            cur.execute("INSERT INTO Slots (parking_id, status) VALUES (?, 'available')", (park_id,))

    # Sample events
    events_data = [
        ("IPL Match – SRH vs MI", "Rajiv Gandhi Stadium, Hyderabad", 17.4062, 78.5497, "2026-05-15T18:00:00"),
        ("Tech Conference 2026", "HITEC City, Hyderabad", 17.4483, 78.3915, "2026-06-10T09:00:00"),
        ("Music Festival", "Bangalore Palace, Bangalore", 12.9716, 77.5946, "2026-07-20T18:00:00"),
        ("Business Summit", "NESCO, Mumbai", 19.0596, 72.8295, "2026-08-10T10:00:00"),
        ("Sports Expo", "Indira Gandhi Stadium, Delhi", 28.6328, 77.1197, "2026-09-05T08:00:00"),
    ]
    # Use first admin user id if available
    admin_id = cur.execute("SELECT id FROM Users WHERE role='admin' LIMIT 1").fetchone()
    admin_id = admin_id[0] if admin_id else 1
    for e in events_data:
        cur.execute(
            "INSERT INTO Events (name, location, latitude, longitude, event_date, created_by, created_at) VALUES (?,?,?,?,?,?,?)",
            (e[0], e[1], e[2], e[3], e[4], admin_id, datetime.now().isoformat())
        )

    conn.commit()
    conn.close()
    print("[SEED] Database seeded with parking data, slots, and events.")


@app.route('/slots/<int:parking_id>')
def view_slots(parking_id):
    if 'user_id' not in session:
        return redirect('/login')
    
    auto_release()
    
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    
    # Check if user has an active booking
    active_booking = cur.execute("""
        SELECT COUNT(*) FROM Bookings 
        WHERE user_id = ? AND status = 'active'
    """, (session['user_id'],)).fetchone()[0]

    slots = cur.execute("""
        SELECT s.slot_id, s.parking_id, s.status, s.hold_expiry, b.user_id
        FROM Slots s
        LEFT JOIN Bookings b
            ON s.slot_id = b.slot_id AND b.status IN ('active', 'reserved')
        WHERE s.parking_id = ?
    """, (parking_id,)).fetchall()
    
    parking_info = cur.execute(
        "SELECT name FROM Parking WHERE id=?", (parking_id,)
    ).fetchone()

    conn.close()
    
    has_active_booking = active_booking > 0
    all_booked = all(slot[2] != 'available' for slot in slots)

    if has_active_booking:
        error_msg = "You already have an active booking. Exit your current slot before booking another."
        return render_template(
            "slots.html",
            slots=slots,
            error=error_msg,
            parking_info=parking_info,
            parking_id=parking_id,
            current_user_id=session['user_id'],
            has_active_booking=has_active_booking,
            all_booked=all_booked
        )

    return render_template(
        "slots.html",
        slots=slots,
        error=None,
        parking_info=parking_info,
        parking_id=parking_id,
        current_user_id=session['user_id'],
        has_active_booking=has_active_booking,
        all_booked=all_booked
    )


@app.route('/map')
def map_view():
    if 'user_id' not in session:
        return redirect('/login')
    return redirect('/nearby-parking')


@app.route('/reserve/<int:slot_id>', methods=['GET', 'POST'])
def reserve_slot(slot_id):
    if 'user_id' not in session:
        return redirect('/login')

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    slot_info = cur.execute(
        "SELECT parking_id, status FROM Slots WHERE slot_id=?", (slot_id,)
    ).fetchone()

    if not slot_info:
        conn.close()
        return "Slot not found", 404

    parking_id, slot_status = slot_info
    if slot_status != 'available':
        conn.close()
        return redirect(f"/slots/{parking_id}")

    existing_booking = cur.execute("""
        SELECT COUNT(*) FROM Bookings 
        WHERE user_id = ? AND status IN ('active', 'reserved')
    """, (session['user_id'],)).fetchone()[0]

    if existing_booking > 0:
        conn.close()
        return redirect('/profile')

    if request.method == 'POST':
        reservation_date = request.form.get('reservation_date')
        reservation_time = request.form.get('reservation_time')
        reservation_period = request.form.get('reservation_period', 'AM')
        duration_hours = float(request.form.get('duration_hours', 1))
        
        if not reservation_date or not reservation_time:
            conn.close()
            return render_template("reserve.html", slot_id=slot_id, parking_id=parking_id, min_date=datetime.now().date().isoformat(), error="Choose a reservation date and time.")

        try:
            datetime_str = f"{reservation_date}T{reservation_time}"
            reservation_dt = datetime.fromisoformat(datetime_str)
            period_display = reservation_period
        except ValueError:
            conn.close()
            return render_template("reserve.html", slot_id=slot_id, parking_id=parking_id, min_date=datetime.now().date().isoformat(), error="Choose a valid reservation date and time.")

        if reservation_dt < datetime.now():
            conn.close()
            return render_template("reserve.html", slot_id=slot_id, parking_id=parking_id, min_date=datetime.now().date().isoformat(), error="Reservation time must be in the future.")

        # Overlap check: user cannot have two bookings at overlapping times
        new_end = reservation_dt + timedelta(hours=duration_hours)
        overlapping = cur.execute("""
            SELECT COUNT(*) FROM Bookings
            WHERE user_id = ?
              AND status IN ('reserved', 'active')
              AND start_time IS NOT NULL
              AND datetime(start_time) < datetime(?)
              AND datetime(start_time, '+' || CAST(CAST(duration_hours AS INTEGER) AS TEXT) || ' hours') > datetime(?)
        """, (session['user_id'], new_end.isoformat(), reservation_dt.isoformat())).fetchone()[0]

        if overlapping > 0:
            conn.close()
            return render_template("reserve.html", slot_id=slot_id, parking_id=parking_id,
                                   min_date=datetime.now().date().isoformat(),
                                   error="You already have a booking that overlaps with this time slot.")

        hold_expiry = reservation_dt + timedelta(minutes=15)
        booking_time = datetime.now().isoformat()
        price_per_hour = 20  # base ₹20/hour
        amount = round(duration_hours * price_per_hour, 2)

        cur.execute(
            "UPDATE Slots SET status='reserved', hold_expiry=? WHERE slot_id=? AND status='available'",
            (hold_expiry.isoformat(), slot_id)
        )
        if cur.rowcount == 0:
            conn.close()
            return redirect(f"/slots/{parking_id}")

        cur.execute("""
            INSERT INTO Bookings
              (user_id, slot_id, status, booking_time, reservation_time, start_time,
               duration_hours, amount, minutes, extended_minutes, payment_status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (session['user_id'], slot_id, "reserved", booking_time,
              reservation_dt.isoformat(), reservation_dt.isoformat(),
              duration_hours, amount, int(duration_hours * 60), 0, 'pending'))

        conn.commit()
        booking_id = cur.lastrowid
        conn.close()
        print(f"[BOOKING] Reserved slot #{slot_id} for user {session['user_id']}, booking #{booking_id}, duration {duration_hours}h, amount ₹{amount}")
        return redirect(f'/payment/{booking_id}')

    conn.close()
    min_date = datetime.now().date().isoformat()
    return render_template("reserve.html", slot_id=slot_id, parking_id=parking_id, min_date=min_date)


# ============ PAYMENT SIMULATION ============

@app.route('/payment/<int:booking_id>')
def payment_page(booking_id):
    if 'user_id' not in session:
        return redirect('/login')
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    booking = cur.execute("""
        SELECT b.id, b.amount, b.duration_hours, b.start_time,
               p.name, p.address, s.slot_id
        FROM Bookings b
        JOIN Slots s ON b.slot_id = s.slot_id
        JOIN Parking p ON s.parking_id = p.id
        WHERE b.id = ? AND b.user_id = ?
    """, (booking_id, session['user_id'])).fetchone()
    conn.close()
    if not booking:
        return redirect('/profile')
    return render_template('payment.html', booking=booking, name=session['name'])


@app.route('/payment/confirm/<int:booking_id>', methods=['POST'])
def confirm_payment(booking_id):
    if 'user_id' not in session:
        return redirect('/login')
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    cur.execute(
        "UPDATE Bookings SET payment_status='paid' WHERE id=? AND user_id=?",
        (booking_id, session['user_id'])
    )
    conn.commit()
    conn.close()
    return redirect(f'/profile')


# ============ NEARBY PARKING ============

@app.route('/nearby-parking')
def nearby_parking():
    if 'user_id' not in session:
        return redirect('/login')
    return render_template('nearby_parking.html', name=session['name'])


@app.route('/api/nearby-parking')
def api_nearby_parking():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    try:
        user_lat = float(request.args.get('lat', 0))
        user_lng = float(request.args.get('lng', 0))
        city = request.args.get('city', '')
    except (TypeError, ValueError):
        return jsonify({'error': 'Invalid coordinates'}), 400

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    if city:
        rows = cur.execute("""
            SELECT id, name, address, city, latitude, longitude, total_slots, available_slots,
                   price_per_hour, available_from, available_to
            FROM Parking WHERE city = ?
        """, (city,)).fetchall()
    else:
        rows = cur.execute("""
            SELECT id, name, address, city, latitude, longitude, total_slots, available_slots,
                   price_per_hour, available_from, available_to
            FROM Parking
        """).fetchall()
    conn.close()

    import math
    def haversine(lat1, lng1, lat2, lng2):
        R = 6371
        dlat = math.radians(lat2 - lat1)
        dlng = math.radians(lng2 - lng1)
        a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlng/2)**2
        return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    result = []
    for p in rows:
        dist = haversine(user_lat, user_lng, p[4], p[5]) if user_lat and user_lng else 0
        occ = (p[6] - p[7]) / p[6] if p[6] > 0 else 0
        base = p[8]
        if occ > 0.8:   dyn = int(base * 1.5)
        elif occ > 0.6: dyn = int(base * 1.25)
        elif occ > 0.4: dyn = int(base * 1.1)
        else:           dyn = base
        result.append({
            'id': p[0], 'name': p[1], 'address': p[2], 'city': p[3],
            'latitude': p[4], 'longitude': p[5],
            'total_slots': p[6], 'available_slots': p[7],
            'base_price': base, 'dynamic_price': dyn,
            'distance_km': round(dist, 2),
            'available_from': p[9] if len(p) > 9 else '00:00',
            'available_to':   p[10] if len(p) > 10 else '23:59',
            'maps_url': f"https://www.google.com/maps/search/?api=1&query={p[4]},{p[5]}"
        })
    result.sort(key=lambda x: x['distance_km'])
    return jsonify(result)

@app.route('/api/download-bill/<int:booking_id>')
def download_bill(booking_id):
    if 'user_id' not in session:
        return redirect('/login')

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    row = cur.execute("""
        SELECT b.id, b.start_time, b.duration_hours, b.amount, b.payment_status,
               u.name, u.email, u.phone,
               p.name, p.address, p.latitude, p.longitude,
               s.slot_id
        FROM Bookings b
        JOIN Users u ON b.user_id = u.id
        JOIN Slots s ON b.slot_id = s.slot_id
        JOIN Parking p ON s.parking_id = p.id
        WHERE b.id = ? AND b.user_id = ?
    """, (booking_id, session['user_id'])).fetchone()
    conn.close()

    if not row:
        return "Booking not found", 404

    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.units import cm
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    import io

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, topMargin=2*cm, bottomMargin=2*cm,
                            leftMargin=2*cm, rightMargin=2*cm)
    styles = getSampleStyleSheet()
    story = []

    title_style = ParagraphStyle('title', parent=styles['Title'],
                                  fontSize=22, textColor=colors.HexColor('#0f3460'), spaceAfter=6)
    sub_style = ParagraphStyle('sub', parent=styles['Normal'],
                                fontSize=11, textColor=colors.grey, spaceAfter=20)
    story.append(Paragraph("🚗 SmartPark", title_style))
    story.append(Paragraph("Parking Bill / Receipt", sub_style))
    story.append(Spacer(1, 0.3*cm))

    bid, start_time, dur_h, amount, pay_status, uname, email, phone, pname, ploc, plat, plng, slot_id = row
    start_dt = datetime.fromisoformat(start_time) if start_time else datetime.now()
    end_dt = start_dt + timedelta(hours=float(dur_h or 1))

    data = [
        ["Field", "Details"],
        ["Booking ID", f"#SP{bid:05d}"],
        ["User Name", uname],
        ["Email", email or "—"],
        ["Phone", phone or "—"],
        ["Parking Location", pname],
        ["Address", ploc],
        ["Slot Number", f"#{slot_id}"],
        ["Date", start_dt.strftime("%d %B %Y")],
        ["Start Time", start_dt.strftime("%I:%M %p")],
        ["End Time", end_dt.strftime("%I:%M %p")],
        ["Duration", f"{dur_h} hour(s)"],
        ["Rate", "₹20 / hour"],
        ["Total Amount", f"₹{amount:.2f}"],
        ["Payment Status", (pay_status or "pending").upper()],
    ]

    table = Table(data, colWidths=[6*cm, 11*cm])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f3460')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (0, -1), colors.HexColor('#f0f4ff')),
        ('FONTNAME', (0, 1), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 1), (-1, -1), 11),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f9f9f9')]),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cccccc')),
        ('PADDING', (0, 0), (-1, -1), 8),
        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#e8f5e9')),
        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
        ('TEXTCOLOR', (1, -2), (1, -2), colors.HexColor('#0f3460')),
        ('FONTSIZE', (1, -2), (1, -2), 13),
    ]))
    story.append(table)
    story.append(Spacer(1, 0.5*cm))
    story.append(Paragraph("Thank you for using SmartPark!", styles['Normal']))
    story.append(Paragraph(f"Directions: https://www.google.com/maps/dir/?api=1&destination={plat},{plng}",
                            ParagraphStyle('link', parent=styles['Normal'], textColor=colors.blue, fontSize=9)))

    doc.build(story)
    buf.seek(0)
    from flask import send_file
    return send_file(buf, as_attachment=True,
                     download_name=f"SmartPark_Bill_{bid}.pdf",
                     mimetype='application/pdf')


@app.route('/api/download-ticket/<int:booking_id>')
def download_ticket(booking_id):
    if 'user_id' not in session:
        return redirect('/login')

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    row = cur.execute("""
        SELECT b.id, b.start_time, b.duration_hours, b.amount,
               u.name,
               p.name, p.address, p.latitude, p.longitude,
               s.slot_id,
               e.name
        FROM Bookings b
        JOIN Users u ON b.user_id = u.id
        JOIN Slots s ON b.slot_id = s.slot_id
        JOIN Parking p ON s.parking_id = p.id
        LEFT JOIN Events e ON e.id = (SELECT id FROM Events ORDER BY id DESC LIMIT 1)
        WHERE b.id = ? AND b.user_id = ?
    """, (booking_id, session['user_id'])).fetchone()
    conn.close()

    if not row:
        return "Booking not found", 404

    from reportlab.lib.pagesizes import A5
    from reportlab.lib import colors
    from reportlab.lib.units import cm
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    import io, hashlib

    bid, start_time, dur_h, amount, uname, pname, ploc, plat, plng, slot_id, event_name = row
    unique_code = hashlib.sha256(f"SP{bid}{uname}{start_time}".encode()).hexdigest()[:12].upper()
    start_dt = datetime.fromisoformat(start_time) if start_time else datetime.now()

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A5, topMargin=1.5*cm, bottomMargin=1.5*cm,
                            leftMargin=1.5*cm, rightMargin=1.5*cm)
    styles = getSampleStyleSheet()
    story = []

    title_style = ParagraphStyle('title', parent=styles['Title'],
                                  fontSize=18, textColor=colors.HexColor('#0f3460'), spaceAfter=4)
    story.append(Paragraph("🎫 SmartPark Parking Ticket", title_style))
    if event_name:
        story.append(Paragraph(f"Event: {event_name}", ParagraphStyle('ev', parent=styles['Normal'],
                                fontSize=12, textColor=colors.HexColor('#533483'), spaceAfter=12)))
    story.append(Spacer(1, 0.3*cm))

    data = [
        ["Ticket ID", f"#SP{bid:05d}"],
        ["Holder", uname],
        ["Parking", pname],
        ["Address", ploc],
        ["Slot", f"#{slot_id}"],
        ["Date", start_dt.strftime("%d %B %Y")],
        ["Time", start_dt.strftime("%I:%M %p")],
        ["Duration", f"{dur_h} hr(s)"],
        ["Amount", f"₹{amount:.2f}"],
        ["Unique Code", unique_code],
    ]
    table = Table(data, colWidths=[4.5*cm, 8*cm])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f0f4ff')),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cccccc')),
        ('PADDING', (0, 0), (-1, -1), 7),
        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#fff3cd')),
        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (1, -1), (1, -1), 13),
        ('TEXTCOLOR', (1, -1), (1, -1), colors.HexColor('#0f3460')),
    ]))
    story.append(table)
    story.append(Spacer(1, 0.4*cm))
    story.append(Paragraph(f"Directions: https://www.google.com/maps/dir/?api=1&destination={plat},{plng}",
                            ParagraphStyle('link', parent=styles['Normal'], textColor=colors.blue, fontSize=8)))
    story.append(Spacer(1, 0.2*cm))
    story.append(Paragraph("Present this ticket at the parking entrance.", styles['Normal']))

    doc.build(story)
    buf.seek(0)
    from flask import send_file
    return send_file(buf, as_attachment=True,
                     download_name=f"SmartPark_Ticket_{bid}.pdf",
                     mimetype='application/pdf')


# ============ PROFILE UPDATE ============

@app.route('/profile/update', methods=['POST'])
def update_profile():
    if 'user_id' not in session:
        return redirect('/login')
    phone = request.form.get('phone', '')
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    # Handle photo upload
    photo_filename = None
    if 'photo' in request.files:
        photo = request.files['photo']
        if photo and photo.filename:
            import os
            upload_dir = os.path.join('static', 'uploads')
            os.makedirs(upload_dir, exist_ok=True)
            ext = photo.filename.rsplit('.', 1)[-1].lower()
            photo_filename = f"user_{session['user_id']}.{ext}"
            photo.save(os.path.join(upload_dir, photo_filename))
            cur.execute("UPDATE Users SET phone=?, photo=? WHERE id=?",
                        (phone, photo_filename, session['user_id']))
        else:
            cur.execute("UPDATE Users SET phone=? WHERE id=?", (phone, session['user_id']))
    else:
        cur.execute("UPDATE Users SET phone=? WHERE id=?", (phone, session['user_id']))

    conn.commit()
    conn.close()
    return redirect('/profile')


@app.route('/book/<int:slot_id>')
def book_redirect(slot_id):
    return redirect(f"/reserve/{slot_id}")


@app.route('/enter/<int:slot_id>')
def enter(slot_id):
    if 'user_id' not in session:
        return redirect('/login')

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    owner = cur.execute(
        "SELECT user_id FROM Bookings WHERE slot_id=? AND status='reserved'",
        (slot_id,)
    ).fetchone()

    if not owner or owner[0] != session['user_id']:
        conn.close()
        return redirect('/profile')

    enter_time = datetime.now().isoformat()
    cur.execute(
        "UPDATE Slots SET status='occupied', hold_expiry=NULL WHERE slot_id=?",
        (slot_id,)
    )
    cur.execute(
        "UPDATE Bookings SET status='active', enter_time=? WHERE slot_id=? AND user_id=? AND status='reserved'",
        (enter_time, slot_id, session['user_id'])
    )

    conn.commit()
    conn.close()

    return redirect('/profile')

@app.route('/exit/<int:slot_id>')
def exit(slot_id):
    if 'user_id' not in session:
        return redirect('/login')
    
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    
    booking = cur.execute("""
        SELECT b.enter_time, b.booking_time, b.extended_minutes, p.price_per_hour
        FROM Bookings b
        JOIN Slots s ON b.slot_id = s.slot_id
        JOIN Parking p ON s.parking_id = p.id
        WHERE b.slot_id=? AND b.user_id=? AND b.status='active'
    """, (slot_id, session['user_id'])).fetchone()

    if not booking:
        conn.close()
        return redirect('/profile')

    enter_time, booking_time, extended_minutes, price = booking
    exit_time = datetime.now().isoformat()
    start_time = enter_time if enter_time else booking_time

    duration_minutes = int((datetime.now() - datetime.fromisoformat(start_time)).total_seconds() / 60)
    duration_minutes = max(duration_minutes, 1)
    duration_minutes += extended_minutes or 0
    amount = round(duration_minutes * (price / 60), 2)

    # Update booking status to completed
    cur.execute(
        "UPDATE Bookings SET status='completed', exit_time=?, amount=?, minutes=? WHERE slot_id=? AND user_id=? AND status='active'",
        (exit_time, amount, duration_minutes, slot_id, session['user_id'])
    )

    # Update slot status
    cur.execute(
        "UPDATE Slots SET status='available', hold_expiry=NULL WHERE slot_id=?",
        (slot_id,)
    )

    conn.commit()
    conn.close()

    return redirect('/profile')

def auto_release():
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    slots = cur.execute(
        "SELECT slot_id, parking_id, hold_expiry FROM Slots WHERE status='reserved'"
    ).fetchall()

    for slot in slots:
        if slot[2]:
            expiry = datetime.fromisoformat(slot[2])
            if datetime.now() > expiry:

                # check waitlist
                wait = cur.execute(
                    "SELECT id FROM Waitlist WHERE parking_id=? LIMIT 1",
                    (slot[1],)
                ).fetchone()

                if wait:
                    # give slot to waitlist user
                    cur.execute(
                        "DELETE FROM Waitlist WHERE id=?",
                        (wait[0],)
                    )
                    cur.execute(
                        "UPDATE Slots SET status='reserved', hold_expiry=NULL WHERE slot_id=?",
                        (slot[0],)
                    )
                else:
                    # Mark booking as expired if there's a booking
                    cur.execute(
                        "UPDATE Bookings SET status='expired' WHERE slot_id=? AND status IN ('active', 'reserved')",
                        (slot[0],)
                    )
                    cur.execute(
                        "UPDATE Slots SET status='available', hold_expiry=NULL WHERE slot_id=?",
                        (slot[0],)
                    )

    conn.commit()
    conn.close()

@app.route('/extend/<int:slot_id>')
def extend(slot_id):
    if 'user_id' not in session:
        return redirect('/login')
    
    from datetime import datetime, timedelta

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    owner = cur.execute(
        "SELECT user_id, extended_minutes FROM Bookings WHERE slot_id=? AND status='active'",
        (slot_id,)
    ).fetchone()

    if not owner or owner[0] != session['user_id']:
        conn.close()
        return redirect('/profile')

    new_extended = (owner[1] or 0) + 10

    cur.execute(
        "UPDATE Bookings SET extended_minutes=? WHERE slot_id=? AND user_id=? AND status='active'",
        (new_extended, slot_id, session['user_id'])
    )

    conn.commit()
    conn.close()

    return redirect('/profile')


@app.route('/waitlist/<int:parking_id>')
def join_waitlist(parking_id):
    if 'user_id' not in session:
        return redirect('/login')

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    available_count = cur.execute(
        "SELECT COUNT(*) FROM Slots WHERE parking_id=? AND status='available'",
        (parking_id,)
    ).fetchone()[0]

    if available_count > 0:
        conn.close()
        return redirect(f"/slots/{parking_id}")

    already_waiting = cur.execute(
        "SELECT COUNT(*) FROM Waitlist WHERE parking_id=? AND user_name=?",
        (parking_id, session.get('name', 'User'))
    ).fetchone()[0]

    if already_waiting == 0:
        cur.execute(
            "INSERT INTO Waitlist (parking_id, user_name) VALUES (?, ?)",
            (parking_id, session.get('name', 'User'))
        )
        conn.commit()

    conn.close()
    return redirect(f"/slots/{parking_id}")


# ============ REAL-TIME DATA API ENDPOINTS ============

@app.route('/api/occupancy/<int:parking_id>')
def get_occupancy(parking_id):
    """Get real-time occupancy data for a parking area"""
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    occupancy_data = sensor_service.update_all_occupancy(parking_id)
    
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    total_slots = len(occupancy_data)
    occupied = sum(1 for slot in occupancy_data if slot['occupied'])
    
    return jsonify({
        'parking_id': parking_id,
        'total_slots': total_slots,
        'occupied_slots': occupied,
        'available_slots': total_slots - occupied,
        'occupancy_rate': round((occupied / total_slots * 100), 2) if total_slots > 0 else 0,
        'slots': occupancy_data,
        'timestamp': datetime.now().isoformat()
    })


@app.route('/api/traffic/<float:lat>/<float:lng>')
def get_traffic(lat, lng):
    """Get traffic data for a location"""
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    traffic_data = traffic_service.get_traffic_data(lat, lng)
    return jsonify(traffic_data)


@app.route('/api/weather/<float:lat>/<float:lng>')
def get_weather_data(lat, lng):
    """Get weather data for a location"""
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    weather_data = weather_service.get_weather(lat, lng)
    return jsonify(weather_data)


@app.route('/api/route')
def get_route():
    """Get route information to parking"""
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    origin_lat = request.args.get('origin_lat', type=float)
    origin_lng = request.args.get('origin_lng', type=float)
    dest_lat = request.args.get('dest_lat', type=float)
    dest_lng = request.args.get('dest_lng', type=float)
    
    if None in [origin_lat, origin_lng, dest_lat, dest_lng]:
        return jsonify({'error': 'Missing coordinates'}), 400
    
    route_data = traffic_service.get_route_info(origin_lat, origin_lng, dest_lat, dest_lng)
    return jsonify(route_data)


# ============ OWNER PARKING MANAGEMENT ============

@app.route('/owner/parking')
def owner_parking():
    """Owner views and manages their own parking locations"""
    if 'user_id' not in session or session.get('role') != 'owner':
        return redirect('/login')

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    parkings = cur.execute(
        "SELECT id, name, address, city, total_slots, available_slots, price_per_hour, available_from, available_to FROM Parking WHERE owner_id=?",
        (session['user_id'],)
    ).fetchall()
    conn.close()
    return render_template('owner_parking.html', name=session['name'], parkings=parkings)


@app.route('/api/owner/parking', methods=['GET'])
def api_owner_parking():
    """Get owner's parking locations"""
    if 'user_id' not in session or session.get('role') != 'owner':
        return jsonify({'error': 'Unauthorized'}), 401

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    rows = cur.execute("""
        SELECT id, name, address, city, latitude, longitude,
               total_slots, available_slots, price_per_hour
        FROM Parking WHERE owner_id=?
    """, (session['user_id'],)).fetchall()
    conn.close()

    return jsonify([{
        'id': r[0], 'name': r[1], 'address': r[2], 'city': r[3],
        'latitude': r[4], 'longitude': r[5],
        'total_slots': r[6], 'available_slots': r[7], 'price_per_hour': r[8]
    } for r in rows])


@app.route('/api/owner/parking/add', methods=['POST'])
def add_owner_parking():
    """Owner adds a new parking location"""
    if 'user_id' not in session or session.get('role') != 'owner':
        return jsonify({'error': 'Unauthorized'}), 401

    data = request.get_json(silent=True)
    if not data:
        return jsonify({'error': 'Invalid JSON'}), 400

    required = ['name', 'address', 'city', 'latitude', 'longitude', 'total_slots', 'price_per_hour']
    missing = [f for f in required if f not in data or str(data[f]).strip() == '']
    if missing:
        return jsonify({'error': f'Missing fields: {", ".join(missing)}'}), 400

    try:
        lat = float(data['latitude'])
        lng = float(data['longitude'])
        total = int(data['total_slots'])
        price = int(data['price_per_hour'])
    except (TypeError, ValueError):
        return jsonify({'error': 'Invalid numeric values'}), 400

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO Parking (name, address, city, latitude, longitude,
                             total_slots, available_slots, price_per_hour,
                             available_from, available_to, owner_id, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (data['name'], data['address'], data['city'], lat, lng,
          total, total, price,
          data.get('available_from', '00:00'),
          data.get('available_to', '23:59'),
          session['user_id'], datetime.now().isoformat()))

    # Create slots for this parking
    parking_id = cur.lastrowid
    for _ in range(total):
        cur.execute("INSERT INTO Slots (parking_id, status) VALUES (?, 'available')", (parking_id,))

    conn.commit()
    conn.close()
    print(f"[PARKING] Owner {session['user_id']} added parking '{data['name']}' (id={parking_id})")
    return jsonify({'id': parking_id, 'message': 'Parking added'}), 201


@app.route('/api/owner/parking/edit/<int:parking_id>', methods=['POST'])
def edit_owner_parking(parking_id):
    """Owner edits their parking location"""
    if 'user_id' not in session or session.get('role') != 'owner':
        return jsonify({'error': 'Unauthorized'}), 401

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    # Verify ownership
    existing = cur.execute(
        "SELECT id FROM Parking WHERE id=? AND owner_id=?", (parking_id, session['user_id'])
    ).fetchone()
    if not existing:
        conn.close()
        return jsonify({'error': 'Parking not found or not yours'}), 404

    data = request.get_json(silent=True) or {}
    name = data.get('name', '').strip()
    address = data.get('address', '').strip()
    price = data.get('price_per_hour')
    avail_from = data.get('available_from', '00:00')
    avail_to   = data.get('available_to', '23:59')

    if not name or not address or price is None:
        conn.close()
        return jsonify({'error': 'Missing name, address, or price_per_hour'}), 400

    cur.execute(
        "UPDATE Parking SET name=?, address=?, price_per_hour=?, available_from=?, available_to=? WHERE id=? AND owner_id=?",
        (name, address, int(price), avail_from, avail_to, parking_id, session['user_id'])
    )
    conn.commit()
    conn.close()
    print(f"[PARKING] Owner {session['user_id']} edited parking #{parking_id}")
    return jsonify({'message': 'Parking updated'}), 200


@app.route('/api/owner/parking/delete/<int:parking_id>', methods=['POST'])
def delete_owner_parking(parking_id):
    """Owner deletes their parking location"""
    if 'user_id' not in session or session.get('role') != 'owner':
        return jsonify({'error': 'Unauthorized'}), 401

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    existing = cur.execute(
        "SELECT id FROM Parking WHERE id=? AND owner_id=?", (parking_id, session['user_id'])
    ).fetchone()
    if not existing:
        conn.close()
        return jsonify({'error': 'Parking not found or not yours'}), 404

    # Only delete if no active bookings
    active = cur.execute("""
        SELECT COUNT(*) FROM Bookings b
        JOIN Slots s ON b.slot_id = s.slot_id
        WHERE s.parking_id=? AND b.status IN ('active','reserved')
    """, (parking_id,)).fetchone()[0]
    if active > 0:
        conn.close()
        return jsonify({'error': 'Cannot delete: active bookings exist'}), 400

    cur.execute("DELETE FROM Slots WHERE parking_id=?", (parking_id,))
    cur.execute("DELETE FROM Parking WHERE id=? AND owner_id=?", (parking_id, session['user_id']))
    conn.commit()
    conn.close()
    print(f"[PARKING] Owner {session['user_id']} deleted parking #{parking_id}")
    return jsonify({'message': 'Parking deleted'}), 200


# ============ ADMIN ANALYTICS API ============

@app.route('/api/admin/stats')
def admin_stats_api():
    """Live stats for admin dashboard"""
    if 'user_id' not in session or session.get('role') != 'admin':
        return jsonify({'error': 'Unauthorized'}), 401

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    stats = {
        'total_users':    cur.execute("SELECT COUNT(*) FROM Users WHERE role='user'").fetchone()[0],
        'total_owners':   cur.execute("SELECT COUNT(*) FROM Users WHERE role='owner'").fetchone()[0],
        'total_parkings': cur.execute("SELECT COUNT(*) FROM Parking").fetchone()[0],
        'total_bookings': cur.execute("SELECT COUNT(*) FROM Bookings").fetchone()[0],
        'total_events':   cur.execute("SELECT COUNT(*) FROM Events").fetchone()[0],
        'pending_req':    cur.execute("SELECT COUNT(*) FROM ParkingRequests WHERE status='pending'").fetchone()[0],
        'approved_req':   cur.execute("SELECT COUNT(*) FROM ParkingRequests WHERE status='approved'").fetchone()[0],
    }
    conn.close()
    return jsonify(stats)


# ============ USER BOOKING STATS API ============

@app.route('/api/user/stats')
def user_stats_api():
    """Live stats for user dashboard"""
    if 'user_id' not in session or session.get('role') != 'user':
        return jsonify({'error': 'Unauthorized'}), 401

    uid = session['user_id']
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    stats = {
        'total_bookings': cur.execute("SELECT COUNT(*) FROM Bookings WHERE user_id=?", (uid,)).fetchone()[0],
        'active_count':   cur.execute("SELECT COUNT(*) FROM Bookings WHERE user_id=? AND status IN ('active','reserved')", (uid,)).fetchone()[0],
        'total_spent':    cur.execute("SELECT COALESCE(SUM(amount),0) FROM Bookings WHERE user_id=? AND status='completed'", (uid,)).fetchone()[0],
    }
    conn.close()
    return jsonify(stats)


@app.route('/api/user/bookings')
def user_bookings_api():
    """Recent bookings for user dashboard"""
    if 'user_id' not in session or session.get('role') != 'user':
        return jsonify({'error': 'Unauthorized'}), 401

    uid = session['user_id']
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    rows = cur.execute("""
        SELECT b.id, b.status, b.start_time, b.duration_hours, b.amount,
               b.booking_time, p.name as parking_name
        FROM Bookings b
        JOIN Slots s ON b.slot_id = s.slot_id
        JOIN Parking p ON s.parking_id = p.id
        WHERE b.user_id = ?
        ORDER BY b.booking_time DESC
        LIMIT 20
    """, (uid,)).fetchall()
    conn.close()
    return jsonify([{
        'id': r[0], 'status': r[1], 'start_time': r[2],
        'duration_hours': r[3], 'amount': r[4],
        'booking_time': r[5], 'parking_name': r[6]
    } for r in rows])


if __name__ == '__main__':
    init_db()
    add_sample_data()
    socketio.run(app, debug=True, port=5001)
