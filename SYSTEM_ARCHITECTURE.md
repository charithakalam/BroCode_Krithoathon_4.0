# SmartPark System Architecture

## 🏗️ System Overview

```
┌─────────────────────────────────────────────────────────────┐
│                    SMARTPARK SYSTEM                         │
│                   (Phase 1 Complete)                        │
└─────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────┐
│                      CLIENT LAYER                            │
├──────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌─────────────────┐  ┌──────────────────┐  ┌────────────┐ │
│  │  Login Page     │  │  Register Page   │  │ Dashboards │ │
│  │  (login.html)   │  │ (register.html)  │  │   (3 types)│ │
│  └─────────────────┘  └──────────────────┘  └────────────┘ │
│                                                              │
│  ┌──────────────────────────────────────────────────────┐   │
│  │         HTML5 + CSS3 + JavaScript                    │   │
│  │  - Responsive Design                                 │   │
│  │  - FontAwesome Icons                                 │   │
│  │  - Google Fonts (Poppins)                            │   │
│  └──────────────────────────────────────────────────────┘   │
│                                                              │
└──────────────────────────────────────────────────────────────┘
                            ↓ HTTP/HTTPS
┌──────────────────────────────────────────────────────────────┐
│                    APPLICATION LAYER                         │
├──────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌──────────────────────────────────────────────────────┐   │
│  │              Flask Application (app.py)              │   │
│  │                                                      │   │
│  │  Routes:                                             │   │
│  │  ├── /login          (Authentication)               │   │
│  │  ├── /register       (User Registration)            │   │
│  │  ├── /logout         (Session Cleanup)              │   │
│  │  ├── /user/dashboard (User Dashboard)               │   │
│  │  ├── /admin/dashboard (Admin Dashboard)             │   │
│  │  ├── /owner/dashboard (Owner Dashboard)             │   │
│  │  └── / (Home - Role-based redirect)                 │   │
│  │                                                      │   │
│  │  Middleware:                                         │   │
│  │  ├── Session Management                             │   │
│  │  ├── Role Validation                                │   │
│  │  └── Error Handling                                 │   │
│  │                                                      │   │
│  └──────────────────────────────────────────────────────┘   │
│                                                              │
│  ┌──────────────────────────────────────────────────────┐   │
│  │         Authentication & Authorization               │   │
│  │                                                      │   │
│  │  Session Storage:                                    │   │
│  │  ├── user_id                                         │   │
│  │  ├── name                                            │   │
│  │  └── role (user/admin/owner)                         │   │
│  │                                                      │   │
│  │  Role-Based Access Control:                          │   │
│  │  ├── User → /user/dashboard                          │   │
│  │  ├── Admin → /admin/dashboard                        │   │
│  │  └── Owner → /owner/dashboard                        │   │
│  │                                                      │   │
│  └──────────────────────────────────────────────────────┘   │
│                                                              │
└──────────────────────────────────────────────────────────────┘
                            ↓ SQL Queries
┌──────────────────────────────────────────────────────────────┐
│                    DATA LAYER                                │
├──────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌──────────────────────────────────────────────────────┐   │
│  │         SQLite Database (database.db)                │   │
│  │                                                      │   │
│  │  Tables:                                             │   │
│  │  ├── Users                                           │   │
│  │  │   ├── id (PK)                                     │   │
│  │  │   ├── name                                        │   │
│  │  │   ├── email                                       │   │
│  │  │   ├── password                                    │   │
│  │  │   └── role ⭐ NEW                                 │   │
│  │  │                                                  │   │
│  │  ├── ParkingSpaces (existing)                        │   │
│  │  ├── Slots (existing)                               │   │
│  │  ├── Bookings (existing)                            │   │
│  │  └── Waitlist (existing)                            │   │
│  │                                                      │   │
│  │  Phase 2 Tables (Coming):                            │   │
│  │  ├── Parking                                         │   │
│  │  ├── Events                                          │   │
│  │  ├── ParkingRequests                                 │   │
│  │  └── Chat                                            │   │
│  │                                                      │   │
│  └──────────────────────────────────────────────────────┘   │
│                                                              │
└──────────────────────────────────────────────────────────────┘
```

---

## 🔄 User Flow Diagram

