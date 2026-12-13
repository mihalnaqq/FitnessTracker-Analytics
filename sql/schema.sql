CREATE DATABASE IF NOT EXISTS fitness;

CREATE TABLE IF NOT EXISTS fitness.dim_users (
    user_id UInt32, name String, age UInt8, gender String, weight_kg UInt16, city String
) ENGINE = ReplacingMergeTree ORDER BY user_id;

CREATE TABLE IF NOT EXISTS fitness.dim_devices (
    device_id UInt32, device_name String, manufacturer String, device_type String, model String
) ENGINE = ReplacingMergeTree ORDER BY device_id;

CREATE TABLE IF NOT EXISTS fitness.dim_activities (
    activity_id UInt8, activity_name String, activity_category String
) ENGINE = ReplacingMergeTree ORDER BY activity_id;

CREATE TABLE IF NOT EXISTS fitness.fact_fitness (
    record_id UUID,
    timestamp DateTime('UTC'),
    user_id UInt32,
    device_id UInt32,
    activity_id UInt8,
    steps UInt16,
    heart_rate UInt16,
    calories Float64,
    distance_km Float64,
    duration_minutes UInt8,
    is_anomaly UInt8,
    CONSTRAINT slot CHECK toUnixTimestamp(timestamp) % 300 = 0,
    CONSTRAINT duration CHECK duration_minutes <= 5,
    CONSTRAINT valid_flag CHECK is_anomaly IN (0, 1)
) ENGINE = MergeTree
PARTITION BY toYYYYMM(timestamp)
ORDER BY (timestamp, user_id, device_id)
SETTINGS non_replicated_deduplication_window = 1000;

CREATE OR REPLACE VIEW fitness.v_fitness_enriched AS
SELECT f.record_id, f.timestamp, f.user_id AS user_id, f.device_id AS device_id,
       f.activity_id AS activity_id, f.steps, f.heart_rate, f.calories,
       f.distance_km, f.duration_minutes, f.is_anomaly,
       u.name AS user_name, u.age, u.gender, u.weight_kg, u.city,
       d.device_name, d.manufacturer, d.device_type, d.model,
       a.activity_name, a.activity_category
FROM fitness.fact_fitness AS f
INNER JOIN (SELECT * FROM fitness.dim_users FINAL) AS u ON u.user_id = f.user_id
INNER JOIN (SELECT * FROM fitness.dim_devices FINAL) AS d ON d.device_id = f.device_id
INNER JOIN (SELECT * FROM fitness.dim_activities FINAL) AS a ON a.activity_id = f.activity_id;

CREATE TABLE IF NOT EXISTS fitness.hourly_activity_agg (
    hour DateTime('UTC'),
    user_id UInt32,
    activity_id UInt8,
    step_sum UInt64,
    calories_sum Float64,
    distance_sum Float64,
    duration_sum UInt64,
    pulse_sum UInt64,
    reading_count UInt64,
    anomaly_count UInt64
) ENGINE = SummingMergeTree
ORDER BY (hour, user_id, activity_id);

CREATE MATERIALIZED VIEW IF NOT EXISTS fitness.mv_hourly_activity
TO fitness.hourly_activity_agg AS
SELECT toStartOfHour(timestamp) AS hour, user_id, activity_id,
       sum(steps) AS step_sum,
       sum(calories) AS calories_sum,
       sum(distance_km) AS distance_sum,
       sum(duration_minutes) AS duration_sum,
       sum(heart_rate) AS pulse_sum,
       count() AS reading_count,
       sum(is_anomaly) AS anomaly_count
FROM fitness.fact_fitness
GROUP BY hour, user_id, activity_id;

CREATE TABLE IF NOT EXISTS fitness.daily_user_agg (
    day Date,
    user_id UInt32,
    step_sum UInt64,
    calories_sum Float64,
    distance_sum Float64,
    duration_sum UInt64,
    pulse_sum UInt64,
    reading_count UInt64,
    anomaly_count UInt64
) ENGINE = SummingMergeTree
ORDER BY (day, user_id);

CREATE MATERIALIZED VIEW IF NOT EXISTS fitness.mv_daily_user
TO fitness.daily_user_agg AS
SELECT toDate(timestamp) AS day, user_id,
       sum(steps) AS step_sum,
       sum(calories) AS calories_sum,
       sum(distance_km) AS distance_sum,
       sum(duration_minutes) AS duration_sum,
       sum(heart_rate) AS pulse_sum,
       count() AS reading_count,
       sum(is_anomaly) AS anomaly_count
FROM fitness.fact_fitness
GROUP BY day, user_id;
