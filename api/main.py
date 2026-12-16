"""Main FastAPI Application for Travel Website.

This is the API layer that serves as the single contract between
the frontend and all backend modules (media, routes, maps, features).

It uses standardized error handling from core/error_handling
and database abstraction from core/database.
"""

from __future__ import annotations

from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from core.database import init_db, create_user, create_trip as db_create_trip, get_user_by_id, get_trip_by_id, get_trips_by_user, Repository, UserModel, TripModel, MediaModel
from core.error_handling import ErrorCodes, TravelError

# Initialize database on startup
# Using file-based SQLite; DB file is deleted on each fresh server start
init_db(database_url="sqlite:///travel_website.db")


# Create FastAPI app
app = FastAPI(
    title="Travel Website API",
    description="Modular architecture for personal travel adventures",
    version="0.1.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)


# Standardized error handler - HTTP exceptions
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """Handle HTTP exceptions with standardized format."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "error": {
                "code": getattr(exc, "error_code", "ERR_INTERNAL"),
                "message": exc.detail,
                "status": exc.status_code,
                "metadata": getattr(exc, "metadata", None),
            },
        },
    )


# General exception handler for unexpected errors
@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handle unexpected exceptions with standardized format."""
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": {
                "code": "ERR_INTERNAL",
                "message": "Внутренняя ошибка сервера",
                "status": 500,
                "metadata": None,
            },
        },
    )


# TravelError handler - converts to HTTP response
@app.exception_handler(TravelError)
async def travel_error_handler(request: Request, exc: TravelError):
    """Handle TravelError with standardized format."""
    return JSONResponse(
        status_code=exc.status,
        content={
            "success": False,
            "error": {
                "code": exc.code,
                "message": exc.message,
                "status": exc.status,
                "metadata": exc.metadata,
            },
        },
    )


# Catch-all route for unmatched paths - returns standardized 404
async def catch_all_route(path: str, request: Request):
    """Handle unmatched routes with standardized error format."""
    method = request.method
    return JSONResponse(
        status_code=404,
        content={
            "success": False,
            "error": {
                "code": "ERR_NOT_FOUND",
                "message": f"Маршрут {method} {path} не найден",
                "status": 404,
                "metadata": None,
            },
        },
    )


# Health check endpoint
@app.get("/health")
async def health_check() -> dict:
    """Health check for deployment monitoring."""
    import datetime
    return {
        "status": "healthy",
        "timestamp": datetime.datetime.utcnow().isoformat(),
        "database": "connected",
    }


# ============ AUTHENTICATION ROUTES ============

@app.post("/auth/register")
async def register(
    request: Request,
) -> dict:
    """Register a new user."""
    import json
    body = await request.json()
    email = body.get("email", "")
    username = body.get("username", "")
    password = body.get("password", "")
    display_name = body.get("display_name", "")
    
    try:
        user = create_user(
            email=email,
            username=username,
            password_hash=password,
            display_name=display_name,
        )
    except Exception as e:
        # Handle duplicate username/email
        if "UNIQUE constraint failed" in str(e) or "IntegrityError" in str(type(e)):
            raise TravelError(
                code=ErrorCodes.VALIDATION_ERROR,
                message="Пользователь с таким email или именем уже существует",
                status=409,
            )
        raise
    
    return {
        "success": True,
        "user": {
            "id": user.id,
            "email": user.email,
            "username": user.username,
            "display_name": user.display_name,
        },
    }


@app.post("/auth/login")
async def login(
    request: Request,
) -> dict:
    """Login user."""
    # TODO: Implement login with password verification
    raise TravelError(
        code=ErrorCodes.UNAUTHORIZED,
        message="Авторизация не реализована в MVP",
        status=501,
    )


# ============ TRIP ROUTES ============

