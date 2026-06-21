# ERD – Devices, Sensors & Automation

Relationship cardinalities reflect the implemented schema: a `|o` end marks an
optional (nullable) foreign key. `AutomationRule` and `AutomationDecision` are
shown as part of the target model but are **deferred** (not in the MVP schema).

```mermaid
erDiagram
  Device |o--o{ WateringZone : controls
  WateringZone |o--o{ Sensor : monitors
  WateringZone |o--o{ Actuator : controlled_by
  WateringZone ||--o{ WateringEvent : logs
  WateringZone ||--o{ AutomationRule : governs

  Device ||--o{ Sensor : owns
  Device ||--o{ Actuator : owns
  Device |o--o{ WateringEvent : triggers

  Sensor ||--o{ SensorReading : produces

  AutomationRule ||--o{ AutomationDecision : produces

  WateringZone {
    uuid id PK
    uuid garden_id FK
    uuid device_id FK
    string name
    string description
    int zone_number
    float target_moisture_min_percent
    float target_moisture_max_percent
    int max_watering_duration_seconds
    int max_daily_watering_seconds
    int cooldown_seconds
    bool auto_watering_enabled
    bool is_active
    datetime created_at
    datetime updated_at
  }

  Device {
    uuid id PK
    string name
    string device_uid
    string device_type
    string firmware_version
    string status
    datetime last_seen_at
    inet ip_address
    macaddr mac_address
    string mqtt_username
    string location_notes
    bool is_active
    datetime created_at
    datetime updated_at
  }

  Sensor {
    uuid id PK
    uuid device_id FK
    uuid watering_zone_id FK
    string name
    string sensor_uid
    string sensor_type
    string unit
    int gpio_pin
    string i2c_address
    float calibration_min_raw
    float calibration_max_raw
    float calibration_dry_raw
    float calibration_wet_raw
    float last_value
    datetime last_seen_at
    bool is_active
    datetime created_at
    datetime updated_at
  }

  SensorReading {
    uuid id PK
    uuid sensor_id FK
    uuid device_id FK
    uuid watering_zone_id FK
    datetime timestamp
    float value
    float raw_value
    string unit
    string quality
    jsonb metadata_json
    datetime created_at
  }

  Actuator {
    uuid id PK
    uuid device_id FK
    uuid watering_zone_id FK
    string name
    string actuator_type
    int gpio_pin
    bool normally_closed
    int max_runtime_seconds
    string status
    datetime last_activated_at
    bool is_active
    datetime created_at
    datetime updated_at
  }

  WateringEvent {
    uuid id PK
    uuid watering_zone_id FK
    uuid device_id FK
    string trigger_type
    string status
    int requested_duration_seconds
    int actual_duration_seconds
    float estimated_liters
    int flow_pulses
    datetime started_at
    datetime ended_at
    string reason
    string error_message
    string command_id
    string created_by
    datetime created_at
  }

  AutomationRule {
    uuid id PK
    uuid watering_zone_id FK
    string name
    bool is_enabled
    int priority
    float moisture_threshold_percent
    int water_duration_seconds
    int minimum_cooldown_seconds
    time allowed_start_time
    time allowed_end_time
    float skip_if_rain_forecast_mm
    int forecast_window_hours
    int max_daily_watering_seconds
    datetime created_at
    datetime updated_at
  }

  AutomationDecision {
    uuid id PK
    uuid automation_rule_id FK
    uuid watering_zone_id FK
    datetime timestamp
    string decision
    string reason
    jsonb input_snapshot_json
    datetime created_at
  }
```
