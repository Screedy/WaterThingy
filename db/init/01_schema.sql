-- ============================================================================
-- WaterThingy — database schema
--
-- Runs ONCE, on first init of an EMPTY data directory (the pgdata volume),
-- executed by the postgres entrypoint as ${POSTGRES_USER} against ${POSTGRES_DB}.
-- Do not edit: this is migration 0001. Change the schema with a new migration
-- in backend/migrations/versions (see README.md, "Database migrations").
--
-- Target: postgres:18.x (uses uuidv7(), PG18+). On older PostgreSQL replace
-- uuidv7() with gen_random_uuid().
-- ============================================================================

SET client_min_messages = warning;

CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS trigger AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- ============================================================================
-- USERS & ACCESS
-- ============================================================================

-- Table named app_user because `user` is a reserved word in PostgreSQL.
CREATE TABLE app_user (
    id            uuid PRIMARY KEY DEFAULT uuidv7(),
    display_name  text NOT NULL,
    email         text NOT NULL UNIQUE,        -- store lowercased; app validates format
    password_hash text NOT NULL,               -- bcrypt/argon2id hash ONLY, never plaintext
    -- App-level role. 'admin' is the instance owner (manages users, can manage any
    -- garden); 'user' is everyone else. Per-garden access/permission lives on
    -- garden_member.role (owner/editor/viewer).
    role          text NOT NULL DEFAULT 'user'
                      CHECK (role IN ('admin','user')),
    is_active     boolean NOT NULL DEFAULT true,
    -- Required by fastapi-users. `role` drives app RBAC; is_superuser is the
    -- library's own privileged flag, is_verified gates email confirmation.
    is_superuser  boolean NOT NULL DEFAULT false,
    is_verified   boolean NOT NULL DEFAULT false,
    last_login_at timestamptz,
    created_at    timestamptz NOT NULL DEFAULT now(),
    updated_at    timestamptz NOT NULL DEFAULT now()
);

-- One row per user. Booleans are notification toggles.
CREATE TABLE notification_preference (
    id           uuid PRIMARY KEY DEFAULT uuidv7(),
    user_id      uuid NOT NULL UNIQUE REFERENCES app_user(id) ON DELETE CASCADE,
    -- problem alerts: on by default
    soil_moisture_low     boolean NOT NULL DEFAULT true,
    soil_moisture_high    boolean NOT NULL DEFAULT true,
    plant_health_change   boolean NOT NULL DEFAULT true,
    watering_failed       boolean NOT NULL DEFAULT true,
    device_offline        boolean NOT NULL DEFAULT true,
    firmware_update       boolean NOT NULL DEFAULT true,
    -- routine / digest: off by default to reduce noise
    watering_completed    boolean NOT NULL DEFAULT false,
    auto_watering_skipped boolean NOT NULL DEFAULT false,
    daily_summary         boolean NOT NULL DEFAULT false,
    weekly_report         boolean NOT NULL DEFAULT false,
    created_at   timestamptz NOT NULL DEFAULT now(),
    updated_at   timestamptz NOT NULL DEFAULT now()
);

-- App-level invitations: registration is invite-only, so an invite is how a new account
-- comes into being. The link carries `token`; the invited person sets up their own
-- app_user on acceptance (with the app role on the invite). Garden access is granted
-- separately, by assigning the user to a garden (see garden_member).
CREATE TABLE invite (
    id               uuid PRIMARY KEY DEFAULT uuidv7(),
    email            text NOT NULL,             -- address being invited
    role             text NOT NULL CHECK (role IN ('admin','user')),  -- app role granted on accept
    token            text NOT NULL UNIQUE,      -- high-entropy random; consider storing a hash at hardening
    status           text NOT NULL DEFAULT 'pending'
                         CHECK (status IN ('pending','accepted','revoked','expired')),
    invited_by       uuid REFERENCES app_user(id) ON DELETE SET NULL,
    accepted_user_id uuid REFERENCES app_user(id) ON DELETE SET NULL,
    expires_at       timestamptz,
    accepted_at      timestamptz,
    created_at       timestamptz NOT NULL DEFAULT now(),
    updated_at       timestamptz NOT NULL DEFAULT now()
);

