# Data model

The main fields of each Django model (`backend/*/models.py`), listed from the models themselves; types are
simplified (`string`, `file`, …) and housekeeping fields such as photos and timestamps are left out. Every table
also has an `id` primary key.

```mermaid
erDiagram
    USER ||--o| PATIENT_PROFILE : "has (patients)"
    USER ||--o| HOSPITAL : "logs in as"
    USER ||--o| DOCTOR : "logs in as"
    USER ||--o| PHARMACY : "logs in as"
    HOSPITAL ||--o{ DOCTOR : employs
    HOSPITAL ||--o{ PHARMACY : has
    SPECIALIZATION ||--o{ DOCTOR : "is of"
    DOCTOR ||--o{ CONSULTING_SESSION : runs
    CONSULTING_SESSION ||--o{ BOOKING : "has tokens"
    USER ||--o{ BOOKING : "books (patient)"
    BOOKING ||--o| PRESCRIPTION : "ends with"
    PRESCRIPTION ||--|{ PRESCRIPTION_ITEM : lists
    PRESCRIPTION ||--o{ PHARMACY_REQUEST : "sent as"
    PHARMACY ||--o{ PHARMACY_REQUEST : receives
    BOOKING ||--o{ PAYMENT : "paid by"
    PHARMACY_REQUEST ||--o{ PAYMENT : "paid by"
    USER ||--o{ PAYMENT : pays
    USER ||--o{ COMPLAINT : files

    USER {
        string email UK
        string role "admin | hospital | doctor | pharmacy | patient"
        bool is_active
    }
    PATIENT_PROFILE {
        string name
        string phone
        date date_of_birth "nullable"
        string gender
        string place
    }
    HOSPITAL {
        string name
        string place
        string phone
        string email
        file licence_proof "admin-only download"
        decimal latitude
        decimal longitude
        string approval_status "pending | approved | rejected"
        text rejection_reason
    }
    SPECIALIZATION {
        string name UK "12 canonical names"
        text description
    }
    DOCTOR {
        string name
        string qualification
        int experience_years
        string gender
    }
    PHARMACY {
        string name
        string phone
        string email
    }
    CONSULTING_SESSION {
        date date
        time start_time
        time end_time "> start_time"
        decimal fee ">= 0"
        int capacity ">= 1"
        int current_token "default 0"
        int avg_consult_minutes "default 10"
    }
    BOOKING {
        int token_no "unique per session"
        string description
        string status "booked | cancelled | completed | no_show"
        string payment_status "pending | paid"
    }
    PRESCRIPTION {
        text symptoms
        string diagnosis
        text notes
    }
    PRESCRIPTION_ITEM {
        string medicine
        string dosage
        string frequency
        string duration
    }
    PHARMACY_REQUEST {
        decimal amount "set when accepted"
        string status "pending | accepted | rejected | paid"
        datetime responded_at
        datetime paid_at
        datetime collected_at
    }
    PAYMENT {
        decimal amount
        string provider "simulated | counter"
        string reference UK "SIM-..."
    }
    COMPLAINT {
        string role "sender's role when filed"
        text message
        text reply
        datetime replied_at "null = open"
    }
```

## Rules the database enforces

| Table | Constraint |
|---|---|
| `ConsultingSession` | end after start; capacity ≥ 1; fee ≥ 0 |
| `Booking` | `(session, token_no)` unique; one non-cancelled booking per patient per session |
| `Prescription` | one per booking (1:1) |
| `PharmacyRequest` | one *open* (pending, accepted or paid) request per prescription |
| `Payment` | exactly one of `booking` / `pharmacy_request` is set |
| `Specialization` | unique name |
