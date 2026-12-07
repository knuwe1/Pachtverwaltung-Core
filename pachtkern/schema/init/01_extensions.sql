-- ============================================================================
-- 01_extensions.sql
-- Initialisiert PostGIS und benötigte PostgreSQL-Erweiterungen
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS btree_gist;

-- Fachschema für die kommunale Pachtverwaltung anlegen
CREATE SCHEMA IF NOT EXISTS pacht;

COMMENT ON SCHEMA pacht IS
'Kommunale Pachtvertrags-Fachschale: Verwaltet Pächter, Verträge, Teilflächen (EPSG:25832), ALKIS-Flurstücksverschneidungen und Fortführungs-Historie.';

