# DriveX — System, Data Flow, UML & Database Diagrams

All diagrams below reflect the actual implemented architecture, services, routers, and SQLAlchemy models of DriveX.

---

## 1. System Architecture Diagram

```mermaid
flowchart TB
    subgraph Client["Frontend (React 18 + TypeScript + Vite + Tailwind)"]
        AP["Admin Portal (/admin)"]
        IP["Instructor Portal (/instructor)"]
        SP["Student Portal (/student)"]
        SIM["Virtual Coach 3D (Three.js / R3F)"]
        AC["AuthContext + apiFetchRaw (JWT + AbortController)"]
        AP --> AC
        IP --> AC
        SP --> AC
        SP --> SIM
    end

    subgraph Backend["Backend (FastAPI + Uvicorn + Pydantic v2)"]
        AUTH["Auth & RBAC (/api/v1/auth)"]
        ROUTERS["18 Domain Routers (/api/v1/*)"]
        SVC["Service Layer (Booking, Finance, RTO, Progress, Reminders)"]
        AI["AI Coach Provider (rule_based | Gemini API)"]
        CV["CV Pipeline (OpenCV + MediaPipe + YOLOv8n)"]
        OBD["Vehicle Intelligence (Read-Only OBD-II + Assistant)"]
        ORM["SQLAlchemy 2.0 ORM + Alembic (9c8f9eaab366)"]
    end

    subgraph Infra["Data & Infrastructure"]
        DB[("SQLite (Dev) / PostgreSQL 16 (Prod)")]
        REDIS[("Redis 7 (JWT Revocation, Rate Limit, Sweep Lock)")]
        FS[("Persistent Disk Storage (uploads/, backups/)")]
        GEM["Google Gemini API (Optional when AI_PROVIDER=gemini)"]
    end

    AC -- "HTTPS REST + Bearer JWT" --> AUTH
    AC -- "HTTPS REST + Bearer JWT" --> ROUTERS
    ROUTERS --> SVC
    SVC --> ORM
    ROUTERS --> AI
    ROUTERS --> CV
    ROUTERS --> OBD
    AI -. "Optional HTTPS" .-> GEM
    ORM --> DB
    AUTH --> REDIS
    SVC --> REDIS
    SVC --> FS
    CV --> FS
```

---

## 2. Data Flow Diagrams (DFD)

### DFD Level 0 — Context Diagram

```mermaid
flowchart LR
    Admin["Admin"] -- "Student/Staff/Fleet/Finance/RTO Requests" --> System(("DriveX System"))
    System -- "Analytics, GST Invoices, Alerts, Reports" --> Admin

    Instructor["Instructor"] -- "Attendance, Progress, Assessments, Breakdowns" --> System
    System -- "Cohort Roster, Schedule, Exam Analytics" --> Instructor

    Student["Student"] -- "Registration, Docs, Bookings, Coach/CV Inputs" --> System
    System -- "Course Progress, Invoices, Licence Status, Feedback" --> Student
```

### DFD Level 1 — Main System Processes

```mermaid
flowchart TB
    A["Admin"] --> P1(("1.0 Auth & RBAC"))
    I["Instructor"] --> P1
    S["Student"] --> P1
    P1 <--> D1[("Users & RefreshTokens")]

    A --> P2(("2.0 Student, Course & Doc Mgmt"))
    S --> P2
    P2 <--> D2[("Students, Courses, Enrollments, Documents")]
    P2 <--> FS[("Upload Storage")]

    A --> P3(("3.0 Booking & Scheduling"))
    I --> P3
    S --> P3
    P3 <--> D3[("Bookings, Instructors, Vehicles")]

    I --> P4(("4.0 Progress & Assessments"))
    P4 <--> D4[("DrivingSessions, SkillAssessments, Progress")]
    D4 --> S

    A --> P5(("5.0 Finance & GST Invoicing"))
    P5 <--> D5[("Invoices, Payments, Adjustments")]
    D5 --> S

    A --> P6(("6.0 RTO, Reminders & Analytics"))
    P6 <--> D6[("LL/DL Applications, NotificationLogs")]
```

### DFD Level 2 — Student Registration & Lesson Management

