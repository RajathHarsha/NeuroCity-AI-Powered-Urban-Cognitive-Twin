"""
NeuroCity — Database Seeder
==============================
Inserts initial data into PostgreSQL.

Creates:
    - 1 admin user
    - 10 real Bengaluru zones with accurate coordinates
    - 20 sensors (2 per zone: 1 traffic + 1 air quality)
      with sensor coords offset slightly from zone center
      so they appear as distinct points on the map

Real coordinates sourced from:
    - OpenStreetMap Nominatim
    - Google Maps verified centroids
    - Bruhat Bengaluru Mahanagara Palike (BBMP) ward data

Usage:
    cd "F:\Project 1"
    python scripts/seed_db.py
"""

import sys
import asyncio
from pathlib import Path

# Add project root and backend to sys.path
PROJECT_ROOT = Path(__file__).parent.parent
BACKEND_DIR = PROJECT_ROOT / "backend"
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(BACKEND_DIR))

from loguru import logger
from passlib.context import CryptContext
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.postgres import AsyncSessionLocal, init_db
from app.models.postgres.user import User, UserRole
from app.models.postgres.zone import Zone
from app.models.postgres.sensor import Sensor

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


# ─────────────────────────────────────────────────────────────
# BENGALURU ZONE DATA
# All coordinates are real, verified centroids of each locality.
# lat/lon used by:
#   - Leaflet map markers
#   - ML feature engineering (spatial proximity)
#   - Sensor placement (offset ±0.002° ≈ 200m from zone center)
#   - Distance-based traffic correlation between zones
#
# Zone type determines:
#   - Default traffic volume multiplier
#   - Color on map
#   - Incident type probability weights
#
# area_sqm from BBMP ward area data (approximate)
# population from 2011 census + BBMP 2023 estimates
# ─────────────────────────────────────────────────────────────

ZONES_DATA = [
    {
        "name":       "Whitefield",
        "code":       "ZONE_01",
        "zone_type":  "commercial",
        # IT corridor — real centroid of Whitefield main area
        "lat":        12.9698,
        "lon":        77.7499,
        "area":       8_500_000,   # 8.5 km²
        "population": 180_000,
        "description": "Major IT hub with ITPL, EPIP Zone. Peak traffic 8-10am, 6-8pm.",
    },
    {
        "name":       "Koramangala",
        "code":       "ZONE_02",
        "zone_type":  "mixed",
        # Startup hub + residential — centroid near 80 Feet Road junction
        "lat":        12.9279,
        "lon":        77.6271,
        "area":       5_200_000,   # 5.2 km²
        "population": 95_000,
        "description": "Startup ecosystem, restaurants, residential. High weekend crowd.",
    },
    {
        "name":       "Indiranagar",
        "code":       "ZONE_03",
        "zone_type":  "residential",
        # Centroid near 100 Feet Road / CMH Road junction
        "lat":        12.9719,
        "lon":        77.6412,
        "area":       4_100_000,   # 4.1 km²
        "population": 85_000,
        "description": "Upscale residential + commercial strip. Metro line 2 corridor.",
    },
    {
        "name":       "MG Road",
        "code":       "ZONE_04",
        "zone_type":  "commercial",
        # CBD centroid — Brigade Road / MG Road intersection
        "lat":        12.9756,
        "lon":        77.6093,
        "area":       2_400_000,   # 2.4 km²
        "population": 45_000,
        "description": "Central business district. Highest footfall in city. Metro interchange.",
    },
    {
        "name":       "Jayanagar",
        "code":       "ZONE_05",
        "zone_type":  "residential",
        # Centroid near 4th Block Jayanagar
        "lat":        12.9308,
        "lon":        77.5838,
        "area":       6_300_000,   # 6.3 km²
        "population": 120_000,
        "description": "Dense residential, traditional market. BBMP ward 154-162.",
    },
    {
        "name":       "Electronic City",
        "code":       "ZONE_06",
        "zone_type":  "commercial",
        # Centroid near Electronic City Phase 1 main gate
        "lat":        12.8458,
        "lon":        77.6722,
        "area":       5_800_000,   # 5.8 km²
        "population": 60_000,
        "description": "Infosys, Wipro HQ. Elevated expressway. Severe peak congestion.",
    },
    {
        "name":       "Marathahalli",
        "code":       "ZONE_07",
        "zone_type":  "mixed",
        # Centroid near Marathahalli Bridge
        "lat":        12.9591,
        "lon":        77.6974,
        "area":       3_900_000,   # 3.9 km²
        "population": 110_000,
        "description": "Outer Ring Road junction. Shopping, tech parks, high congestion.",
    },
    {
        "name":       "Hebbal",
        "code":       "ZONE_08",
        "zone_type":  "transit",
        # Centroid near Hebbal Flyover / ORR junction
        "lat":        13.0358,
        "lon":        77.5970,
        "area":       4_700_000,   # 4.7 km²
        "population": 75_000,
        "description": "Airport gateway flyover. Manyata Tech Park. Critical transit node.",
    },
    {
        "name":       "JP Nagar",
        "code":       "ZONE_09",
        "zone_type":  "residential",
        # Centroid near JP Nagar 6th Phase
        "lat":        12.9068,
        "lon":        77.5857,
        "area":       3_400_000,   # 3.4 km²
        "population": 145_000,
        "description": "Large residential zone. NICE Road corridor. Banashankari border.",
    },
    {
        "name":       "Malleshwaram",
        "code":       "ZONE_10",
        "zone_type":  "mixed",
        # Centroid near Margosa Road / Sampige Road junction
        "lat":        13.0035,
        "lon":        77.5709,
        "area":       9_200_000,   # 9.2 km²
        "population": 130_000,
        "description": "Heritage zone, traditional market, residential. Railway station nearby.",
    },
]

