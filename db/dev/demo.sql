-- ============================================================================
-- WaterThingy — demo data, for DEVELOPMENT ONLY
--
-- Creates an admin with a publicly known password, a garden with plants, a fake
-- ESP32 and invented sensor readings. docker-compose-dev.yml loads it into a new install.
--
-- Loaded after all migrations, so keep it in line with the latest schema.
-- ============================================================================

BEGIN;

-- Never add the known password to an install that is already in use.
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM app_user) THEN
    RAISE EXCEPTION 'This database already has accounts, so the demo data was not loaded.';
  END IF;
END $$;

-- ----------------------------------------------------------------------------
-- A custom tag, next to the system ones
-- ----------------------------------------------------------------------------
INSERT INTO plant_tag (id, name, tag_group, color, is_system) VALUES
  ('16000000-0000-4000-8000-00000000000d', 'balcony_favourite',   'custom',    '#00897b', false);
INSERT INTO plant_species_tag (plant_species_id, plant_tag_id) VALUES
  ('0c000000-0000-4000-8000-000000000001', '16000000-0000-4000-8000-00000000000d'),
  ('0c000000-0000-4000-8000-000000000002', '16000000-0000-4000-8000-00000000000d');

-- ----------------------------------------------------------------------------
-- Users / access
--   DEV ONLY: password is bcrypt("changeme"). Change it (or recreate the admin
--   via the app) before any non-local deployment.
-- ----------------------------------------------------------------------------
INSERT INTO app_user (id, display_name, email, password_hash, role, is_active) VALUES
  ('17000000-0000-4000-8000-000000000001', 'Admin', 'admin@waterthingy.dev',
   '$2b$12$NLLuQZrLxBWZvIpx7e9pTuQCUWt1ERbWjR8RvNioliNi1hPXNYhPe', 'admin', true)
ON CONFLICT (id) DO NOTHING;

-- Notification preferences for the admin (column defaults apply)
INSERT INTO notification_preference (id, user_id) VALUES
  ('19000000-0000-4000-8000-000000000001', '17000000-0000-4000-8000-000000000001')
ON CONFLICT (id) DO NOTHING;

-- ----------------------------------------------------------------------------
-- Garden + locations
-- ----------------------------------------------------------------------------
INSERT INTO garden (id, name, description, latitude, longitude, timezone) VALUES
  ('0a000000-0000-4000-8000-000000000001', 'Balcony Garden',
   'South-facing apartment balcony plus a kitchen windowsill.',
   50.0755, 14.4378, 'Europe/Prague')
ON CONFLICT (id) DO NOTHING;

-- Grant the seeded admin access to the seeded garden (owner = full control).
INSERT INTO garden_member (garden_id, user_id, role) VALUES
  ('0a000000-0000-4000-8000-000000000001', '17000000-0000-4000-8000-000000000001', 'owner')
ON CONFLICT DO NOTHING;

-- One pending app invite so the frontend has data to render / test the accept flow.
INSERT INTO invite (id, email, role, token, status, invited_by, expires_at) VALUES
  ('18000000-0000-4000-8000-000000000001', 'gardener@example.com', 'user',
   'dev-invite-token-0001-replace-me', 'pending',
   '17000000-0000-4000-8000-000000000001', now() + interval '7 days')
ON CONFLICT (id) DO NOTHING;

