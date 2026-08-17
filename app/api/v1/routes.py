from typing import Optional, List
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.route import Route
from app.schemas.payment import RouteResponse

router = APIRouter(prefix="/routes", tags=["routes"])

@router.get("", response_model=List[RouteResponse])
async def list_routes(
    source_country: Optional[str] = Query(None),
    destination_country: Optional[str] = Query(None),
    active: Optional[bool] = Query(True),
    db: AsyncSession = Depends(get_db)
):
    stmt = select(Route)
    
    if source_country:
        stmt = stmt.where(Route.source_country == source_country.upper().strip())
    if destination_country:
        stmt = stmt.where(Route.destination_country == destination_country.upper().strip())
    if active is not None:
        stmt = stmt.where(Route.is_active == active)
        
    res = await db.execute(stmt)
    return res.scalars().all()