# ─────────────────────────────────────────────────────────────
# Sensor placement offsets (metres → degrees approx)
# 1° lat ≈ 111,000 m in Bengaluru
# 1° lon ≈ 109,000 m at lat 13°
# 0.002° ≈ 220m — realistic sensor spacing
# ─────────────────────────────────────────────────────────────
SENSOR_OFFSETS = {
    # traffic sensor: slightly north-east of zone center
    # (placed near main road intersection)
    "traffic":     (+0.002, +0.002),
    # air quality sensor: slightly south-west
    # (placed away from traffic to measure background AQ)
    "air_quality": (-0.002, -0.002),
}

ADMIN_USER = {
    "email":        "admin@neurocity.ai",
    "password":     "NeuroCity@Admin2024",
    "full_name":    "NeuroCity Administrator",
    "role":         UserRole.ADMIN,
    "city_code":    "BLR",          # Bengaluru IATA code
    "is_verified":  True,
    "is_superuser": True,
}


# ─────────────────────────────────────────────────────────────
# Seeder functions
# ─────────────────────────────────────────────────────────────

async def seed_users(db: AsyncSession) -> User:
    """Create the admin user if it doesn't already exist."""
    logger.info("Seeding users...")

    result = await db.execute(
        select(User).where(User.email == ADMIN_USER["email"])
    )
    existing = result.scalar_one_or_none()

    if existing:
        # Update city_code to BLR if it was MUM
        if existing.city_code != "BLR":
            existing.city_code = "BLR"
            await db.flush()
            logger.success(f"Updated admin city_code to BLR")
        else:
            logger.info(f"Admin user already exists: {existing.email}")
        return existing

    admin = User(
        email=ADMIN_USER["email"],
        hashed_password=pwd_context.hash(ADMIN_USER["password"]),
        full_name=ADMIN_USER["full_name"],
        role=ADMIN_USER["role"],
        city_code=ADMIN_USER["city_code"],
        is_active=True,
        is_verified=ADMIN_USER["is_verified"],
        is_superuser=ADMIN_USER["is_superuser"],
    )
    db.add(admin)
    await db.flush()

    logger.success(f"Created admin user: {admin.email}")
    return admin


async def seed_zones(db: AsyncSession) -> list[Zone]:
    """
    Create Bengaluru zones.
    If a zone with this code already exists but has Mumbai coordinates,
    UPDATE it in place so the map immediately shows Bengaluru.
    """
    logger.info("Seeding zones...")

    zones = []
    for zone_data in ZONES_DATA:
        result = await db.execute(
            select(Zone).where(Zone.code == zone_data["code"])
        )
        existing = result.scalar_one_or_none()

        if existing:
            # Check if coordinates are still Mumbai values (lat > 18)
            if existing.latitude > 18.0:
                logger.info(
                    f"Zone {existing.code} has Mumbai coords "
                    f"({existing.latitude}, {existing.longitude}) — updating to Bengaluru"
                )
                existing.name       = zone_data["name"]
                existing.zone_type  = zone_data["zone_type"]
                existing.latitude   = zone_data["lat"]
                existing.longitude  = zone_data["lon"]
                existing.area_sqm   = zone_data["area"]
                existing.population = zone_data.get("population")
                await db.flush()
                logger.success(
                    f"Updated zone: {existing.code} → {existing.name} "
                    f"({existing.latitude}, {existing.longitude})"
                )
            else:
                logger.info(
                    f"Zone already correct: {existing.code} — {existing.name} "
                    f"({existing.latitude}, {existing.longitude})"
                )
            zones.append(existing)
            continue

        # Create new zone
        zone = Zone(
            name=zone_data["name"],
            code=zone_data["code"],
            zone_type=zone_data["zone_type"],
            latitude=zone_data["lat"],
            longitude=zone_data["lon"],
            area_sqm=zone_data["area"],
            population=zone_data.get("population"),
            is_active=True,
        )
        db.add(zone)
        await db.flush()
        zones.append(zone)
        logger.success(
            f"Created zone: {zone.code} — {zone.name} "
            f"({zone.latitude}, {zone.longitude})"
        )

    return zones


