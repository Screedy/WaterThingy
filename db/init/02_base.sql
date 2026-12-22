-- ============================================================================
-- WaterThingy — starting data for every new install
--
-- Loads after 01_schema.sql on first init of an empty volume. Reference data only:
-- no accounts, gardens or devices. The first admin is created on the /setup page.
-- Demo data for development is in db/dev/demo.sql.
-- ============================================================================

BEGIN;

-- ----------------------------------------------------------------------------
-- Plant tags (system tags)
-- ----------------------------------------------------------------------------
INSERT INTO plant_tag (id, name, tag_group, color, is_system) VALUES
  ('16000000-0000-4000-8000-000000000001', 'edible',              'use',       '#4caf50', true),
  ('16000000-0000-4000-8000-000000000002', 'annual',              'lifecycle', '#ff9800', true),
  ('16000000-0000-4000-8000-000000000003', 'biennial',            'lifecycle', '#ff9800', true),
  ('16000000-0000-4000-8000-000000000004', 'perennial',           'lifecycle', '#ff9800', true),
  ('16000000-0000-4000-8000-000000000005', 'evergreen',           'habit',     '#2e7d32', true),
  ('16000000-0000-4000-8000-000000000006', 'deciduous',           'habit',     '#8d6e63', true),
  ('16000000-0000-4000-8000-000000000007', 'drought_tolerant',    'tolerance', '#9c6f19', true),
  ('16000000-0000-4000-8000-000000000008', 'frost_tolerant',      'tolerance', '#4fc3f7', true),
  ('16000000-0000-4000-8000-000000000009', 'low_light',           'tolerance', '#607d8b', true),
  ('16000000-0000-4000-8000-00000000000a', 'fragrant',            'trait',     '#ab47bc', true),
  ('16000000-0000-4000-8000-00000000000b', 'pollinator_friendly', 'trait',     '#fdd835', true),
  ('16000000-0000-4000-8000-00000000000c', 'toxic_to_pets',       'trait',     '#e53935', true)
ON CONFLICT (id) DO NOTHING;

-- ----------------------------------------------------------------------------
-- Instance settings (single row)
-- ----------------------------------------------------------------------------
INSERT INTO instance_setting (id, server_name) VALUES (true, 'home-server-01')
ON CONFLICT (id) DO NOTHING;

-- ----------------------------------------------------------------------------
-- Plant species
-- ----------------------------------------------------------------------------
INSERT INTO plant_species (id, common_name, latin_name, family, category, notes) VALUES
  ('0c000000-0000-4000-8000-000000000001', 'Basil',         'Ocimum basilicum',     'Lamiaceae',  'herb',       'Warm-season culinary herb; pinch to keep bushy.'),
  ('0c000000-0000-4000-8000-000000000002', 'Cherry Tomato', 'Solanum lycopersicum', 'Solanaceae', 'vegetable',  'Compact cherry cultivar; needs staking.'),
  ('0c000000-0000-4000-8000-000000000003', 'Rosemary',      'Salvia rosmarinus',    'Lamiaceae',  'herb',       'Woody Mediterranean perennial; let soil dry between waterings.'),
  ('0c000000-0000-4000-8000-000000000004', 'Strawberry',    'Fragaria × ananassa',  'Rosaceae',   'fruit',      'Everbearing; remove runners to focus fruiting.'),
  ('0c000000-0000-4000-8000-000000000005', 'Golden Pothos', 'Epipremnum aureum',    'Araceae',    'houseplant', 'Trailing low-light houseplant; toxic to pets.')
ON CONFLICT (id) DO NOTHING;