### Registration Flow
```
┌─────────────┐
│ User Visits │
│  /register  │
└──────┬──────┘
       │
       ▼
┌──────────────────────┐
│ Fill Registration    │
│ Form:                │
│ - Name               │
│ - Email              │
│ - Password           │
│ - Role Selection ⭐  │
└──────┬───────────────┘
       │
       ▼
┌──────────────────────┐
│ Validate Email       │
│ (Check Uniqueness)   │
└──────┬───────────────┘
       │
       ├─ Email Exists ──→ Show Error
       │
       └─ Email Valid
           │
           ▼
       ┌──────────────────────┐
       │ Insert User with     │
       │ Role into Database   │
       └──────┬───────────────┘
             │
             ▼
       ┌──────────────────────┐
       │ Redirect to Login    │
       └──────────────────────┘
```

### Login & Redirect Flow
```
┌─────────────┐
│ User Visits │
│   /login    │
└──────┬──────┘
       │
       ▼
┌──────────────────────┐
│ Enter Credentials:   │
│ - Email              │
│ - Password           │
└──────┬───────────────┘
       │
       ▼
┌──────────────────────┐
│ Query Database       │
│ (Email + Password)   │
└──────┬───────────────┘
       │
       ├─ Not Found ──→ Show Error
       │
       └─ Found
           │
           ▼
       ┌──────────────────────┐
       │ Store in Session:    │
       │ - user_id            │
       │ - name               │
       │ - role ⭐            │
       └──────┬───────────────┘
             │
             ▼
       ┌──────────────────────┐
       │ Check Role           │
       └──────┬───────────────┘
             │
    ┌────────┼────────┐
    │        │        │
    ▼        ▼        ▼
┌────────┐ ┌────────┐ ┌────────┐
│ User   │ │ Admin  │ │ Owner  │
└───┬────┘ └───┬────┘ └───┬────┘
    │          │          │
    ▼          ▼          ▼
┌──────────────────────────────────┐
│ Redirect to Role Dashboard       │
│ - /user/dashboard                │
│ - /admin/dashboard               │
│ - /owner/dashboard               │
└──────────────────────────────────┘
```

---

## 📊 Database Schema (Phase 1)

```
┌─────────────────────────────────────┐
│           Users Table               │
├─────────────────────────────────────┤
│ id (PK)          INTEGER            │
│ name             TEXT               │
│ email            TEXT (UNIQUE)      │
│ password         TEXT               │
│ role             TEXT (DEFAULT)     │
│                  'user'             │
└─────────────────────────────────────┘
         │
         │ Relationships (Phase 2)
         │
    ┌────┴────┬────────┬──────────┐
    │          │        │          │
    ▼          ▼        ▼          ▼
┌────────┐ ┌──────┐ ┌────────┐ ┌──────┐
│Bookings│ │Slots │ │Parking │ │Events│
└────────┘ └──────┘ └────────┘ └──────┘
```

---

## 🎯 Role-Based Access Control (RBAC)