```mermaid
flowchart TB
    S["Student / Admin"] --> P21(("2.1 Validate & Register Student"))
    P21 --> D1[("users & students")]
    P21 --> P22(("2.2 Create Course Enrollment"))
    P22 --> D2[("enrollments")]
    P22 --> P23(("2.3 Generate Invoice"))
    P23 --> D3[("invoices")]

    A2["Admin / Student"] --> P31(("3.1 Check Instructor & Vehicle Availability"))
    P31 <--> D4[("instructor_availabilities, bookings, vehicles")]
    P31 --> P32(("3.2 Lock & Create Booking"))
    P32 --> D5[("bookings")]
    I2["Instructor"] --> P33(("3.3 Complete Lesson & Update Progress"))
    P33 --> D6[("driving_sessions, driving_progress")]
```

---

## 3. UML Diagrams

### 3.1 Use Case Diagram

```mermaid
flowchart LR
    Admin["Admin"]
    Instructor["Instructor"]
    Student["Student"]

    subgraph DriveX["DriveX System"]
        UC1(("Manage Users & RBAC"))
        UC2(("Register & Verify Students/Docs"))
        UC3(("Manage Courses, Fleet & Breakdowns"))
        UC4(("Manage Invoices, Payments & GST"))
        UC5(("Manage RTO & Licence Expiries"))
        UC6(("Book & Manage Driving Lessons"))
        UC7(("Record Attendance, Progress & Assessments"))
        UC8(("View Progress, Invoices & Notifications"))
        UC9(("Use 3D Virtual Coach & AI Analysis"))
    end

    Admin --> UC1
    Admin --> UC2
    Admin --> UC3
    Admin --> UC4
    Admin --> UC5
    Admin --> UC6
    Instructor --> UC6
    Instructor --> UC7
    Instructor --> UC3
    Student --> UC2
    Student --> UC6
    Student --> UC8
    Student --> UC9
```

### 3.2 Class Diagram (Core Domain Models)

```mermaid
classDiagram
    class User {
        +int id
        +string email
        +UserRole role
        +bool is_active
    }
    class Student {
        +int id
        +string student_code
        +int user_id
        +StudentStatus status
    }
    class Instructor {
        +int id
        +string instructor_code
        +int user_id
        +string licence_number
    }
    class Vehicle {
        +int id
        +string vehicle_code
        +string registration_number
        +VehicleCategory category
        +VehicleStatus status
    }
    class Booking {
        +int id
        +string booking_ref
        +int student_id
        +int instructor_id
        +int vehicle_id
        +BookingStatus status
    }
    class Invoice {
        +int id
        +string invoice_number
        +int student_id
        +Decimal total_amount
        +Decimal amount_paid
        +Decimal balance_due
    }
    class VehicleIncident {
        +int id
        +int vehicle_id
        +IncidentSeverity severity
        +IncidentStatus status
        +Decimal repair_cost_inr
    }

    User "1" --> "0..1" Student
    User "1" --> "0..1" Instructor
    Student "1" --> "*" Booking
    Instructor "1" --> "*" Booking
    Vehicle "1" --> "*" Booking
    Student "1" --> "*" Invoice
    Vehicle "1" --> "*" VehicleIncident
```

### 3.3 Sequence Diagram — Student Registration

```mermaid
sequenceDiagram
    actor User as Student / Admin
    participant UI as Frontend (React)
    participant API as FastAPI (/auth/register or /students)
    participant DB as SQLite / PostgreSQL

    User->>UI: Submit registration details
    UI->>API: POST /api/v1/auth/register or /students
    API->>DB: Check duplicate email/phone
    DB-->>API: Unique confirmed
    API->>DB: Hash password (bcrypt) & insert User + Student (STU-xxxxx)
    DB-->>API: Committed record
    API-->>UI: 201 Created (Student profile)
    UI-->>User: Display confirmation & profile
```

### 3.4 Sequence Diagram — Lesson Booking

```mermaid
sequenceDiagram
    actor Actor as Admin / Student
    participant UI as BookingsPanel
    participant API as FastAPI (/api/v1/bookings)
    participant DB as Database (BEGIN IMMEDIATE / FOR UPDATE)

    Actor->>UI: Select student, course, instructor, vehicle, slot
    UI->>API: POST /api/v1/bookings
    API->>DB: Acquire transaction lock
    API->>DB: Verify instructor hours, vehicle status, no overlapping bookings
    DB-->>API: Slot available
    API->>DB: Insert Booking (BK-xxxxx)
    DB-->>API: Commit
    API-->>UI: 201 Created
    UI-->>Actor: Booking scheduled
```

