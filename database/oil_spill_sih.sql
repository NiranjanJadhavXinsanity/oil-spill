-- ============================================================
-- SeaSpill Sentinel - SIH 2026 prototype
-- MySQL schema for oil_spill_sih
--
-- This is the single source of truth for the database and the
-- canonical import file. Import it through:
--
--   XAMPP -> phpMyAdmin -> Import -> database/oil_spill_sih.sql
--
-- or via the CLI:
--
--   mysql -u root -p < database/oil_spill_sih.sql
--
-- Scope of this schema (prototype):
--   * stores METADATA / processed results only (no images, no raw
--     AIS files, no model weights - those live in data/ and models/)
--   * users               dashboard login accounts (hashed passwords)
--   * satellite_images      metadata of processed satellite imagery
--   * oil_spills            U-Net detection results
--   * vessels               static AIS vessel registry
--   * vessel_positions      relevant AIS position records
--   * correlations          spatial-temporal candidate correlation
--   * reports               per-user generated report history
--
-- Terminology note (SIH): the correlations table only ranks
-- "candidate vessels" / "potential candidates" for further
-- investigation. It does NOT declare a vessel responsible for a
-- spill.
-- ============================================================

CREATE DATABASE IF NOT EXISTS `oil_spill_sih`
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE `oil_spill_sih`;

-- ------------------------------------------------------------
-- satellite_images - metadata of satellite images (NOT the files)
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS satellite_images (
    id INT AUTO_INCREMENT PRIMARY KEY,
    image_name VARCHAR(255) NOT NULL,
    sentinel_id VARCHAR(64) NULL,
    capture_time DATETIME NULL,
    latitude DECIMAL(10, 6) NULL,
    longitude DECIMAL(10, 6) NULL,
    image_path VARCHAR(512) NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_sat_capture_time (capture_time),
    INDEX idx_sat_location (latitude, longitude),
    INDEX idx_sat_sentinel_id (sentinel_id)
);

-- ------------------------------------------------------------
-- oil_spills - results produced by the U-Net detection system
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS oil_spills (
    id INT AUTO_INCREMENT PRIMARY KEY,
    spill_code VARCHAR(32) UNIQUE NOT NULL,
    satellite_image_id INT NULL,
    detection_time DATETIME NULL,
    latitude DECIMAL(10, 6) NOT NULL,
    longitude DECIMAL(10, 6) NOT NULL,
    spill_area DECIMAL(10, 3) NULL,
    confidence DECIMAL(4, 3) NULL,
    spill_polygon LONGTEXT NULL,
    status VARCHAR(32) DEFAULT 'under_review',
    source VARCHAR(32) DEFAULT 'demo',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_oil_spills_satellite
        FOREIGN KEY (satellite_image_id) REFERENCES satellite_images(id)
        ON DELETE SET NULL,
    INDEX idx_spill_detection_time (detection_time),
    INDEX idx_spill_location (latitude, longitude),
    INDEX idx_spill_satellite_image (satellite_image_id),
    INDEX idx_spill_status (status)
);

-- ------------------------------------------------------------
-- vessels - static vessel registry obtained from AIS data
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS vessels (
    id INT AUTO_INCREMENT PRIMARY KEY,
    mmsi VARCHAR(32) NOT NULL,
    vessel_name VARCHAR(128) NULL,
    vessel_type VARCHAR(64) NULL,
    imo_number VARCHAR(32) NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_vessels_mmsi (mmsi),
    INDEX idx_vessels_imo_number (imo_number)
);

-- ------------------------------------------------------------
-- vessel_positions - AIS position records used for correlation
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS vessel_positions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    vessel_id INT NOT NULL,
    timestamp DATETIME NOT NULL,
    latitude DECIMAL(10, 6) NOT NULL,
    longitude DECIMAL(10, 6) NOT NULL,
    speed DECIMAL(6, 2) NULL,
    course DECIMAL(6, 2) NULL,
    heading DECIMAL(6, 2) NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_vessel_positions_vessel
        FOREIGN KEY (vessel_id) REFERENCES vessels(id)
        ON DELETE CASCADE,
    INDEX idx_pos_vessel_time (vessel_id, timestamp),
    INDEX idx_pos_timestamp (timestamp),
    INDEX idx_pos_location (latitude, longitude),
    UNIQUE KEY uq_pos_vessel_timestamp (vessel_id, timestamp)
);

-- ------------------------------------------------------------
-- reports - per-user report history (files stored under reports/generated)
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS reports (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    report_name VARCHAR(255) NOT NULL,
    report_type VARCHAR(64) NOT NULL,
    file_path VARCHAR(512) NULL,
    generated_at DATETIME NULL,
    last_downloaded_at DATETIME NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_reports_user
        FOREIGN KEY (user_id) REFERENCES users(id)
        ON DELETE CASCADE,
    INDEX idx_reports_user (user_id),
    INDEX idx_reports_generated (generated_at)
);

-- ------------------------------------------------------------
-- correlations - candidate vessels for investigation, ranked by
-- correlation score (spatial, temporal, trajectory, behaviour).
-- NOT a statement of responsibility.
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS correlations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    oil_spill_id INT NOT NULL,
    vessel_id INT NOT NULL,
    distance_score DECIMAL(4, 3) NULL,
    time_score DECIMAL(4, 3) NULL,
    trajectory_score DECIMAL(4, 3) NULL,
    behavior_score DECIMAL(4, 3) NULL,
    correlation_score DECIMAL(4, 3) NULL,
    anomaly_score DECIMAL(4, 3) NULL,
    candidate_status VARCHAR(32) DEFAULT 'potential_candidate',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_correlations_spill
        FOREIGN KEY (oil_spill_id) REFERENCES oil_spills(id)
        ON DELETE CASCADE,
    CONSTRAINT fk_correlations_vessel
        FOREIGN KEY (vessel_id) REFERENCES vessels(id)
        ON DELETE CASCADE,
    UNIQUE KEY uq_corr_spill_vessel (oil_spill_id, vessel_id),
    INDEX idx_corr_score (correlation_score),
    INDEX idx_corr_status (candidate_status),
    INDEX idx_corr_created_at (created_at)
);

-- ------------------------------------------------------------
-- users - dashboard accounts (sign-up / login)
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(128) NOT NULL,
    email VARCHAR(255) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    auth_token VARCHAR(64) NULL,
    token_created_at DATETIME NULL,
    role VARCHAR(32) DEFAULT 'analyst',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_users_email (email),
    INDEX idx_users_auth_token (auth_token),
    INDEX idx_users_email (email)
);