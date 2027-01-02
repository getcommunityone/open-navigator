"""
FastAPI application optimized for Databricks Apps deployment.
Serves React frontend and provides REST API for agent interactions.
"""
from typing import List, Dict, Any, Optional
from datetime import datetime
from pathlib import Path
from fastapi import FastAPI, HTTPException, Query, BackgroundTasks
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from api.static_cache import CachedStaticFiles
from pydantic import BaseModel, Field
from loguru import logger
import os

from agents.orchestrator import OrchestratorAgent
from ingestion.delta_lake import DeltaLakePipeline
from config import settings

from api.version import app_version

# Initialize FastAPI app
app = FastAPI(
    title="CommunityOne Navigator",
    description="AI-powered advocacy opportunity finder",
    version=app_version(),  # the release tag the deploy baked in, or "dev" (#3594)
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json"
)

# Add CORS middleware. Origins come from an explicit env-driven allowlist
# (api/origins.py), never "*": with allow_credentials=True, Starlette reflects
# the caller's Origin, so "*" would trust every site on the internet.
from api.origins import allowed_origins

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(allowed_origins()),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Compress responses (notably the large /data JSON marts — county_metrics is
# ~2.6MB; it compresses ~5-10x).
app.add_middleware(GZipMiddleware, minimum_size=1000)

# #4146: an admin-only data file is a 404 on every static path, even when an old copy is still on disk.
from api.admin_only_files import AdminOnlyFilesMiddleware

app.add_middleware(AdminOnlyFilesMiddleware)

# Initialize components
orchestrator = OrchestratorAgent()
pipeline = DeltaLakePipeline()

# Pydantic models
class WorkflowRequest(BaseModel):
    """Request to start a new analysis workflow."""
    targets: List[Dict[str, str]]
    topics: Optional[List[str]] = None

class OpportunityFilter(BaseModel):
    """Filter criteria for advocacy opportunities."""
    state: Optional[str] = None
    topic: Optional[str] = None
    urgency: Optional[str] = None
    min_confidence: Optional[float] = 0.7


# API Routes
@app.get("/api/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "timestamp": datetime.utcnow().isoformat(), "version": app_version()}


@app.get("/api/dashboard")
async def get_dashboard_stats():
    """Get dashboard statistics and recent opportunities."""
    try:
        # Query Delta Lake for stats
        stats = await pipeline.get_dashboard_stats()
        return stats
    except Exception as e:
        logger.error(f"Dashboard stats error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/opportunities")
async def get_opportunities(
    state: Optional[str] = Query(None),
    topic: Optional[str] = Query(None),
    urgency: Optional[str] = Query(None),
    limit: int = Query(100, le=1000)
):
    """Get advocacy opportunities with optional filters."""
    try:
        opportunities = await pipeline.query_opportunities(
            state=state,
            topic=topic,
            urgency=urgency,
            limit=limit
        )
        return {"opportunities": opportunities, "count": len(opportunities)}
    except Exception as e:
        logger.error(f"Query opportunities error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/documents")
async def get_documents(
    search: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(20, le=100)
):
    """Get analyzed documents with pagination."""
    try:
        offset = (page - 1) * limit
        documents = await pipeline.query_documents(
            search=search,
            limit=limit,
            offset=offset
        )
        total = await pipeline.count_documents(search=search)
        return {
            "documents": documents,
            "page": page,
            "limit": limit,
            "total": total,
            "total_pages": (total + limit - 1) // limit
        }
    except Exception as e:
        logger.error(f"Query documents error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/search/")
async def search_all(
    q: str = Query(..., min_length=1, description="Search query"),
    types: Optional[str] = Query("contacts,organizations,causes", description="Comma-separated types to search"),
    state: Optional[str] = Query(None, description="Filter by state code (e.g. MA, AL)"),
    limit: int = Query(10, ge=1, le=100),
    page: int = Query(1, ge=1),
    ntee_code: Optional[str] = Query(None, description="NTEE category code")
):
    """
    Unified search across contacts, organizations, causes, and jurisdictions.
    Returns results grouped by type with pagination.
    """
    try:
        offset = (page - 1) * limit
        search_types = [t.strip() for t in types.split(',') if t.strip()]
        
        # Initialize results structure
        results = {
            "contacts": [],
            "organizations": [],
            "causes": [],
            "meetings": [],
            "jurisdictions": []
        }
        
        # Search logic (placeholder - implement actual search)
        # For now, return mock results for demonstration
        if "contacts" in search_types:
            results["contacts"] = [
                {
                    "type": "contact",
                    "title": f"Sample Contact matching '{q}'",
                    "subtitle": "Government Official",
                    "description": "Contact information for local official",
                    "url": "/contact/1",
                    "score": 0.9,
                    "metadata": {"state": state or "MA"}
                }
            ]
        
        if "organizations" in search_types:
            results["organizations"] = [
                {
                    "type": "organization",
                    "title": f"Sample Organization matching '{q}'",
                    "subtitle": "Nonprofit Organization",
                    "description": "Community health organization",
                    "url": "/org/1",
                    "score": 0.85,
                    "metadata": {"state": state or "MA", "ntee": ntee_code}
                }
            ]
        
        if "causes" in search_types:
            results["causes"] = [
                {
                    "type": "cause",
                    "title": f"Sample Cause matching '{q}'",
                    "subtitle": "Health & Wellness",
                    "description": "Advocacy for community health",
                    "url": "/cause/1",
                    "score": 0.8,
                    "metadata": {}
                }
            ]
        
        # Calculate total results
        total_results = sum(len(v) for v in results.values())
        total_pages = max(1, (total_results + limit - 1) // limit)
        
        return {
            "query": q,
            "total_results": total_results,
            "results": results,
            "pagination": {
                "page": page,
                "limit": limit,
                "offset": offset,
                "total_pages": total_pages,
                "has_next": page < total_pages,
                "has_prev": page > 1
            },
            "filters": {
                "state": state,
                "ntee_code": ntee_code,
                "types": search_types
            }
        }
    except Exception as e:
        logger.error(f"Search error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/workflow/start")
async def start_workflow(request: WorkflowRequest, background_tasks: BackgroundTasks):
    """Start a new analysis workflow."""
    try:
        workflow_id = f"workflow_{datetime.utcnow().timestamp()}"
        
        # Start workflow in background
        background_tasks.add_task(
            orchestrator.execute_pipeline,
            workflow_id=workflow_id,
            targets=request.targets,
            topics=request.topics
        )
        
        return {
            "workflow_id": workflow_id,
            "status": "started",
            "message": "Workflow started successfully"
        }
    except Exception as e:
        logger.error(f"Workflow start error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/workflow/{workflow_id}/status")
async def get_workflow_status(workflow_id: str):
    """Get status of a running workflow."""
    try:
        status = await orchestrator.get_workflow_status(workflow_id)
        return status
    except Exception as e:
        logger.error(f"Workflow status error: {e}")
        raise HTTPException(status_code=404, detail="Workflow not found")


@app.post("/api/advocacy/email/{opportunity_id}")
async def generate_advocacy_email(opportunity_id: str):
    """Generate advocacy email for an opportunity."""
    try:
        opportunity = await pipeline.get_opportunity(opportunity_id)
        if not opportunity:
            raise HTTPException(status_code=404, detail="Opportunity not found")
        
        email_content = await orchestrator.generate_advocacy_email(opportunity)
        return {"content": email_content}
    except Exception as e:
        logger.error(f"Generate email error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/settings")
async def get_settings():
    """Get current system settings."""
    return {
        "target_states": settings.target_states or [],
        "policy_topics": settings.policy_topics,
        "min_confidence": 0.7,
        "email_notifications": False,
        "notification_email": ""
    }


@app.put("/api/settings")
async def update_settings(new_settings: Dict[str, Any]):
    """Update system settings."""
    try:
        # In production, this would update configuration in Unity Catalog
        logger.info(f"Settings update requested: {new_settings}")
        return {"message": "Settings updated successfully"}
    except Exception as e:
        logger.error(f"Settings update error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/agents/status")
async def get_agents_status():
    """Get status of all agents."""
    try:
        return {
            "agents": [
                {"name": "Scraper", "status": "active", "uptime": "24h"},
                {"name": "Classifier", "status": "active", "uptime": "24h"},
                {"name": "Sentiment Analyzer", "status": "active", "uptime": "24h"},
                {"name": "Advocacy Writer", "status": "active", "uptime": "24h"}
            ]
        }
    except Exception as e:
        logger.error(f"Agent status error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/nonprofits")
async def search_nonprofits(
    location: str = Query("Tuscaloosa, AL", description="City, State format"),
    keyword: Optional[str] = Query(None, description="Service keyword (e.g., 'dental', 'health')"),
    state: Optional[str] = Query(None, description="2-letter state code (e.g., 'AL')"),
    ntee_code: Optional[str] = Query(None, description="NTEE code (e.g., 'E' for health)"),
    source: Optional[str] = Query(None, description="Data source: 'propublica', 'everyorg', 'all'")
):
    """
    Search for nonprofits using free open data APIs.
    
    Integrates data from:
    - ProPublica Nonprofit Explorer (financial data, NTEE codes)
    - Every.org (mission statements, logos)
    - IRS TEOS (official tax-exempt status)
    
    Example: /api/nonprofits?location=Tuscaloosa,AL&keyword=dental&ntee_code=E
    """
    try:
        from scrapers.irs.nonprofit_discovery import NonprofitDiscovery
        
        discovery = NonprofitDiscovery()
        results = []
        
        # Parse location for state/city
        location_parts = location.split(',')
        city = location_parts[0].strip() if len(location_parts) > 0 else None
        state_from_location = location_parts[1].strip() if len(location_parts) > 1 else None
        state_code = state or state_from_location or "AL"
        
        # Determine which sources to query
        sources_to_query = ['propublica', 'everyorg'] if source == 'all' or not source else [source]
        
        # Query ProPublica
        if 'propublica' in sources_to_query:
            try:
                propublica_results = discovery.search_propublica(
                    state=state_code,
                    city=city,
                    ntee_code=ntee_code
                )
                results.extend(propublica_results)
                logger.info(f"ProPublica: Found {len(propublica_results)} organizations")
            except Exception as e:
                logger.warning(f"ProPublica search failed: {e}")
        
        # Query Every.org
        if 'everyorg' in sources_to_query:
            try:
                causes = []
                if keyword:
                    # Map keywords to causes
                    keyword_lower = keyword.lower()
                    if 'health' in keyword_lower or 'dental' in keyword_lower or 'medical' in keyword_lower:
                        causes.append('health')
                    if 'education' in keyword_lower or 'school' in keyword_lower:
                        causes.append('education')
                
                everyorg_results = discovery.search_everyorg(
                    location=location,
                    causes=causes if causes else None
                )
                results.extend(everyorg_results)
                logger.info(f"Every.org: Found {len(everyorg_results)} organizations")
            except Exception as e:
                logger.warning(f"Every.org search failed: {e}")
        
        # Filter by keyword if provided
        if keyword and results:
            keyword_lower = keyword.lower()
            filtered_results = []
            for org in results:
                # Search in name, description, mission, ntee_description
                searchable_text = ' '.join([
                    str(org.get('name', '')),
                    str(org.get('description', '')),
                    str(org.get('mission', '')),
                    str(org.get('ntee_description', ''))
                ]).lower()
                
                if keyword_lower in searchable_text:
                    filtered_results.append(org)
            
            results = filtered_results

        # #4409: say which results have a page here, where the record and the give button are.
        from api.routes.organizations import with_org_pages

        results = await with_org_pages(results)

        return {
            "location": location,
            "keyword": keyword,
            "state": state_code,
            "ntee_code": ntee_code,
            "count": len(results),
            "nonprofits": results,
            "data_sources": {
                "propublica": "https://projects.propublica.org/nonprofits/api",
                "everyorg": "https://www.every.org/nonprofit-api",
                "irs_teos": "https://www.irs.gov/charities-non-profits/tax-exempt-organization-search-bulk-data-downloads"
            }
        }
        
    except Exception as e:
        logger.error(f"Nonprofit search error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/nonprofits/compensation")
async def nonprofit_compensation(
    ein: Optional[str] = Query(None, description="Exact EIN — a single org's people"),
    state: Optional[str] = Query(None, description="2-letter state code or full name"),
    person: Optional[str] = Query(None, description="Case-insensitive person-name search"),
    min_comp: Optional[int] = Query(None, description="Minimum reportable comp from the org"),
    limit: int = Query(25, ge=1, le=200),
    offset: int = Query(0, ge=0),
    sort: str = Query("comp-desc", description="comp-desc | comp-asc | name-asc"),
):
    """
    Person-level executive/board compensation from the GivingTuesday 990 datamarts
    (Form 990 Part VII-A + Schedule J detail), joined to organization context.

    Examples:
      /api/nonprofits/compensation?ein=530196605            (one org's people)
      /api/nonprofits/compensation?state=NY&min_comp=500000 (top earners in NY)
      /api/nonprofits/compensation?person=smith&sort=comp-desc
    """
    from api.routes import search_postgres
    try:
        records = await search_postgres.get_nonprofit_compensation_pg(
            ein=ein, state=state, person=person, min_comp=min_comp,
            limit=limit, offset=offset, sort=sort,
        )
        return {"count": len(records), "results": records}
    except Exception as e:
        logger.error(f"Compensation endpoint error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/data/status")
async def get_data_status():
    """
    Get status of all reference data ingestions.
    
    Returns counts and last update times for:
    - Census jurisdictions
    - NCES school districts
    - Nonprofit organizations
    - Meeting datasets (MeetingBank, LocalView, etc.)

    Every count is a real warehouse value (see
    ``stats_neon.fetch_national_reference_counts``) or ``null`` when it can't be
    computed — never a hard-coded estimate (CLAUDE.md, "No Fabricated Data").
    """
    try:
        from api.routes.stats_neon import fetch_national_reference_counts

        counts = await fetch_national_reference_counts()
        last_updated = counts.get("last_updated")

        def _entry(path: str, count: Optional[int]) -> Dict[str, Any]:
            return {
                "path": path,
                "status": "available" if count is not None else "unavailable",
                "count": count,
                "last_updated": last_updated if count is not None else None,
            }

        aggregate = "public.jurisdiction_state_aggregate (national)"
        # Per-source meeting counts are not modeled in `public`; unavailable, not guessed.
        unavailable_meetings = {"status": "unavailable", "count": None}
        return {
            "census_jurisdictions": _entry(aggregate, counts["jurisdictions"]),
            "nces_school_districts": _entry(aggregate, counts["school_districts"]),
            "nonprofits": _entry(aggregate, counts["nonprofits"]),
            "meeting_datasets": {
                "meetingbank": dict(unavailable_meetings),
                "city_scrapers": dict(unavailable_meetings),
                "open_states": dict(unavailable_meetings),
            },
        }

    except Exception as e:
        logger.error(f"Data status error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/data/ingest/census")
async def ingest_census_data(background_tasks: BackgroundTasks):
    """
    Trigger Census Bureau jurisdiction data ingestion.
    
    Downloads and processes:
    - 3,144 counties
    - 19,500+ municipalities  
    - 36,000+ townships
    - 13,000+ school districts
    
    This is a long-running operation that runs in the background.
    """
    try:
        def run_census_ingestion():
            from scripts.discovery.census_ingestion import CensusGovernmentIngestion
            import asyncio
            
            logger.info("Starting Census data ingestion...")
            ingestor = CensusGovernmentIngestion()
            
            # Run async ingestion
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            result = loop.run_until_complete(ingestor.ingest_all_jurisdictions())
            loop.close()
            
            logger.success(f"Census ingestion complete: {result}")
        
        background_tasks.add_task(run_census_ingestion)
        
        return {
            "message": "Census data ingestion started",
            "status": "processing",
            "check_status": "/api/data/status"
        }
        
    except Exception as e:
        logger.error(f"Census ingestion error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/data/ingest/nces")
async def ingest_nces_data(background_tasks: BackgroundTasks):
    """
    Trigger NCES school district data ingestion.
    
    Downloads and processes 13,000+ school districts with:
    - District names and addresses
    - Contact information
    - NCES IDs
    - Enrollment data
    """
    try:
        def run_nces_ingestion():
            from scripts.discovery.nces_ingestion import NCESSchoolDistrictIngestion
            import asyncio
            
            logger.info("Starting NCES data ingestion...")
            ingestor = NCESSchoolDistrictIngestion()
            
            # Run async ingestion
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            result = loop.run_until_complete(ingestor.download_and_process())
            loop.close()
            
            logger.success(f"NCES ingestion complete: {result}")
        
        background_tasks.add_task(run_nces_ingestion)
        
        return {
            "message": "NCES data ingestion started",
            "status": "processing",
            "check_status": "/api/data/status"
        }
        
    except Exception as e:
        logger.error(f"NCES ingestion error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/data/ingest/nonprofits")
async def ingest_nonprofits(
    state: str = Query(..., description="2-letter state code"),
    ntee_codes: Optional[List[str]] = Query(None, description="NTEE codes to ingest"),
    background_tasks: BackgroundTasks = None
):
    """
    Trigger nonprofit data ingestion for a specific state.
    
    Bulk downloads nonprofit data from ProPublica API and caches locally.
    
    Example: POST /api/data/ingest/nonprofits?state=AL&ntee_codes=E&ntee_codes=E20
    """
    try:
        from scrapers.irs.nonprofit_discovery import NonprofitDiscovery
        
        discovery = NonprofitDiscovery()
        ntee_list = ntee_codes or ["E"]  # Default to health
        
        total_orgs = 0
        for ntee_code in ntee_list:
            orgs = discovery.search_propublica(state=state, ntee_code=ntee_code)
            total_orgs += len(orgs)
            logger.info(f"Cached {len(orgs)} nonprofits for {state}/{ntee_code}")
        
        return {
            "message": f"Nonprofit data ingestion complete for {state}",
            "state": state,
            "ntee_codes": ntee_list,
            "organizations_cached": total_orgs,
            "cache_location": "data/cache/nonprofits"
        }
        
    except Exception as e:
        logger.error(f"Nonprofit ingestion error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/jurisdictions")
async def get_jurisdictions(
    state: Optional[str] = Query(None, description="2-letter state code"),
    type: Optional[str] = Query(None, description="Type: county, municipality, township"),
    limit: int = Query(100, le=1000)
):
    """
    Query ingested Census jurisdiction data.
    
    Returns government entities with FIPS codes, coordinates, and population.
    """
    try:
        # This would query the Delta Lake census tables
        # For now, return sample data
        return {
            "message": "Query census jurisdiction data from Delta Lake",
            "filters": {"state": state, "type": type},
            "limit": limit,
            "note": "Requires Census data ingestion first (POST /api/data/ingest/census)",
            "example_data": [
                {
                    "name": "Tuscaloosa County",
                    "state": "AL",
                    "type": "county",
                    "fips": "01125",
                    "population": "209355"
                }
            ]
        }
        
    except Exception as e:
        logger.error(f"Jurisdiction query error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/school-districts")
async def get_school_districts(
    state: Optional[str] = Query(None, description="2-letter state code"),
    limit: int = Query(100, le=1000)
):
    """
    Query ingested NCES school district data.
    
    Returns school districts with contact information and enrollment.
    """
    try:
        # This would query the Delta Lake NCES tables
        return {
            "message": "Query NCES school district data from Delta Lake",
            "filters": {"state": state},
            "limit": limit,
            "note": "Requires NCES data ingestion first (POST /api/data/ingest/nces)",
            "example_data": [
                {
                    "name": "Tuscaloosa City Schools",
                    "state": "AL",
                    "nces_id": "0100123",
                    "phone": "(205) 759-3500",
                    "website": "https://www.tusc.k12.al.us/"
                }
            ]
        }
        
    except Exception as e:
        logger.error(f"School district query error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Batch job dashboard (caption/analyze pipelines)
from api.routes import batch_jobs as batch_jobs_routes

app.include_router(batch_jobs_routes.router, prefix="/api")

# Prod deployment jobs (database → Neon prod, web → HuggingFace)
from api.routes import deployments as deployments_routes

app.include_router(deployments_routes.router, prefix="/api")

# Data-center job claims by phase (#246): GET /api/data-centers/job-claims
from api.routes import data_centers as data_centers_routes
from api.routes import data_center_comments as data_center_comments_routes
from api.routes import data_center_drill as data_center_drill_routes

app.include_router(data_centers_routes.router, prefix="/api")
app.include_router(data_center_comments_routes.router, prefix="/api")
app.include_router(data_center_drill_routes.router, prefix="/api")
# Data center sites over time and recording coverage (#1348).
from api.routes import data_center_sites_timeline as data_center_sites_timeline_routes
from api.routes import recorded_coverage as recorded_coverage_routes
from api.routes import places as places_routes  # Your town pages (#4204)
from api.routes import editions as editions_routes  # weekly editions (#3514)

app.include_router(data_center_sites_timeline_routes.router, prefix="/api")
from api.routes import data_center_site_points as data_center_site_points_routes

app.include_router(data_center_site_points_routes.router, prefix="/api")
from api.routes import alpr_camera_points as alpr_camera_points_routes

app.include_router(alpr_camera_points_routes.router, prefix="/api")
from api.routes import health_center_points as health_center_points_routes

app.include_router(health_center_points_routes.router, prefix="/api")
# Fire, EMS and police stations on the Fire and EMS and Police staffing maps, grouped on the server (#4220).
from api.routes import public_safety_station_points as public_safety_station_points_routes

app.include_router(public_safety_station_points_routes.router, prefix="/api")
# Free medicine from patient assistance programs (#2945): the Access to health care story.
from api.routes import free_medicine as free_medicine_routes

app.include_router(free_medicine_routes.router, prefix="/api")
# Which body governs an address: city, town or county (#244)
from api.routes import governing_body as governing_body_routes

app.include_router(governing_body_routes.router, prefix="/api")
# State senate, state house and U.S. House district for a point; the point is used once and never kept (#4404)
from api.routes import legislative_districts as legislative_districts_routes

app.include_router(legislative_districts_routes.router, prefix="/api")
# What our records hold within a mile of a home; the address is used once and never kept (#4216)
from api.routes import near_home as near_home_routes

app.include_router(near_home_routes.router, prefix="/api")
from api.routes import places_tract as places_tract_routes

app.include_router(places_tract_routes.router, prefix="/api")
# Help near a place: shelters, food, health centers (#2289, for the help agent #2294)
from api.routes import homeless_resources as homeless_resources_routes
from api.routes import health_care_access as health_care_access_routes  # #2549

app.include_router(homeless_resources_routes.router, prefix="/api")
app.include_router(health_care_access_routes.router)
# The county a city is in (#1181): Search's "Include all of <County>".
from api.routes import county_of_city as county_of_city_routes

app.include_router(county_of_city_routes.router, prefix="/api")
# Health centers near a ZIP (#2375).
from api.routes import health_centers_nearby as health_centers_nearby_routes

app.include_router(health_centers_nearby_routes.router, prefix="/api")
# Deadly road crashes on the Traffic safety map (#4022).
from api.routes import deadly_crash_points as deadly_crash_points_routes

app.include_router(deadly_crash_points_routes.router, prefix="/api")

# Venues and parks on the Entertainment map, grouped on the server (#3978).
from api.routes import entertainment_locations as entertainment_locations_routes

app.include_router(entertainment_locations_routes.router, prefix="/api")
# One state's mapped places by county, beside the Maps pins (#5638).
from api.routes import places_map_counties as places_map_counties_routes

app.include_router(places_map_counties_routes.router, prefix="/api")
# Where to check an ER or clinic's wait or open appointments: links only, with the 911 notice (#2897).
from api.routes import care_links as care_links_routes

app.include_router(care_links_routes.router, prefix="/api")
# American Job Centers on the Jobs and workforce map (#2709)
from api.routes import job_resources as job_resources_routes

app.include_router(job_resources_routes.router, prefix="/api")
# One ordinance's text, status and amendments (CORE-1.1.3, #237)
from api.routes import ordinances as ordinances_routes

app.include_router(ordinances_routes.router, prefix="/api")
# SBA business help offices (SBDC, SCORE, Women's Business Centers) on the Jobs and workforce map (#2837)
from api.routes import business_help as business_help_routes

app.include_router(business_help_routes.router, prefix="/api")
# Job help near a place, from the American Job Centers (#2356, for find_help need=jobs)
from api.routes import jobs_near as jobs_near_routes

app.include_router(jobs_near_routes.router, prefix="/api")
# Where a state takes unemployment claims, on the jobs map (#3129)
from api.routes import jobs_unemployment as jobs_unemployment_routes

app.include_router(jobs_unemployment_routes.router, prefix="/api")
# Public comment per decision by stance, for diverging bars (#854)
from api.routes import decision_stance as decision_stance_routes

app.include_router(decision_stance_routes.router, prefix="/api")
# Ready-to-play decision clips for the Reels page (#5432).
from api.routes import my_block as my_block_routes
from api.routes import reels as reels_routes
from api.routes import reels_near as reels_near_routes

app.include_router(reels_routes.router, prefix="/api")
app.include_router(reels_near_routes.router, prefix="/api")
app.include_router(my_block_routes.router, prefix="/api")
# The Topic map of Reels: one meeting's clips by time, theme, place and official (#5525).
from api.routes import reel_map as reel_map_routes

app.include_router(reel_map_routes.router, prefix="/api")
# One clip by its id, after the other reels routes: it would read "overview" as an id (#5998).
app.include_router(reels_routes.clip_router, prefix="/api")
# Quotes for Home's "What people say at meetings" row (#5492).
from api.routes import meeting_quotes as meeting_quotes_routes

app.include_router(meeting_quotes_routes.router, prefix="/api")
# Open workforce grants for nonprofits on the Jobs and workforce story (#2835)
from api.routes import funding_grants as funding_grants_routes

app.include_router(funding_grants_routes.router, prefix="/api")
# How to use a public service (311, boat registration) where a person lives (#2357, help agent #2294)
from api.routes import public_services as public_services_routes

app.include_router(public_services_routes.router, prefix="/api")
# Resident-facing money programs, incentives, STR fees, and boat/gun licenses.
from api.routes import money_programs as money_programs_routes

app.include_router(money_programs_routes.router, prefix="/api")
app.include_router(recorded_coverage_routes.router, prefix="/api")
# Which release is running (#3594): GET /api/version.
from api.routes import version as version_routes

app.include_router(version_routes.router, prefix="/api")
app.include_router(places_routes.router, prefix="/api")  # #4204
app.include_router(editions_routes.router, prefix="/api")
# #4251: Our Town Weekly with only an email address (double opt-in); public, never cached (no-store).
from api.routes import newsletter as newsletter_routes

app.include_router(newsletter_routes.router, prefix="/api")
# Data-center job-application links (#248): public list + admin screen.
from api.routes import application_links as application_links_routes

app.include_router(application_links_routes.public_router, prefix="/api")
app.include_router(application_links_routes.admin_router, prefix="/api")
# Obituary partners (#3239): an admin creates a partner and gets its API key once.
from api.routes import obituary_partners as obituary_partners_routes

app.include_router(obituary_partners_routes.admin_router, prefix="/api")
app.include_router(obituary_partners_routes.partner_router, prefix="/api")
# Family obituary form and moderation queue (#3243).
from api.routes import obituaries as obituaries_routes

app.include_router(obituaries_routes.router, prefix="/api")
app.include_router(obituaries_routes.admin_router, prefix="/api")
# Meeting page routes (#3113): /api/meeting/{id}, /{video_id}/transcript, /by-video/{video_id}.
from api.routes import meetings as meetings_routes

app.include_router(meetings_routes.router, prefix="/api")
from api.routes import meeting_kind_reviews as meeting_kind_reviews_routes

app.include_router(meeting_kind_reviews_routes.admin_router, prefix="/api")
# #3077: what the checked Claude meeting reads found per county or state, for the home topic maps. Router prefix "/topics".
from api.routes import topic_question_readings as topic_question_readings_routes

app.include_router(topic_question_readings_routes.router, prefix="/api")
from api.routes import read_review as read_review_routes
app.include_router(read_review_routes.admin_router, prefix="/api")
# Google website lookup admin screen (#2766).
from api.routes import website_lookup as website_lookup_routes

app.include_router(website_lookup_routes.admin_router, prefix="/api")
# The "Save a page" queue on the same admin page (#2767).
from api.routes import save_page_queue as save_page_queue_routes

app.include_router(save_page_queue_routes.router, prefix="/api")
# Save public Facebook meetings one video at a time (#3473).
from api.routes import facebook_meetings as facebook_meetings_routes

app.include_router(facebook_meetings_routes.admin_router, prefix="/api")
# Data requests to publishers (#2579).
from api.routes import data_requests as data_requests_routes

app.include_router(data_requests_routes.router, prefix="/api")
# Official profile claims + pending edits (#1062). Router prefix is "/people".
from api.routes import person_claims as person_claims_routes

app.include_router(person_claims_routes.router, prefix="/api")
from api.routes import organization_claims as organization_claims_routes

app.include_router(organization_claims_routes.router, prefix="/api")
from api.routes import speaker_claims as speaker_claims_routes

app.include_router(speaker_claims_routes.router, prefix="/api")
# Legislative items and their type/subtype facets (#2893). Router prefix is "/legislation".
from api.routes import legislation as legislation_routes

app.include_router(legislation_routes.router, prefix="/api")

# Serve React frontend
static_dir = Path(__file__).parent / "static"
if static_dir.exists():
    # Mount static files (JS, CSS, images)
    app.mount("/assets", StaticFiles(directory=static_dir / "assets"), name="assets")

    # Public /data tree, served the same paths as Vite dev. Covers the ACS
    # map/scorecard marts (/data/census-map), the per-state ZCTA (ZIP) tiles
    # (/data/zctas — the lowest drilldown tier). Mounting only
    # /data/census-map left the others 404ing.
    web_app_public = Path(__file__).parent.parent / "web_app" / "public"
    data_dir = web_app_public / "data"
    if data_dir.is_dir():
        app.mount("/data", CachedStaticFiles(directory=data_dir), name="public_data")
    else:
        logger.warning(f"Public data bundle missing (expected {data_dir})")

    # Serve index.html for all non-API routes (SPA routing)
    @app.get("/{full_path:path}")
    async def serve_react_app(full_path: str):
        """Serve a real static file if one exists, else the React app (SPA routing).

        Top-level public assets (e.g. /pdf/*, /communityone_logo.svg,
        /robots.txt, /wikimedia/*) live in static_dir but are not under the
        mounted /assets or /data trees. Without this file check they fall through
        to index.html, so the browser loads the SPA into e.g. an <iframe
        src="/pdf/..."> and React Router renders the NotFound (404) page instead
        of the file. Vite's dev server serves these from public/ at the root, so
        the gap only shows in production.
        """
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found")

        # Serve a concrete static file when the path resolves to one inside
        # static_dir (path-traversal guarded via relative_to).
        if full_path:
            candidate = (static_dir / full_path).resolve()
            try:
                candidate.relative_to(static_dir.resolve())
            except ValueError:
                candidate = None
            if candidate is not None and candidate.is_file():
                return FileResponse(candidate)

        index_file = static_dir / "index.html"
        if index_file.exists():
            return FileResponse(index_file)
        else:
            raise HTTPException(status_code=404, detail="Frontend not built")


@app.on_event("startup")
async def startup_event():
    """Initialize system on startup."""
    logger.info("Starting CommunityOne Navigator application...")
    
    # Initialize Delta Lake if not exists
    try:
        await pipeline.initialize_tables()
        logger.info("Delta Lake tables initialized")
    except Exception as e:
        logger.warning(f"Delta Lake initialization skipped: {e}")
    
    logger.info("Application started successfully")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown."""
    logger.info("Shutting down application...")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "api.app:app",
        host="0.0.0.0",
        port=8001,
        reload=True
    )
