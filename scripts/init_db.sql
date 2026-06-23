-- Create mlflow database alongside the main one
CREATE DATABASE mlflow;
GRANT ALL PRIVILEGES ON DATABASE mlflow TO neurocity_user;

-- Enable PostGIS on main db
\c neurocity;
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- Enable PostGIS on mlflow db
\c mlflow;