CREATE TABLE IF NOT EXISTS users (
 id TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL,
 gender TEXT NOT NULL CHECK(gender IN ('male','female')), birth_date DATE NOT NULL,
 disclaimer_accepted_at TIMESTAMP NOT NULL, created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS user_biometrics (
 id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 weight_kg REAL NOT NULL CHECK(weight_kg BETWEEN 25 AND 300),
 height_cm REAL NOT NULL CHECK(height_cm BETWEEN 100 AND 250), activity_level TEXT NOT NULL,
 goal_type TEXT NOT NULL, macro_mode TEXT NOT NULL, target_weight_kg REAL CHECK(target_weight_kg BETWEEN 25 AND 300), recorded_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS daily_targets (
 id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 biometric_id TEXT NOT NULL UNIQUE REFERENCES user_biometrics(id), effective_date DATE NOT NULL,
 revision INTEGER NOT NULL, is_active INTEGER NOT NULL CHECK(is_active IN (0,1)),
 bmr_kcal REAL NOT NULL, tdee_kcal REAL NOT NULL, target_calories REAL NOT NULL,
 carbs_g REAL NOT NULL, protein_g REAL NOT NULL, fat_g REAL NOT NULL,
 bmr_formula_ref TEXT NOT NULL, macro_standard_ref TEXT NOT NULL, scientific_dois TEXT NOT NULL,
 age_calculated INTEGER NOT NULL, activity_multiplier REAL NOT NULL, UNIQUE(user_id,revision)
);
CREATE UNIQUE INDEX IF NOT EXISTS one_active_target ON daily_targets(user_id) WHERE is_active=1;
CREATE TABLE IF NOT EXISTS foods (
 id TEXT PRIMARY KEY, name TEXT NOT NULL, source TEXT NOT NULL, source_ref TEXT NOT NULL,
 created_by_user_id TEXT REFERENCES users(id) ON DELETE CASCADE,
 calories REAL NOT NULL CHECK(calories BETWEEN 0 AND 1000),
 carbs_g REAL NOT NULL CHECK(carbs_g BETWEEN 0 AND 100),
 protein_g REAL NOT NULL CHECK(protein_g BETWEEN 0 AND 100),
 fat_g REAL NOT NULL CHECK(fat_g BETWEEN 0 AND 100),
 fiber_g REAL CHECK(fiber_g BETWEEN 0 AND 100)
);
CREATE INDEX IF NOT EXISTS food_name ON foods(name);
CREATE TABLE IF NOT EXISTS user_hidden_foods (
 user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 food_id TEXT NOT NULL REFERENCES foods(id) ON DELETE CASCADE,
 hidden_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(user_id, food_id)
);
CREATE TABLE IF NOT EXISTS meal_logs (
 id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 logged_date DATE NOT NULL, meal_type TEXT NOT NULL CHECK(meal_type IN ('breakfast','lunch','dinner','snack')),
 input_method TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('draft','confirmed')),
 photo_key TEXT, ai_raw_response TEXT, model TEXT, total_calories REAL NOT NULL DEFAULT 0,
 created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS diary_day ON meal_logs(user_id,logged_date,status);
CREATE TABLE IF NOT EXISTS meal_log_items (
 id TEXT PRIMARY KEY, meal_log_id TEXT NOT NULL REFERENCES meal_logs(id) ON DELETE CASCADE,
 food_id TEXT REFERENCES foods(id) ON DELETE SET NULL, item_name TEXT NOT NULL, cooking_method TEXT NOT NULL,
 weight_g REAL NOT NULL CHECK(weight_g>0), calories REAL NOT NULL, carbs_g REAL NOT NULL,
 protein_g REAL NOT NULL, fat_g REAL NOT NULL, data_source_label TEXT NOT NULL,
 fiber_g REAL CHECK(fiber_g >= 0)
);
CREATE INDEX IF NOT EXISTS items_meal ON meal_log_items(meal_log_id);
CREATE TABLE IF NOT EXISTS sessions (
 id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 refresh_id TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS login_attempts (
 email TEXT NOT NULL,
 ip TEXT NOT NULL,
 failed_count INTEGER NOT NULL DEFAULT 0,
 locked_until TIMESTAMP,
 last_attempt_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(email, ip)
);
CREATE TABLE IF NOT EXISTS scan_usage (
 user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE, day DATE NOT NULL,
 attempts INTEGER NOT NULL, PRIMARY KEY(user_id,day)
);
CREATE TABLE IF NOT EXISTS intake_reminders (
 user_id TEXT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
 enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN (0,1)),
 at_time TEXT NOT NULL DEFAULT '20:00', dismissed_day DATE
);
CREATE TABLE IF NOT EXISTS water_logs (
 id TEXT PRIMARY KEY,
 user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 logged_date DATE NOT NULL,
 amount_ml INTEGER NOT NULL CHECK(amount_ml > 0 AND amount_ml <= 5000),
 created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS water_day ON water_logs(user_id, logged_date);
CREATE TABLE IF NOT EXISTS meal_templates (
 id TEXT PRIMARY KEY,
 user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 name TEXT NOT NULL,
 meal_type TEXT NOT NULL CHECK(meal_type IN ('breakfast','lunch','dinner','snack')),
 items_json TEXT NOT NULL,
 created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS templates_user ON meal_templates(user_id);