-- ----------------------------------------------------------------------------
-- Soil mixes (per-garden; defined after garden so the FK resolves)
-- ----------------------------------------------------------------------------
INSERT INTO soil_mix (id, garden_id, name, description, category, brand, composition, drainage, water_retention, ph_min, ph_max, is_default, notes) VALUES
  ('15000000-0000-4000-8000-000000000001', '0a000000-0000-4000-8000-000000000001', 'Herb Potting Mix', 'General mix for culinary herbs.',
   'custom', NULL,
   '[{"name":"Peat-free compost","percent":70},{"name":"Perlite","percent":30}]'::jsonb,
   'high', 'medium', 6.0, 7.0, true,
   'Extra perlite keeps drainage sharp for mediterranean herbs — they hate wet feet. Mix fresh each growing season.'),
  ('15000000-0000-4000-8000-000000000002', '0a000000-0000-4000-8000-000000000001', 'Vegetable Mix', 'Premium potting compost',
   'amended', 'Biobizz All-Mix',
   '[{"name":"Premium potting compost","percent":70},{"name":"Coir","percent":20},{"name":"Vermiculite","percent":10}]'::jsonb,
   'medium', 'high', 6.0, 6.8, false, NULL),
  ('15000000-0000-4000-8000-000000000003', '0a000000-0000-4000-8000-000000000001', 'Universal Potting', 'General purpose compost',
   'store_bought', 'Westland General Purpose',
   '[{"name":"General purpose compost","percent":100}]'::jsonb,
   'medium', 'medium', 5.5, 6.5, false, NULL),
  ('15000000-0000-4000-8000-000000000004', '0a000000-0000-4000-8000-000000000001', 'Cactus & Succulent', 'Sandy grit compost',
   'store_bought', 'Westland Cacti & Succulent',
   '[{"name":"Sandy grit compost","percent":100}]'::jsonb,
   'very_high', 'low', 6.0, 7.0, false, NULL)
ON CONFLICT (id) DO NOTHING;

INSERT INTO location (id, garden_id, name, description, location_type, sun_exposure, notes) VALUES
  ('0b000000-0000-4000-8000-000000000001', '0a000000-0000-4000-8000-000000000001',
   'South Balcony', 'Main outdoor growing area', 'balcony', 'full_sun', 'Direct sun ~10:00–18:00'),
  ('0b000000-0000-4000-8000-000000000002', '0a000000-0000-4000-8000-000000000001',
   'Kitchen Windowsill', 'Indoor herbs and houseplants', 'indoor_windowsill', 'partial_sun', NULL)
ON CONFLICT (id) DO NOTHING;

-- ----------------------------------------------------------------------------
-- Device, zones, containers, instances
-- ----------------------------------------------------------------------------
INSERT INTO device
  (id, name, device_uid, device_type, firmware_version, status, last_seen_at,
   ip_address, mac_address, mqtt_username, location_notes, is_active) VALUES
  ('0e000000-0000-4000-8000-000000000001', 'Balcony Node 1', 'esp32-balcony-01', 'esp32', '0.1.0',
   'online', now() - interval '2 minutes', '192.168.1.50', 'de:ad:be:ef:00:01', 'balcony-node-1',
   'Mounted in the weatherproof box under the railing.', true)
ON CONFLICT (id) DO NOTHING;

INSERT INTO watering_zone
  (id, garden_id, device_id, name, description, zone_number,
   target_moisture_min_percent, target_moisture_max_percent,
   max_watering_duration_seconds, max_daily_watering_seconds, cooldown_seconds,
   auto_watering_enabled, is_active) VALUES
  ('0f000000-0000-4000-8000-000000000001', '0a000000-0000-4000-8000-000000000001',
   '0e000000-0000-4000-8000-000000000001', 'Herb Box', 'Basil and rosemary balcony box', 1,
   30, 55, 60, 300, 21600, true, true),
  ('0f000000-0000-4000-8000-000000000002', '0a000000-0000-4000-8000-000000000001',
   '0e000000-0000-4000-8000-000000000001', 'Veg Planter', 'Tomato and strawberries', 2,
   35, 60, 90, 600, 21600, true, true)
ON CONFLICT (id) DO NOTHING;

