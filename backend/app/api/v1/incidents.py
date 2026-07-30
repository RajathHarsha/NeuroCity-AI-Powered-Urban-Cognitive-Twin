BENGALURU_BBOX = "12.83,77.48,13.14,77.78"  # south,west,north,east

@router.get("/live")
async def get_live_incidents():
    """Live traffic incidents from TomTom for Bengaluru."""
    if not TOMTOM_KEY:
        return { "incidents": [], "source": "no_api_key" }

    url = (
        f"https://api.tomtom.com/traffic/services/4/incidentDetails"
        f"?key={TOMTOM_KEY}"
        f"&bbox={BENGALURU_BBOX}"
        f"&fields={{incidents{{type,geometry{{type,coordinates}},properties"
        f"{{id,iconCategory,magnitudeOfDelay,events{{description,code}},"
        f"startTime,endTime,from,to,length,delay,roadNumbers,aci}}}}}}"
        f"&language=en-GB&categoryFilter=0,1,2,3,4,5,6,7,8,9,10,11,14"
    )
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(url)
        r.raise_for_status()
        data = r.json()

    incidents = []
    for inc in data.get("incidents", []):
        props = inc.get("properties", {})
        coords = inc.get("geometry", {}).get("coordinates", [0, 0])
        events = props.get("events", [{}])
        incidents.append({
            "id": props.get("id"),
            "type": props.get("iconCategory"),
            "title": events[0].get("description", "Traffic incident") if events else "Traffic incident",
            "severity": props.get("magnitudeOfDelay", 1),
            "road": props.get("from", ""),
            "latitude": coords[1] if len(coords) > 1 else None,
            "longitude": coords[0] if coords else None,
            "start_time": props.get("startTime"),
            "source": "TomTom",
            "confidence": 70,  # TomTom = confirmed data
            "status": "confirmed",
        })

    return {
        "timestamp": datetime.utcnow().isoformat(),
        "incidents": incidents,
        "total": len(incidents),
        "source": "TomTom",
    }