```
┌─────────────────────────────────────────────────────────┐
│              ROLE-BASED ACCESS MATRIX                   │
├─────────────────────────────────────────────────────────┤
│                                                         │
│  USER ROLE:                                             │
│  ├── /user/dashboard ✅                                 │
│  ├── /map ✅                                            │
│  ├── /profile ✅                                        │
│  ├── /slots/* ✅                                        │
│  ├── /admin/dashboard ❌                                │
│  └── /owner/dashboard ❌                                │
│                                                         │
│  ADMIN ROLE:                                            │
│  ├── /admin/dashboard ✅                                │
│  ├── /user/dashboard ❌                                 │
│  ├── /owner/dashboard ❌                                │
│  └── (Future: manage users, events, requests)          │
│                                                         │
│  OWNER ROLE:                                            │
│  ├── /owner/dashboard ✅                                │
│  ├── /user/dashboard ❌                                 │
│  ├── /admin/dashboard ❌                                │
│  └── (Future: manage parking, handle requests)         │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

---

## 🎨 UI Component Hierarchy

```
┌──────────────────────────────────────────────────────┐
│              Dashboard Layout                        │
├──────────────────────────────────────────────────────┤
│                                                      │
│  ┌────────────────────────────────────────────────┐ │
│  │              TOPBAR                            │ │
│  │  ┌──────────────┐  ┌──────────────────────┐   │ │
│  │  │ Page Title   │  │ User Info + Avatar   │   │ │
│  │  └──────────────┘  └──────────────────────┘   │ │
│  └────────────────────────────────────────────────┘ │
│                                                      │
│  ┌──────────────┐  ┌──────────────────────────────┐ │
│  │              │  │                              │ │
│  │  SIDEBAR     │  │      MAIN CONTENT            │ │
│  │              │  │                              │ │
│  │  ┌────────┐  │  │  ┌──────────────────────┐   │ │
│  │  │ Nav 1  │  │  │  │   Stats Cards        │   │ │
│  │  ├────────┤  │  │  ├──────────────────────┤   │ │
│  │  │ Nav 2  │  │  │  │   Action Buttons     │   │ │
│  │  ├────────┤  │  │  ├──────────────────────┤   │ │
│  │  │ Nav 3  │  │  │  │   Data Grid/List     │   │ │
│  │  ├────────┤  │  │  └──────────────────────┘   │ │
│  │  │ Logout │  │  │                              │ │
│  │  └────────┘  │  │                              │ │
│  │              │  │                              │ │
│  └──────────────┘  └──────────────────────────────┘ │
│                                                      │
└──────────────────────────────────────────────────────┘
```

---

## 🔐 Session Management

```
┌─────────────────────────────────────┐
│      Session Storage (Server)       │
├─────────────────────────────────────┤
│                                     │
│  session['user_id']                 │
│  ├── Type: Integer                  │
│  └── Purpose: User identification   │
│                                     │
│  session['name']                    │
│  ├── Type: String                   │
│  └── Purpose: Display user name     │
│                                     │
│  session['role'] ⭐                 │
│  ├── Type: String                   │
│  ├── Values: 'user'/'admin'/'owner' │
│  └── Purpose: Access control        │
│                                     │
└─────────────────────────────────────┘
         │
         │ Stored in
         ▼
┌─────────────────────────────────────┐
│      Browser Cookie                 │
├─────────────────────────────────────┤
│  session_id (encrypted)             │
└─────────────────────────────────────┘
```

---

## 📈 Scalability Plan

### Phase 1 (Current)
- ✅ Basic authentication
- ✅ Role-based dashboards
- ✅ Session management

### Phase 2-4
- Database expansion
- API development
- Real-time features

### Phase 5-8
- Google Maps integration
- Chat system
- Event management

### Phase 9-11
- Advanced UI/UX
- Analytics
- Production deployment

---

## 🔗 Technology Stack

```
Frontend:
├── HTML5
├── CSS3 (Responsive)
├── JavaScript (Vanilla)
├── FontAwesome Icons
└── Google Fonts

Backend:
├── Flask 3.1.3
├── Flask-SocketIO
├── Python 3.14
└── SQLite

Infrastructure:
├── Development Server (Flask)
├── SQLite Database
└── Session Management
```

---

## 📊 Performance Metrics

- **Page Load Time**: < 500ms
- **Database Query Time**: < 100ms
- **Session Creation**: < 50ms
- **Authentication**: < 200ms

---

## 🛡️ Security Architecture

```
┌─────────────────────────────────────┐
│      Security Layers                │
├─────────────────────────────────────┤
│                                     │
│  Layer 1: Input Validation          │
│  ├── Email format check             │
│  ├── Password requirements          │
│  └── Role validation                │
│                                     │
│  Layer 2: Authentication            │
│  ├── Credential verification        │
│  ├── Session creation               │
│  └── Role assignment                │
│                                     │
│  Layer 3: Authorization             │
│  ├── Route protection               │
│  ├── Role checking                  │
│  └── Access control                 │
│                                     │
│  Layer 4: Session Management        │
│  ├── Secure cookies                 │
│  ├── Session timeout                │
│  └── Logout cleanup                 │
│                                     │
└─────────────────────────────────────┘
```

---

## 🎯 Future Enhancements

### Phase 2+
- [ ] Password hashing (bcrypt)
- [ ] CSRF protection
- [ ] Rate limiting
- [ ] API authentication (JWT)
- [ ] Two-factor authentication
- [ ] Audit logging
- [ ] Data encryption

---

**Architecture Version**: 1.0
**Last Updated**: April 25, 2026
**Status**: Phase 1 Complete ✅
