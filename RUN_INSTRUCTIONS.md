# SmartPark - Quick Start Guide

## Prerequisites
- Python 3.8+ (tested on Python 3.14)
- pip (Python package manager)

## Installation & Setup

### 1. Install Dependencies
```bash
python -m pip install -r requirements.txt
```

### 2. Run the Application
```bash
python app.py
```

The app will start on: **http://localhost:5001**

### 3. Access the Application
Open your browser and go to: `http://localhost:5001`

## First Time Setup

### Create Test Accounts

**Option 1: Manual Registration**
1. Click "Register now" on login page
2. Fill in details:
   - Name: Your name
   - Email: your@email.com
   - Password: any password
   - Account Type: Select role (User/Owner/Admin)
3. Click "Register Now"
4. Login with your credentials

**Option 2: Quick Test Accounts**
The app auto-creates sample parking data on startup. Use these test accounts:

| Role | Email | Password |
|------|-------|----------|
| User | user@test.com | password123 |
| Admin | admin@test.com | password123 |
| Owner | owner@test.com | password123 |

## Dashboard Access

After login, you'll be redirected to your role-specific dashboard:

### User Dashboard
- View available parking spots
- Make bookings
- Track active bookings
- View booking history

### Admin Dashboard
- View system statistics
- Manage users and owners
- Create events
- Approve parking requests

### Owner Dashboard
- Manage parking locations
- View pending requests
- Chat with admin
- View analytics

## Features Available (Phase 1)

✅ Role-based authentication
✅ User registration with role selection
✅ Role-based login redirects
✅ Three dashboard types
✅ Session management
✅ Logout functionality
✅ Responsive UI design

## Database

- **Type**: SQLite
- **File**: `database.db`
- **Auto-created**: Yes (on first run)
- **Sample data**: Auto-populated with parking spots

## Troubleshooting

### Port Already in Use
If port 5001 is already in use, modify `app.py`:
```python
socketio.run(app, debug=True, port=5002)  # Change 5001 to 5002
```

### Module Not Found Error
```bash
python -m pip install -r requirements.txt
```

### Database Issues
Delete `database.db` and restart the app to reset:
```bash
rm database.db
python app.py
```

## Project Structure

```
smartpark/
├── app.py                    # Main Flask application
├── requirements.txt          # Python dependencies
├── database.db              # SQLite database (auto-created)
├── .env                     # Environment variables
├── templates/               # HTML templates
│   ├── login.html
│   ├── register.html
│   ├── user_dashboard.html
│   ├── admin_dashboard.html
│   ├── owner_dashboard.html
│   ├── home.html
│   ├── profile.html
│   ├── map.html
│   ├── slots.html
│   └── reserve.html
├── static/                  # CSS, JS, images
│   ├── style.css
│   └── realtime.js
└── websocket_events.py      # WebSocket handlers
```

## Next Steps

1. **Phase 2**: Database structure for parking, events, requests
2. **Phase 3**: Real-world data seeding (10 Indian cities)
3. **Phase 4**: Backend APIs
4. **Phase 5**: Google Maps integration
5. **Phase 6**: Booking & navigation
6. **Phase 7**: Event-based parking system
7. **Phase 8**: Chat system
8. **Phase 9**: UI/UX redesign
9. **Phase 10**: Frontend logic
10. **Phase 11**: Environment configuration

## Support

For issues or questions, check:
- `PHASE_1_COMPLETE.md` - Phase 1 details
- `REALTIME_INTEGRATION.md` - Real-time features
- Flask documentation: https://flask.palletsprojects.com/

## Development Notes

- Debug mode is ON (auto-reload on file changes)
- WebSocket support enabled for real-time features
- CORS enabled for API requests
- SQLite database for simplicity

---

**Status**: Phase 1 Complete ✅
**Last Updated**: April 2026