INSERT INTO container
  (id, garden_id, location_id, watering_zone_id, soil_mix_id, name, container_type, material,
   volume_liters, length_cm, width_cm, height_cm, has_drainage, notes) VALUES
  ('10000000-0000-4000-8000-000000000001', '0a000000-0000-4000-8000-000000000001',
   '0b000000-0000-4000-8000-000000000001', '0f000000-0000-4000-8000-000000000001',
   '15000000-0000-4000-8000-000000000001', 'Herb Box', 'balcony_box', 'plastic', 12, 60, 18, 16, true, NULL),
  ('10000000-0000-4000-8000-000000000002', '0a000000-0000-4000-8000-000000000001',
   '0b000000-0000-4000-8000-000000000001', '0f000000-0000-4000-8000-000000000002',
   '15000000-0000-4000-8000-000000000002', 'Tomato Pot', 'pot', 'terracotta', 15, NULL, NULL, 30, true, NULL),
  ('10000000-0000-4000-8000-000000000003', '0a000000-0000-4000-8000-000000000001',
   '0b000000-0000-4000-8000-000000000001', '0f000000-0000-4000-8000-000000000002',
   '15000000-0000-4000-8000-000000000003', 'Strawberry Trough', 'balcony_box', 'plastic', 10, 60, 18, 16, true, NULL),
  ('10000000-0000-4000-8000-000000000004', '0a000000-0000-4000-8000-000000000001',
   '0b000000-0000-4000-8000-000000000002', NULL,
   '15000000-0000-4000-8000-000000000004', 'Windowsill Pot', 'indoor_pot', 'ceramic', 2, NULL, NULL, 14, true, 'Watered by hand.')
ON CONFLICT (id) DO NOTHING;

INSERT INTO plant_instance
  (id, garden_id, plant_species_id, container_id, name, status, planted_at, germinated_at,
   expected_harvest_start, expected_harvest_end, quantity, health_status, notes) VALUES
  ('11000000-0000-4000-8000-000000000001', '0a000000-0000-4000-8000-000000000001', '0c000000-0000-4000-8000-000000000001',
   '10000000-0000-4000-8000-000000000001', 'Basil', 'growing',
   current_date - 40, current_date - 34, current_date - 10, current_date + 60, 3, 'good',
   'Pinching the tips weekly to keep it bushy — already had one good harvest for pesto.'),
  ('11000000-0000-4000-8000-000000000002', '0a000000-0000-4000-8000-000000000001', '0c000000-0000-4000-8000-000000000003',
   '10000000-0000-4000-8000-000000000001', 'Rosemary', 'growing',
   current_date - 200, NULL, NULL, NULL, 1, 'excellent', 'Overwintered on the balcony; shrugged off the frost.'),
  ('11000000-0000-4000-8000-000000000003', '0a000000-0000-4000-8000-000000000001', '0c000000-0000-4000-8000-000000000002',
   '10000000-0000-4000-8000-000000000002', 'Cherry Tomato', 'flowering',
   current_date - 55, current_date - 48, current_date + 14, current_date + 75, 1, 'good',
   'First trusses are setting. Side-shoots pinched out; needs a second support cane soon.'),
  ('11000000-0000-4000-8000-000000000004', '0a000000-0000-4000-8000-000000000001', '0c000000-0000-4000-8000-000000000004',
   '10000000-0000-4000-8000-000000000003', 'Strawberries', 'fruiting',
   current_date - 90, NULL, current_date - 5, current_date + 30, 4, 'good',
   'Netted against the birds. Runners trimmed back to push energy into the fruit.'),
  ('11000000-0000-4000-8000-000000000005', '0a000000-0000-4000-8000-000000000001', '0c000000-0000-4000-8000-000000000005',
   '10000000-0000-4000-8000-000000000004', 'Pothos', 'growing',
   current_date - 365, NULL, NULL, NULL, 1, 'good',
   'Happy in the low-light corner. Let the top few cm dry out before watering.')
ON CONFLICT (id) DO NOTHING;

-- ----------------------------------------------------------------------------
-- Sensors / actuators / events (stage 2+, kept for dashboard data)
-- ----------------------------------------------------------------------------
INSERT INTO sensor
  (id, device_id, watering_zone_id, name, sensor_uid, sensor_type, unit, gpio_pin, i2c_address,
   calibration_dry_raw, calibration_wet_raw, is_active) VALUES
  ('12000000-0000-4000-8000-000000000001', '0e000000-0000-4000-8000-000000000001',
   '0f000000-0000-4000-8000-000000000001', 'Herb Box Soil', 'soil-1', 'soil_moisture', '%', 34, NULL, 2800, 1200, true),
  ('12000000-0000-4000-8000-000000000002', '0e000000-0000-4000-8000-000000000001',
   '0f000000-0000-4000-8000-000000000002', 'Veg Planter Soil', 'soil-2', 'soil_moisture', '%', 35, NULL, 2800, 1200, true),
  ('12000000-0000-4000-8000-000000000003', '0e000000-0000-4000-8000-000000000001',
   NULL, 'Air Temperature', 'air-temp-1', 'air_temperature', '°C', NULL, '0x44', NULL, NULL, true),
  ('12000000-0000-4000-8000-000000000004', '0e000000-0000-4000-8000-000000000001',
   NULL, 'Air Humidity', 'air-hum-1', 'air_humidity', '%', NULL, '0x44', NULL, NULL, true),
  ('12000000-0000-4000-8000-000000000005', '0e000000-0000-4000-8000-000000000001',
   NULL, 'Ambient Light', 'light-1', 'light_lux', 'lux', NULL, '0x23', NULL, NULL, true),
  ('12000000-0000-4000-8000-000000000006', '0e000000-0000-4000-8000-000000000001',
   NULL, 'Tank Water Level', 'tank-1', 'water_level', '%', 36, NULL, NULL, NULL, true)