-- Species <-> tags
INSERT INTO plant_species_tag (plant_species_id, plant_tag_id) VALUES
  -- Basil: edible, annual, fragrant
  ('0c000000-0000-4000-8000-000000000001', '16000000-0000-4000-8000-000000000001'),
  ('0c000000-0000-4000-8000-000000000001', '16000000-0000-4000-8000-000000000002'),
  ('0c000000-0000-4000-8000-000000000001', '16000000-0000-4000-8000-00000000000a'),
  -- Cherry Tomato: edible, annual
  ('0c000000-0000-4000-8000-000000000002', '16000000-0000-4000-8000-000000000001'),
  ('0c000000-0000-4000-8000-000000000002', '16000000-0000-4000-8000-000000000002'),
  -- Rosemary: edible, perennial, evergreen, drought_tolerant, frost_tolerant, fragrant, pollinator_friendly
  ('0c000000-0000-4000-8000-000000000003', '16000000-0000-4000-8000-000000000001'),
  ('0c000000-0000-4000-8000-000000000003', '16000000-0000-4000-8000-000000000004'),
  ('0c000000-0000-4000-8000-000000000003', '16000000-0000-4000-8000-000000000005'),
  ('0c000000-0000-4000-8000-000000000003', '16000000-0000-4000-8000-000000000007'),
  ('0c000000-0000-4000-8000-000000000003', '16000000-0000-4000-8000-000000000008'),
  ('0c000000-0000-4000-8000-000000000003', '16000000-0000-4000-8000-00000000000a'),
  ('0c000000-0000-4000-8000-000000000003', '16000000-0000-4000-8000-00000000000b'),
  -- Strawberry: edible, perennial, frost_tolerant
  ('0c000000-0000-4000-8000-000000000004', '16000000-0000-4000-8000-000000000001'),
  ('0c000000-0000-4000-8000-000000000004', '16000000-0000-4000-8000-000000000004'),
  ('0c000000-0000-4000-8000-000000000004', '16000000-0000-4000-8000-000000000008'),
  -- Pothos: evergreen, low_light, toxic_to_pets
  ('0c000000-0000-4000-8000-000000000005', '16000000-0000-4000-8000-000000000005'),
  ('0c000000-0000-4000-8000-000000000005', '16000000-0000-4000-8000-000000000009'),
  ('0c000000-0000-4000-8000-000000000005', '16000000-0000-4000-8000-00000000000c')
ON CONFLICT (plant_species_id, plant_tag_id) DO NOTHING;

-- ----------------------------------------------------------------------------
-- Care profiles
-- ----------------------------------------------------------------------------
INSERT INTO plant_care_profile
  (id, plant_species_id, sun_requirement, water_requirement, soil_moisture_preference, soil_type,
   ph_min, ph_max, temperature_min_c, temperature_max_c, frost_tolerant, growth_rate,
   mature_height_cm, mature_spread_cm, spacing_cm, fertilizing_notes, pruning_notes, harvest_notes,
   care_notes, source_name, source_confidence) VALUES
  ('0d000000-0000-4000-8000-000000000001', '0c000000-0000-4000-8000-000000000001',
   'full_sun', 'medium', 'moderate', 'rich, well-drained', 6.0, 7.5, 15, 30, false, 'fast',
   45, 30, 20, 'Light feed every 2–3 weeks.', 'Pinch tops; remove flower spikes.',
   'Pick leaves from the top regularly.', 'Protect below ~10°C.', 'Trefle', 'high'),

  ('0d000000-0000-4000-8000-000000000002', '0c000000-0000-4000-8000-000000000002',
   'full_sun', 'high', 'moderate', 'rich, well-drained loam', 6.0, 6.8, 15, 30, false, 'fast',
   150, 50, 45, 'Feed weekly once fruiting (high potassium).', 'Remove side shoots on cordon types.',
   'Pick when fully coloured.', 'Stake well; water consistently to avoid splitting.', 'Trefle', 'medium'),

  ('0d000000-0000-4000-8000-000000000003', '0c000000-0000-4000-8000-000000000003',
   'full_sun', 'low', 'slightly_dry', 'sandy, free-draining', 6.0, 7.5, -5, 35, true, 'slow',
   100, 80, 60, 'Minimal; avoid rich soil.', 'Trim lightly after flowering.',
   'Snip sprigs year-round.', 'Let soil dry between waterings.', 'Trefle', 'medium'),

  ('0d000000-0000-4000-8000-000000000004', '0c000000-0000-4000-8000-000000000004',
   'full_sun', 'medium', 'moderate', 'rich, well-drained', 5.5, 6.8, -10, 30, true, 'medium',
   25, 35, 30, 'Balanced feed in spring; high potassium when fruiting.', 'Remove runners to focus fruiting.',
   'Pick when fully red.', 'Mulch to keep fruit off the soil.', 'Trefle', 'medium'),

  ('0d000000-0000-4000-8000-000000000005', '0c000000-0000-4000-8000-000000000005',
   'partial_shade', 'low', 'slightly_dry', 'general houseplant mix', 6.0, 7.0, 15, 30, false, 'medium',
   200, 30, NULL, 'Dilute feed monthly in the growing season.', 'Trim to shape; propagate cuttings.',
   NULL, 'Let the top 2–3 cm dry out; tolerates low light.', 'Trefle', 'high')
ON CONFLICT (id) DO NOTHING;

COMMIT;