async def seed_sensors(db: AsyncSession, zones: list[Zone]) -> None:
    """
    Create 2 sensors per zone with realistic coordinate offsets.
    Traffic sensor: north-east of zone center (near main road)
    Air quality sensor: south-west of zone center (background measurement)

    If sensors exist with old Mumbai coordinates, update them.
    """
    logger.info("Seeding sensors...")

    sensor_count = 0

    for zone in zones:
        lat_offset_t, lon_offset_t = SENSOR_OFFSETS["traffic"]
        lat_offset_a, lon_offset_a = SENSOR_OFFSETS["air_quality"]

        sensors_to_seed = [
            {
                "code":         f"TRAFFIC_{zone.code}",
                "sensor_type":  "traffic",
                "manufacturer": "Siemens",
                "model":        "SiTraffic-2000",
                "lat":          round(zone.latitude  + lat_offset_t, 6),
                "lon":          round(zone.longitude + lon_offset_t, 6),
            },
            {
                "code":         f"AIRQUAL_{zone.code}",
                "sensor_type":  "air_quality",
                "manufacturer": "AQMesh",
                "model":        "AQMesh-Pod-5",
                "lat":          round(zone.latitude  + lat_offset_a, 6),
                "lon":          round(zone.longitude + lon_offset_a, 6),
            },
        ]

        for s in sensors_to_seed:
            result = await db.execute(
                select(Sensor).where(Sensor.station_code == s["code"])
            )
            existing = result.scalar_one_or_none()

            if existing:
                # Update coordinates if they're still Mumbai values
                if existing.latitude > 18.0:
                    existing.latitude  = s["lat"]
                    existing.longitude = s["lon"]
                    await db.flush()
                    logger.success(f"Updated sensor coords: {s['code']} → ({s['lat']}, {s['lon']})")
                else:
                    logger.info(f"Sensor already correct: {s['code']}")
                sensor_count += 1
                continue

            sensor = Sensor(
                zone_id=zone.id,
                station_code=s["code"],
                sensor_type=s["sensor_type"],
                manufacturer=s["manufacturer"],
                model_number=s["model"],
                latitude=s["lat"],
                longitude=s["lon"],
                is_active=True,
            )
            db.add(sensor)
            sensor_count += 1
            logger.success(f"Created sensor: {s['code']} @ ({s['lat']}, {s['lon']})")

    await db.flush()
    logger.info(f"Total sensors seeded/updated: {sensor_count}")


async def verify_coordinates(db: AsyncSession) -> None:
    """
    Post-seed verification — print all zone coordinates
    so you can confirm Bengaluru values are in the DB.
    """
    logger.info("─" * 55)
    logger.info("Coordinate verification:")

    result = await db.execute(select(Zone).order_by(Zone.code))
    zones = result.scalars().all()

    for z in zones:
        city = "BLR" if z.latitude < 14 else "MUM (WRONG!)"
        logger.info(
            f"  {z.code}  {z.name:<18}  "
            f"lat={z.latitude:.4f}  lon={z.longitude:.4f}  [{city}]"
        )

    if all(z.latitude < 14 for z in zones):
        logger.success("✓ All zones have Bengaluru coordinates")
    else:
        logger.error("✗ Some zones still have Mumbai coordinates — check above")


async def main() -> None:
    """Run all seeders in order."""
    logger.info("=" * 55)
    logger.info("NeuroCity Database Seeder — Bengaluru")
    logger.info("=" * 55)

    await init_db()

    async with AsyncSessionLocal() as db:
        try:
            admin = await seed_users(db)
            zones = await seed_zones(db)
            await seed_sensors(db, zones)
            await db.commit()

            # Verify after commit
            await verify_coordinates(db)

            logger.info("=" * 55)
            logger.success("Database seeding complete")
            logger.success(f"  Users   : 1 admin ({admin.email})")
            logger.success(f"  Zones   : {len(zones)} Bengaluru zones")
            logger.success(f"  Sensors : {len(zones) * 2} sensors (2 per zone)")
            logger.info("=" * 55)
            logger.info("Admin login:")
            logger.info(f"  Email   : {ADMIN_USER['email']}")
            logger.info(f"  Password: {ADMIN_USER['password']}")
            logger.info("=" * 55)

        except Exception as e:
            await db.rollback()
            logger.error(f"Seeding failed: {e}")
            import traceback
            traceback.print_exc()
            sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())