### 3.5 Sequence Diagram — Instructor Updates Student Progress

```mermaid
sequenceDiagram
    actor Inst as Instructor
    participant UI as InstructorDashboard
    participant API as FastAPI (/progress, /bookings)
    participant DB as Database

    Inst->>UI: Mark lesson completed & submit skill assessment
    UI->>API: POST /api/v1/bookings/{id}/complete & /progress/assessments
    API->>DB: Verify Instructor is assigned to Student
    API->>DB: Atomically insert DrivingSession, update DrivingProgress, save SkillAssessment
    DB-->>API: Committed
    API-->>UI: 200 OK
    UI-->>Inst: Progress & ratings updated
```

### 3.6 Sequence Diagram — Student Views Learning Analytics

```mermaid
sequenceDiagram
    actor Stu as Student
    participant UI as StudentDashboard
    participant API as FastAPI (/dashboards/student/portal)
    participant DB as Database

    Stu->>UI: Open Student Dashboard
    UI->>API: GET /api/v1/dashboards/student/portal (Bearer JWT)
    API->>DB: Query Student, Enrollment, Progress, Sessions, Assessments, Invoices, Licences
    DB-->>API: Student-scoped dataset
    API-->>UI: 200 OK (JSON payload)
    UI-->>Stu: Render Recharts progress graph, lessons, feedback & licence status
```

### 3.7 Activity Diagram — Licence Application Workflow

```mermaid
flowchart TD
    Start(["Start"]) --> ApplyLL["Submit Learner's Licence (LL) Application"]
    ApplyLL --> LLTest["Take LL Test"]
    LLTest --> LLPass{"Passed?"}
    LLPass -- "No" --> RetestLL["Schedule LL Retest"]
    RetestLL --> LLTest
    LLPass -- "Yes" --> IssueLL["LL Issued (6-month validity, 30-day min wait)"]
    IssueLL --> ApplyDL["Submit Permanent Driving Licence (DL) Application"]
    ApplyDL --> RTOTest["Appear for RTO Practical Test"]
    RTOTest --> DLPass{"Passed?"}
    DLPass -- "No" --> RetestDL["Schedule DL Retest"]
    RetestDL --> RTOTest
    DLPass -- "Yes" --> IssueDL["DL Issued & Expiry Monitored"]
    IssueDL --> End(["End"])
```

---

## 4. Entity-Relationship (ER) Diagram

```mermaid
erDiagram
    USERS ||--o| STUDENTS : "links"
    USERS ||--o| INSTRUCTORS : "links"
    USERS ||--o{ REFRESH_TOKENS : "owns"
    STUDENTS ||--o{ STUDENT_DOCUMENTS : "uploads"
    STUDENTS ||--o{ ENROLLMENTS : "enrolls"
    COURSES ||--o{ ENROLLMENTS : "defines"
    STUDENTS ||--o{ STUDENT_INSTRUCTOR_ASSIGNMENTS : "assigned"
    INSTRUCTORS ||--o{ STUDENT_INSTRUCTOR_ASSIGNMENTS : "teaches"
    STUDENTS ||--o{ BOOKINGS : "books"
    INSTRUCTORS ||--o{ BOOKINGS : "conducts"
    VEHICLES ||--o{ BOOKINGS : "used_in"
    BOOKINGS ||--o| DRIVING_SESSIONS : "records"
    STUDENTS ||--o{ INVOICES : "billed"
    INVOICES ||--o{ INVOICE_ITEMS : "contains"
    INVOICES ||--o{ PAYMENTS : "paid_by"
    STUDENTS ||--o{ LEARNER_LICENCE_APPLICATIONS : "applies"
    STUDENTS ||--o{ DRIVING_LICENCE_APPLICATIONS : "applies"
    VEHICLES ||--o{ VEHICLE_DOCUMENTS : "holds"
    VEHICLES ||--o{ VEHICLE_MAINTENANCES : "serviced"
    VEHICLES ||--o{ VEHICLE_INCIDENTS : "reports"
```