-- Prevent two simultaneously-pending invites for the same address.
CREATE UNIQUE INDEX uq_invite_pending_email ON invite (email) WHERE status = 'pending';

-- Single-row table holding instance-wide settings (the server's own identity,
-- shown e.g. on the login screen). The `id` CHECK guarantees exactly one row.
CREATE TABLE instance_setting (
    id          boolean PRIMARY KEY DEFAULT true CHECK (id),
    server_name text NOT NULL DEFAULT 'home-server-01',
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now()
);

-- ============================================================================
-- REFERENCE / LOOKUP TABLES
-- ============================================================================

-- Reusable soil/potting mixes. Drainage + water retention matter for watering
-- decisions (how fast a container dries and how to read its moisture).
CREATE TABLE soil_mix (
    id              uuid PRIMARY KEY DEFAULT uuidv7(),
    garden_id       uuid NOT NULL,                -- FK added after garden table (defined later)
    name            text NOT NULL,
    description     text,
    components      text,                       -- legacy free-text summary (superseded by composition)
    category        text CHECK (category IN ('custom','store_bought','amended')),
    brand           text,                       -- product/brand name for store-bought & amended mixes
    product_url     text,                       -- link to the product
    composition     jsonb NOT NULL DEFAULT '[]'::jsonb,  -- [{ "name": "...", "percent": 0-100 }]
    drainage        text CHECK (drainage IN ('low','medium','high','very_high')),
    water_retention text CHECK (water_retention IN ('low','medium','high','unknown')),
    ph_min          double precision CHECK (ph_min BETWEEN 0 AND 14),
    ph_max          double precision CHECK (ph_max BETWEEN 0 AND 14),
    is_default      boolean NOT NULL DEFAULT false,
    notes           text,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT soil_mix_ph_ordered CHECK (ph_min IS NULL OR ph_max IS NULL OR ph_min <= ph_max),
    UNIQUE (garden_id, name)
);