ON CONFLICT (id) DO NOTHING;

INSERT INTO actuator
  (id, device_id, watering_zone_id, name, actuator_type, gpio_pin, normally_closed,
   max_runtime_seconds, status, last_activated_at, is_active) VALUES
  ('13000000-0000-4000-8000-000000000001', '0e000000-0000-4000-8000-000000000001',
   '0f000000-0000-4000-8000-000000000001', 'Zone 1 Valve', 'valve', 26, true, 120, 'on',  now() - interval '20 seconds', true),
  ('13000000-0000-4000-8000-000000000002', '0e000000-0000-4000-8000-000000000001',
   '0f000000-0000-4000-8000-000000000002', 'Zone 2 Valve', 'valve', 27, true, 120, 'off', now() - interval '5 hours', true),
  ('13000000-0000-4000-8000-000000000003', '0e000000-0000-4000-8000-000000000001',
   NULL, 'Supply Pump', 'pump', 25, true, 180, 'off', now() - interval '5 hours', true)
ON CONFLICT (id) DO NOTHING;

INSERT INTO watering_event
  (id, watering_zone_id, device_id, trigger_type, status, requested_duration_seconds,
   actual_duration_seconds, estimated_liters, flow_pulses, started_at, ended_at, reason,
   command_id, created_by) VALUES
  ('14000000-0000-4000-8000-000000000001', '0f000000-0000-4000-8000-000000000001',
   '0e000000-0000-4000-8000-000000000001', 'automatic', 'completed', 45, 45, 0.9, 410,
   now() - interval '2 days' + interval '6 hours',
   now() - interval '2 days' + interval '6 hours' + interval '45 seconds',
   'Soil moisture 28% below 30% threshold', 'cmd-0001', 'automation'),
  ('14000000-0000-4000-8000-000000000002', '0f000000-0000-4000-8000-000000000002',
   '0e000000-0000-4000-8000-000000000001', 'manual', 'completed', 60, 60, 1.4, 640,
   now() - interval '1 day' + interval '19 hours',
   now() - interval '1 day' + interval '19 hours' + interval '60 seconds',
   'Manual top-up before a hot day', 'cmd-0002', 'admin'),
  ('14000000-0000-4000-8000-000000000003', '0f000000-0000-4000-8000-000000000001',
   '0e000000-0000-4000-8000-000000000001', 'automatic', 'skipped', 45, NULL, NULL, NULL,
   now() - interval '1 day' + interval '6 hours', NULL,
   'Rain forecast 4.2 mm within next 8 h', 'cmd-0003', 'automation'),
  ('14000000-0000-4000-8000-000000000004', '0f000000-0000-4000-8000-000000000002',
   '0e000000-0000-4000-8000-000000000001', 'automatic', 'completed', 60, 58, 1.3, 600,
   now() - interval '5 hours', now() - interval '5 hours' + interval '58 seconds',
   'Soil moisture 33% below 35% threshold', 'cmd-0004', 'automation'),
  ('14000000-0000-4000-8000-000000000005', '0f000000-0000-4000-8000-000000000001',
   '0e000000-0000-4000-8000-000000000001', 'automatic', 'running', 45, NULL, NULL, NULL,
   now() - interval '20 seconds', NULL,
   'Soil moisture 29% below 30% threshold', 'cmd-0005', 'automation')
