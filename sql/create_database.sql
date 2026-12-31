-- ============================================================================
-- CarePoint Healthcare Operations & Patient Journey Intelligence Platform
-- Member 2: MySQL Data Warehouse Engineer (Charan)
-- File: sql/create_database.sql
-- Purpose: Create the central CarePoint_Healthcare_DB MySQL 8.0+ database
-- ============================================================================

CREATE DATABASE IF NOT EXISTS CarePoint_Healthcare_DB
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE CarePoint_Healthcare_DB;

-- Enforce strict SQL mode for data integrity during warehouse loads
SET SESSION sql_mode = 'STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION';