@app.post("/trips")
async def create_trip(
    request: Request,
) -> dict:
    """Create a new trip."""
    import json
    body = await request.json()
    name = body.get("name", "")
    description = body.get("description", "")
    route_points = body.get("route_points", [])
    route_format = body.get("route_format", "gpx")
    user_id = body.get("user_id", "default_user")
    
    trip = db_create_trip(
        user_id=user_id,
        name=name,
        description=description,
        route_points=route_points,
        route_format=route_format,
    )
    
    return {
        "success": True,
        "trip": {
            "id": trip.id,
            "user_id": trip.user_id,
            "name": trip.name,
            "description": trip.description,
            "route_format": trip.route_format,
            "created_at": trip.created_at.isoformat() if trip.created_at else None,
        },
    }


@app.get("/trips")
async def list_trips(
    request: Request,
) -> dict:
    """List all trips for current user."""
    user_id = request.query_params.get("user_id", "default_user")
    trips = get_trips_by_user(user_id=user_id)
    
    return {
        "success": True,
        "trips": [
            {
                "id": trip.id,
                "user_id": trip.user_id,
                "name": trip.name,
                "description": trip.description,
                "route_format": trip.route_format,
                "created_at": trip.created_at.isoformat() if trip.created_at else None,
            }
            for trip in trips
        ],
    }


@app.get("/trips/{trip_id}")
async def get_trip(
    request: Request,
    trip_id: str,
) -> dict:
    """Get a specific trip by ID."""
    trip = get_trip_by_id(trip_id=trip_id)
    
    # Verify trip ownership
    request_user_id = request.query_params.get("user_id")
    if request_user_id and trip.user_id != request_user_id:
        raise TravelError(
            code=ErrorCodes.FORBIDDEN,
            message="У вас нет доступа к этому путешествию",
            status=403,
        )
    
    if trip is None:
        raise TravelError(
            code=ErrorCodes.NOT_FOUND,
            message="Путешествие не найдено",
            status=404,
        )
    
    return {
        "success": True,
        "trip": {
            "id": trip.id,
            "user_id": trip.user_id,
            "name": trip.name,
            "description": trip.description,
            "route_format": trip.route_format,
            "route_json": trip.route_json,
            "created_at": trip.created_at.isoformat() if trip.created_at else None,
            "updated_at": trip.updated_at.isoformat() if trip.updated_at else None,
        },
    }


# ============ MEDIA ROUTES ============

@app.post("/media")
async def create_media(
    request: Request,
) -> dict:
    """Create a new media entry."""
    import json
    body = await request.json()
    file_name = body.get("file_name", "")
    media_type = body.get("media_type", "photo")
    trip_id = body.get("trip_id")
    user_id = body.get("user_id", "default_user")
    lat = body.get("lat")
    lng = body.get("lng")
    altitude = body.get("altitude")
    
    media = create_media(
        trip_id=trip_id,
        user_id=user_id,
        file_name=file_name,
        media_type=media_type,
        lat=lat,
        lng=lng,
        altitude=altitude,
    )
    
    return {
        "success": True,
        "media": {
            "id": media.id,
            "trip_id": media.trip_id,
            "user_id": media.user_id,
            "file_name": media.file_name,
            "media_type": media.media_type,
            "coordinate_lat": media.coordinate_lat,
            "coordinate_lng": media.coordinate_lng,
            "altitude": media.altitude,
            "taken_at": media.taken_at.isoformat() if media.taken_at else None,
        },
    }


# ============ UTILITY ============

def get_error_response(error: TravelError) -> dict:
    """Convert TravelError to standardized API response."""
    return {
        "success": False,
        "error": {
            "code": error.code,
            "message": error.message,
            "status": error.status,
            "metadata": error.metadata,
        },
    }




# Catch-all route for unmatched paths - returns standardized 404
@app.get("/{path:path}", include_in_schema=False)
@app.post("/{path:path}", include_in_schema=False)
async def catch_all_route(path: str, request: Request):
    """Handle unmatched routes with standardized error format."""
    method = request.method
    return JSONResponse(
        status_code=404,
        content={
            "success": False,
            "error": {
                "code": "ERR_NOT_FOUND",
                "message": f"Маршрут {method} {path} не найден",
                "status": 404,
                "metadata": None,
            },
        },
    )
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