-- Free-form tags for species (edible, perennial, drought_tolerant, custom, ...).
-- is_system marks built-in tags; custom tags get is_system = false.
CREATE TABLE plant_tag (
    id         uuid PRIMARY KEY DEFAULT uuidv7(),
    name       text NOT NULL UNIQUE,
    tag_group  text,                            -- optional grouping: lifecycle, use, tolerance, ...
    color      text,                            -- optional hex for UI chips, e.g. '#4caf50'
    is_system  boolean NOT NULL DEFAULT false,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

-- ============================================================================
-- GARDEN
-- ============================================================================
CREATE TABLE garden (
    id          uuid PRIMARY KEY DEFAULT uuidv7(),
    name        text NOT NULL,
    garden_type text,                            -- balcony | allotment | indoor | rooftop | greenhouse | back_garden
    description text,
    latitude    double precision CHECK (latitude  BETWEEN -90  AND 90),
    longitude   double precision CHECK (longitude BETWEEN -180 AND 180),
    timezone    text NOT NULL DEFAULT 'UTC',
    weather_location text,                       -- place name for weather (geocoded client-side); falls back to timezone city
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now()
);

-- Per-garden access control: a row grants a user access to a garden.
CREATE TABLE garden_member (
    garden_id  uuid NOT NULL REFERENCES garden(id)   ON DELETE CASCADE,
    user_id    uuid NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
    -- Per-garden permission: viewer = read-only, editor = read + modify garden data,
    -- owner = editor + manage members/garden (the creator).
    role       text NOT NULL DEFAULT 'viewer'
                   CHECK (role IN ('owner','editor','viewer')),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (garden_id, user_id)
);

-- soil_mix.garden_id FK (soil_mix is defined before garden).
ALTER TABLE soil_mix
    ADD CONSTRAINT soil_mix_garden_fk FOREIGN KEY (garden_id) REFERENCES garden(id) ON DELETE CASCADE;

CREATE TABLE location (
    id            uuid PRIMARY KEY DEFAULT uuidv7(),
    garden_id     uuid NOT NULL REFERENCES garden(id) ON DELETE CASCADE,
    name          text NOT NULL,
    description   text,
    location_type text CHECK (location_type IN (
                      'balcony','raised_bed','greenhouse',
                      'indoor_windowsill','outdoor_bed','terrace')),
    sun_exposure  text,
    notes         text,
    created_at    timestamptz NOT NULL DEFAULT now(),
    updated_at    timestamptz NOT NULL DEFAULT now()
);

-- ============================================================================
-- PLANT SPECIES + TAGS
-- ============================================================================
-- Reference data, typically sourced from Trefle (then locally editable).
-- Lifecycle/use attributes that used to be booleans (is_perennial, is_edible)
-- are now tags. `category` remains the single primary classification.
CREATE TABLE plant_species (
    id           uuid PRIMARY KEY DEFAULT uuidv7(),
    common_name  text NOT NULL,
    latin_name   text,
    family       text,
    category     text CHECK (category IN (
                     'herb','vegetable','fruit','flower',
                     'houseplant','shrub','tree','succulent','other')),
    notes        text,
    image_url    text,                          -- e.g. Trefle photo URL
    trefle_id    integer,                        -- source id when imported from Trefle
    created_at   timestamptz NOT NULL DEFAULT now(),
    updated_at   timestamptz NOT NULL DEFAULT now()
);

-- Many-to-many: species <-> tags.
CREATE TABLE plant_species_tag (
    plant_species_id uuid NOT NULL REFERENCES plant_species(id) ON DELETE CASCADE,
    plant_tag_id     uuid NOT NULL REFERENCES plant_tag(id)     ON DELETE CASCADE,
    created_at       timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (plant_species_id, plant_tag_id)
);

-- ============================================================================
-- PLANT CARE PROFILE  (1:1 with species; Trefle-sourced, locally editable)
-- ============================================================================
CREATE TABLE plant_care_profile (
    id                        uuid PRIMARY KEY DEFAULT uuidv7(),
    plant_species_id          uuid NOT NULL UNIQUE
                                  REFERENCES plant_species(id) ON DELETE CASCADE,
    sun_requirement           text CHECK (sun_requirement IN (
                                  'full_sun','partial_sun','partial_shade','shade','unknown')),
    water_requirement         text CHECK (water_requirement IN (
                                  'low','medium','high','unknown')),
    soil_moisture_preference  text CHECK (soil_moisture_preference IN (
                                  'dry','slightly_dry','moderate','moist','wet','unknown')),
    soil_type                 text,             -- preference text (distinct from container.soil_mix)
    ph_min                    double precision CHECK (ph_min BETWEEN 0 AND 14),
    ph_max                    double precision CHECK (ph_max BETWEEN 0 AND 14),
    temperature_min_c         double precision,
    temperature_max_c         double precision,
    frost_tolerant            boolean,
    growth_rate               text CHECK (growth_rate IN ('slow','medium','fast','unknown')),
    mature_height_cm          integer CHECK (mature_height_cm >= 0),
    mature_spread_cm          integer CHECK (mature_spread_cm >= 0),
    spacing_cm                integer CHECK (spacing_cm >= 0),
    fertilizing_notes         text,
    pruning_notes             text,
    harvest_notes             text,
    care_notes                text,
    source_name               text,
    source_url                text,
    source_confidence         text,
    created_at                timestamptz NOT NULL DEFAULT now(),
    updated_at                timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ph_range_ordered CHECK (
        ph_min IS NULL OR ph_max IS NULL OR ph_min <= ph_max),
    CONSTRAINT temp_range_ordered CHECK (
        temperature_min_c IS NULL OR temperature_max_c IS NULL
        OR temperature_min_c <= temperature_max_c)
);

-- ============================================================================
-- DEVICE  (ESP32 controller / sensor node) — unchanged; stage 2+
-- ============================================================================
CREATE TABLE device (
    id               uuid PRIMARY KEY DEFAULT uuidv7(),
    name             text NOT NULL,
    device_uid       text NOT NULL UNIQUE,
    device_type      text,
    firmware_version text,
    status           text NOT NULL DEFAULT 'offline'
                         CHECK (status IN ('unknown','online','offline','error','maintenance')),
    last_seen_at     timestamptz,
    ip_address       inet,
    mac_address      macaddr,
    mqtt_username    text UNIQUE,
    location_notes   text,
    is_active        boolean NOT NULL DEFAULT true,
    created_at       timestamptz NOT NULL DEFAULT now(),
    updated_at       timestamptz NOT NULL DEFAULT now()
);

-- ============================================================================
-- WATERING ZONE
-- ============================================================================
CREATE TABLE watering_zone (
    id          uuid PRIMARY KEY DEFAULT uuidv7(),
    garden_id   uuid NOT NULL REFERENCES garden(id) ON DELETE CASCADE,
    device_id   uuid REFERENCES device(id) ON DELETE SET NULL,
    name        text NOT NULL,
    description text,
    zone_number integer,
    target_moisture_min_percent   double precision CHECK (target_moisture_min_percent BETWEEN 0 AND 100),
    target_moisture_max_percent   double precision CHECK (target_moisture_max_percent BETWEEN 0 AND 100),
    max_watering_duration_seconds integer CHECK (max_watering_duration_seconds > 0),
    max_daily_watering_seconds    integer CHECK (max_daily_watering_seconds >= 0),
    cooldown_seconds              integer CHECK (cooldown_seconds >= 0),
    auto_watering_enabled boolean NOT NULL DEFAULT false,
    is_active             boolean NOT NULL DEFAULT true,
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT moisture_range_ordered CHECK (
        target_moisture_min_percent IS NULL OR target_moisture_max_percent IS NULL
        OR target_moisture_min_percent <= target_moisture_max_percent),
    CONSTRAINT zone_number_unique_per_garden UNIQUE (garden_id, zone_number)
);

-- ============================================================================
-- CONTAINER  (soil_type is now a FK to soil_mix)
-- ============================================================================
CREATE TABLE container (
    id               uuid PRIMARY KEY DEFAULT uuidv7(),
    garden_id        uuid NOT NULL REFERENCES garden(id) ON DELETE CASCADE,
    location_id      uuid REFERENCES location(id) ON DELETE SET NULL,
    watering_zone_id uuid REFERENCES watering_zone(id) ON DELETE SET NULL,
    soil_mix_id      uuid REFERENCES soil_mix(id) ON DELETE SET NULL,
    name             text NOT NULL,
    container_type   text CHECK (container_type IN (
                         'pot','balcony_box','raised_bed','greenhouse_bed',
                         'outdoor_bed','indoor_pot','hydroponic_container','other')),
    material         text,
    volume_liters    double precision CHECK (volume_liters >= 0),
    length_cm        double precision CHECK (length_cm >= 0),
    width_cm         double precision CHECK (width_cm  >= 0),
    height_cm        double precision CHECK (height_cm >= 0),
    has_drainage     boolean,
    notes            text,
    created_at       timestamptz NOT NULL DEFAULT now(),
    updated_at       timestamptz NOT NULL DEFAULT now()
);

-- ============================================================================
-- PLANT INSTANCE
-- ============================================================================
CREATE TABLE plant_instance (
    id                     uuid PRIMARY KEY DEFAULT uuidv7(),
    garden_id              uuid NOT NULL REFERENCES garden(id) ON DELETE CASCADE,
    plant_species_id       uuid NOT NULL REFERENCES plant_species(id) ON DELETE RESTRICT,
    container_id           uuid REFERENCES container(id) ON DELETE SET NULL,
    name                   text,
    status                 text NOT NULL DEFAULT 'planned'
                               CHECK (status IN (
                                   'planned','seeded','germinating','growing','flowering',
                                   'fruiting','harvested','dormant','dead','removed')),
    planted_at             date,
    germinated_at          date,
    transplanted_at        date,
    expected_harvest_start date,
    expected_harvest_end   date,
    quantity               integer NOT NULL DEFAULT 1 CHECK (quantity >= 0),
    health_status          text NOT NULL DEFAULT 'unknown'
                               CHECK (health_status IN (
                                   'unknown','excellent','good','stressed','sick','dying','dead')),
    notes                  text,
    created_at             timestamptz NOT NULL DEFAULT now(),
    updated_at             timestamptz NOT NULL DEFAULT now()
);

-- ============================================================================
-- SENSOR / READING / ACTUATOR / EVENT — unchanged; stage 2+
-- ============================================================================
CREATE TABLE sensor (
    id                  uuid PRIMARY KEY DEFAULT uuidv7(),
    device_id           uuid NOT NULL REFERENCES device(id) ON DELETE CASCADE,
    watering_zone_id    uuid REFERENCES watering_zone(id) ON DELETE SET NULL,
    name                text NOT NULL,
    sensor_uid          text UNIQUE,
    sensor_type         text NOT NULL CHECK (sensor_type IN (
                            'soil_moisture','light_lux','air_temperature','air_humidity',
                            'soil_temperature','water_flow','water_level','battery_voltage',
                            'valve_state','pump_state','leak_detected')),
    unit                text,
    gpio_pin            integer,
    i2c_address         text,
    calibration_min_raw double precision,
    calibration_max_raw double precision,
    calibration_dry_raw double precision,
    calibration_wet_raw double precision,
    last_value          double precision,
    last_seen_at        timestamptz,
    is_active           boolean NOT NULL DEFAULT true,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE sensor_reading (
    id               uuid PRIMARY KEY DEFAULT uuidv7(),
    sensor_id        uuid NOT NULL REFERENCES sensor(id) ON DELETE CASCADE,
    device_id        uuid REFERENCES device(id) ON DELETE SET NULL,
    watering_zone_id uuid REFERENCES watering_zone(id) ON DELETE SET NULL,
    "timestamp"      timestamptz NOT NULL DEFAULT now(),
    value            double precision,
    raw_value        double precision,
    unit             text,
    quality          text NOT NULL DEFAULT 'good'
                         CHECK (quality IN ('good','estimated','invalid','out_of_range','sensor_error')),
    metadata_json    jsonb,
    created_at       timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE actuator (
    id                  uuid PRIMARY KEY DEFAULT uuidv7(),
    device_id           uuid NOT NULL REFERENCES device(id) ON DELETE CASCADE,
    watering_zone_id    uuid REFERENCES watering_zone(id) ON DELETE SET NULL,
    name                text NOT NULL,
    actuator_type       text NOT NULL CHECK (actuator_type IN (
                            'valve','pump','relay','mosfet','motorized_ball_valve')),
    gpio_pin            integer,
    normally_closed     boolean NOT NULL DEFAULT true,
    max_runtime_seconds integer CHECK (max_runtime_seconds > 0),
    status              text NOT NULL DEFAULT 'unknown'
                            CHECK (status IN ('unknown','on','off','error','disabled')),
    last_activated_at   timestamptz,
    is_active           boolean NOT NULL DEFAULT true,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE watering_event (
    id                         uuid PRIMARY KEY DEFAULT uuidv7(),
    watering_zone_id           uuid NOT NULL REFERENCES watering_zone(id) ON DELETE CASCADE,
    device_id                  uuid REFERENCES device(id) ON DELETE SET NULL,
    trigger_type               text NOT NULL CHECK (trigger_type IN (
                                   'manual','automatic','schedule','device_failsafe','test')),
    status                     text NOT NULL CHECK (status IN (
                                   'requested','accepted','rejected','running',
                                   'completed','failed','cancelled','skipped')),
    requested_duration_seconds integer CHECK (requested_duration_seconds >= 0),
    actual_duration_seconds    integer CHECK (actual_duration_seconds >= 0),
    estimated_liters           double precision CHECK (estimated_liters >= 0),
    flow_pulses                integer CHECK (flow_pulses >= 0),
    started_at                 timestamptz,
    ended_at                   timestamptz,
    reason                     text,
    error_message              text,
    command_id                 text UNIQUE,
    created_by                 text,
    created_at                 timestamptz NOT NULL DEFAULT now()
);

-- ============================================================================
-- updated_at triggers
-- ============================================================================
CREATE TRIGGER trg_app_user_updated_at                BEFORE UPDATE ON app_user                FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_instance_setting_updated_at        BEFORE UPDATE ON instance_setting        FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_notification_preference_updated_at  BEFORE UPDATE ON notification_preference  FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_invite_updated_at                  BEFORE UPDATE ON invite                  FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_soil_mix_updated_at                BEFORE UPDATE ON soil_mix                FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_plant_tag_updated_at               BEFORE UPDATE ON plant_tag               FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_garden_updated_at                  BEFORE UPDATE ON garden                  FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_location_updated_at                BEFORE UPDATE ON location                FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_plant_species_updated_at           BEFORE UPDATE ON plant_species           FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_plant_care_profile_updated_at      BEFORE UPDATE ON plant_care_profile      FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_device_updated_at                  BEFORE UPDATE ON device                  FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_watering_zone_updated_at           BEFORE UPDATE ON watering_zone           FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_container_updated_at               BEFORE UPDATE ON container               FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_plant_instance_updated_at          BEFORE UPDATE ON plant_instance          FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_sensor_updated_at                  BEFORE UPDATE ON sensor                  FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_actuator_updated_at                BEFORE UPDATE ON actuator                FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ============================================================================
-- Indexes
-- ============================================================================
CREATE INDEX idx_invite_invited_by         ON invite(invited_by);
CREATE INDEX idx_invite_status             ON invite(status);

CREATE INDEX idx_location_garden            ON location(garden_id);

CREATE INDEX idx_plant_species_tag_tag      ON plant_species_tag(plant_tag_id);

CREATE INDEX idx_container_garden           ON container(garden_id);
CREATE INDEX idx_container_location         ON container(location_id);
CREATE INDEX idx_container_zone             ON container(watering_zone_id);
CREATE INDEX idx_container_soil_mix         ON container(soil_mix_id);

CREATE INDEX idx_plant_instance_species     ON plant_instance(plant_species_id);
CREATE INDEX idx_plant_instance_container   ON plant_instance(container_id);
CREATE INDEX idx_plant_instance_status      ON plant_instance(status);

CREATE INDEX idx_watering_zone_garden       ON watering_zone(garden_id);
CREATE INDEX idx_watering_zone_device       ON watering_zone(device_id);

CREATE INDEX idx_sensor_device              ON sensor(device_id);
CREATE INDEX idx_sensor_zone                ON sensor(watering_zone_id);

CREATE INDEX idx_actuator_device            ON actuator(device_id);
CREATE INDEX idx_actuator_zone              ON actuator(watering_zone_id);

CREATE INDEX idx_sensor_reading_sensor_ts   ON sensor_reading(sensor_id,        "timestamp" DESC);
CREATE INDEX idx_sensor_reading_zone_ts     ON sensor_reading(watering_zone_id, "timestamp" DESC);
CREATE INDEX idx_sensor_reading_device_ts   ON sensor_reading(device_id,        "timestamp" DESC);

CREATE INDEX idx_watering_event_zone_started ON watering_event(watering_zone_id, started_at DESC);
CREATE INDEX idx_watering_event_device       ON watering_event(device_id);

-- ---------------------------------------------------------------------
-- Migrations (Alembic). This file is version 0001 and stays as it is:
-- later schema changes go in backend/migrations/versions, which the
-- backend applies when it starts.
-- ---------------------------------------------------------------------
CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL CONSTRAINT alembic_version_pkc PRIMARY KEY
);
INSERT INTO alembic_version VALUES ('0001');
