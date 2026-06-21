# ERD – Plants, Containers & Zones

Relationship cardinalities reflect the implemented schema: a `|o` end marks an
optional (nullable) foreign key. `Observation` is shown as part of the target
model but is **deferred** (not in the MVP schema).

```mermaid
erDiagram
  Garden ||--o{ Location : contains
  Garden ||--o{ WateringZone : has
  Garden ||--o{ Container : has

  Location |o--o{ Container : groups

  PlantSpecies ||--o{ PlantInstance : instantiates
  PlantSpecies ||--o| PlantCareProfile : defines

  WateringZone |o--o{ Container : waters
  Container |o--o{ PlantInstance : holds
  Container ||--o{ Observation : logged_on

  PlantInstance ||--o{ Observation : recorded_for

  Garden {
    uuid id PK
    string name
    string description
    float latitude
    float longitude
    string timezone
    datetime created_at
    datetime updated_at
  }

  Location {
    uuid id PK
    uuid garden_id FK
    string name
    string description
    string location_type
    string sun_exposure
    string notes
    datetime created_at
    datetime updated_at
  }

  PlantSpecies {
    uuid id PK
    string common_name
    string latin_name
    string family
    string category
    bool is_perennial
    bool is_edible
    string description
    datetime created_at
    datetime updated_at
  }

  PlantCareProfile {
    uuid id PK
    uuid plant_species_id FK
    string sun_requirement
    string water_requirement
    string soil_moisture_preference
    string soil_type
    float ph_min
    float ph_max
    float temperature_min_c
    float temperature_max_c
    bool frost_tolerant
    string growth_rate
    int mature_height_cm
    int mature_spread_cm
    int spacing_cm
    string fertilizing_notes
    string pruning_notes
    string harvest_notes
    string care_notes
    string source_name
    string source_url
    string source_confidence
    datetime created_at
    datetime updated_at
  }

  PlantInstance {
    uuid id PK
    uuid plant_species_id FK
    uuid container_id FK
    string name
    string status
    date planted_at
    date germinated_at
    date transplanted_at
    date expected_harvest_start
    date expected_harvest_end
    int quantity
    string health_status
    string notes
    datetime created_at
    datetime updated_at
  }

  Container {
    uuid id PK
    uuid garden_id FK
    uuid location_id FK
    uuid watering_zone_id FK
    string name
    string container_type
    string material
    float volume_liters
    float length_cm
    float width_cm
    float height_cm
    string soil_type
    bool has_drainage
    string notes
    datetime created_at
    datetime updated_at
  }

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

  Observation {
    uuid id PK
    uuid plant_instance_id FK
    uuid container_id FK
    string observation_type
    string title
    string notes
    datetime observed_at
    string photo
    datetime created_at
    datetime updated_at
  }
```