ON CONFLICT (id) DO NOTHING;

-- ============================================================================
-- Sensor readings — ~3 days of synthetic history (diurnal curves + noise)
-- ============================================================================
INSERT INTO sensor_reading (sensor_id, device_id, watering_zone_id, "timestamp", value, raw_value, unit, quality)
SELECT '12000000-0000-4000-8000-000000000001', '0e000000-0000-4000-8000-000000000001',
       '0f000000-0000-4000-8000-000000000001', ts,
       v, round(2800 - (v / 100.0) * (2800 - 1200)), '%', 'good'
FROM (
  SELECT ts, least(58, greatest(28,
           44 + 7 * sin(((extract(hour from ts) + extract(minute from ts)/60.0) - 3) / 24.0 * 2 * pi())
              + (random() - 0.5) * 3)) AS v
  FROM generate_series(now() - interval '3 days', now(), interval '30 minutes') AS ts
) s;

INSERT INTO sensor_reading (sensor_id, device_id, watering_zone_id, "timestamp", value, raw_value, unit, quality)
SELECT '12000000-0000-4000-8000-000000000002', '0e000000-0000-4000-8000-000000000001',
       '0f000000-0000-4000-8000-000000000002', ts,
       v, round(2800 - (v / 100.0) * (2800 - 1200)), '%', 'good'
FROM (
  SELECT ts, least(60, greatest(32,
           48 + 6 * sin(((extract(hour from ts) + extract(minute from ts)/60.0) - 4) / 24.0 * 2 * pi())
              + (random() - 0.5) * 3)) AS v
  FROM generate_series(now() - interval '3 days', now(), interval '30 minutes') AS ts
) s;

INSERT INTO sensor_reading (sensor_id, device_id, "timestamp", value, unit, quality)
SELECT '12000000-0000-4000-8000-000000000003', '0e000000-0000-4000-8000-000000000001', ts,
       round((17 + 6 * sin(((extract(hour from ts) + extract(minute from ts)/60.0) - 9) / 24.0 * 2 * pi())
              + (random() - 0.5) * 1.5)::numeric, 1), '°C', 'good'
FROM generate_series(now() - interval '3 days', now(), interval '30 minutes') AS ts;

INSERT INTO sensor_reading (sensor_id, device_id, "timestamp", value, unit, quality)
SELECT '12000000-0000-4000-8000-000000000004', '0e000000-0000-4000-8000-000000000001', ts,
       least(95, greatest(30,
         round((62 - 16 * sin(((extract(hour from ts) + extract(minute from ts)/60.0) - 9) / 24.0 * 2 * pi())
                + (random() - 0.5) * 4)::numeric, 1))), '%', 'good'
FROM generate_series(now() - interval '3 days', now(), interval '30 minutes') AS ts;

INSERT INTO sensor_reading (sensor_id, device_id, "timestamp", value, unit, quality)
SELECT '12000000-0000-4000-8000-000000000005', '0e000000-0000-4000-8000-000000000001', ts,
       greatest(0, round((58000 * sin(pi() * ((extract(hour from ts) + extract(minute from ts)/60.0) - 5) / 14.0))::numeric)),
       'lux', 'good'
FROM generate_series(now() - interval '3 days', now(), interval '30 minutes') AS ts;

INSERT INTO sensor_reading (sensor_id, device_id, "timestamp", value, unit, quality)
SELECT '12000000-0000-4000-8000-000000000006', '0e000000-0000-4000-8000-000000000001', ts,
       round((62 + 23 * (extract(epoch from (now() - ts)) / 259200.0) + (random() - 0.5))::numeric, 1),
       '%', 'good'
FROM generate_series(now() - interval '3 days', now(), interval '3 hours') AS ts;

UPDATE sensor s
SET last_value = r.value, last_seen_at = r.ts
FROM (
  SELECT DISTINCT ON (sensor_id) sensor_id, value, "timestamp" AS ts
  FROM sensor_reading ORDER BY sensor_id, "timestamp" DESC
) r
WHERE r.sensor_id = s.id;

COMMIT;
