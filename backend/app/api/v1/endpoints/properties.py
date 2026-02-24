"""
Property management endpoints.
"""
import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas.common import MessageResponse, PaginatedResponse
from app.api.schemas.property import (
    PropertyCreate,
    PropertyImageResponse,
    PropertyResponse,
    PropertySearchQuery,
    PropertyUpdate,
)
from app.core.deps import CacheDep, CurrentUser, PaginationDep, SessionDep
from app.core.security import require_subscription
from app.models.property import Property
from app.services.property_service import PropertyService

router = APIRouter()


@router.get("", response_model=PaginatedResponse[PropertyResponse])
async def list_properties(
    current_user: CurrentUser,
    session: SessionDep,
    cache: CacheDep,
    pagination: PaginationDep,
    suburb: str | None = None,
    state: str | None = None,
    property_type: str | None = None,
) -> dict:
    """
    List properties for current user.

    Returns a paginated list of properties tracked by the user.
    """
    offset, limit = pagination
    property_service = PropertyService(session, cache)

    properties = await property_service.list_by_user(
        current_user.id,
        offset=offset,
        limit=limit,
    )

    total = len(properties)
    total_pages = (total + limit - 1) // limit
    page = offset // limit + 1

    return {
        "items": properties,
        "total": total,
        "page": page,
        "page_size": limit,
        "total_pages": total_pages,
    }


@router.post("", response_model=PropertyResponse, status_code=201)
async def create_property(
    data: PropertyCreate,
    current_user: CurrentUser,
    session: SessionDep,
    cache: CacheDep,
) -> Property:
    """
    Create a new property.

    Adds a new property to the user's tracked properties.
    """
    property_service = PropertyService(session, cache)

    property_obj = await property_service.create(
        data,
        user_id=current_user.id,
    )

    return property_obj


@router.get("/search", response_model=PaginatedResponse[PropertyResponse])
async def search_properties(
    query: PropertySearchQuery,
    current_user: CurrentUser,
    session: SessionDep,
    cache: CacheDep,
    pagination: PaginationDep,
) -> dict:
    """
    Search properties.

    Search for properties matching the specified criteria.
    """
    offset, limit = pagination
    property_service = PropertyService(session, cache)

    properties = await property_service.search(
        query,
        offset=offset,
        limit=limit,
    )

    total = len(properties)
    total_pages = (total + limit - 1) // limit
    page = offset // limit + 1

    return {
        "items": properties,
        "total": total,
        "page": page,
        "page_size": limit,
        "total_pages": total_pages,
    }


@router.get("/{property_id}", response_model=PropertyResponse)
async def get_property(
    property_id: uuid.UUID,
    current_user: CurrentUser,
    session: SessionDep,
    cache: CacheDep,
) -> Property:
    """
    Get property by ID.

    Returns details of a specific property.
    """
    property_service = PropertyService(session, cache)

    property_obj = await property_service.get_by_id_cached(property_id)

    if not property_obj:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Property not found",
        )

    return property_obj


@router.patch("/{property_id}", response_model=PropertyResponse)
async def update_property(
    property_id: uuid.UUID,
    data: PropertyUpdate,
    current_user: CurrentUser,
    session: SessionDep,
    cache: CacheDep,
) -> Property:
    """
    Update property.

    Updates details of a tracked property.
    """
    property_service = PropertyService(session, cache)

    property_obj = await property_service.get_by_id(property_id)

    if not property_obj:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Property not found",
        )

    # Check ownership
    if property_obj.user_id != current_user.id and not current_user.is_admin:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to update this property",
        )

    updated_property = await property_service.update(property_obj, data)

    return updated_property


@router.delete("/{property_id}")
async def delete_property(
    property_id: uuid.UUID,
    current_user: CurrentUser,
    session: SessionDep,
    cache: CacheDep,
) -> MessageResponse:
    """
    Delete property.

    Removes a property from the user's tracked properties.
    """
    property_service = PropertyService(session, cache)

    property_obj = await property_service.get_by_id(property_id)

    if not property_obj:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Property not found",
        )

    # Check ownership
    if property_obj.user_id != current_user.id and not current_user.is_admin:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to delete this property",
        )

    await property_service.delete(property_obj)

    return MessageResponse(message="Property deleted successfully")


@router.post("/{property_id}/images", response_model=PropertyImageResponse)
async def add_property_image(
    property_id: uuid.UUID,
    url: str,
    position: int = 0,
    is_primary: bool = False,
    caption: str | None = None,
    current_user: CurrentUser,
    session: SessionDep,
    cache: CacheDep,
) -> PropertyImage:
    """
    Add an image to a property.

    Uploads or links an image to a property.
    """
    from app.models.property import PropertyImage

    property_service = PropertyService(session, cache)

    property_obj = await property_service.get_by_id(property_id)

    if not property_obj:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Property not found",
        )

    # Check ownership
    if property_obj.user_id != current_user.id and not current_user.is_admin:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to modify this property",
        )

    image = await property_service.add_image(
        property_obj,
        url,
        position=position,
        is_primary=is_primary,
        caption=caption,
    )

    return image


@router.post("/{property_id}/track")
async def track_property(
    property_id: uuid.UUID,
    current_user: CurrentUser,
    session: SessionDep,
    cache: CacheDep,
) -> MessageResponse:
    """
    Start tracking a property.

    Enables price and status monitoring for a property.
    """
    property_service = PropertyService(session, cache)

    property_obj = await property_service.get_by_id(property_id)

    if not property_obj:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Property not found",
        )

    # Check subscription limits
    from app.services.subscription_service import SubscriptionService

    sub_service = SubscriptionService(session, cache)
    limits = await sub_service.check_user_limits(current_user.id)

    if not limits["can_track_property"]:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Property tracking limit reached. Please upgrade your subscription.",
        )

    property_obj.is_tracked = True
    await session.commit()

    return MessageResponse(message="Property tracking enabled")


@router.delete("/{property_id}/track")
async def untrack_property(
    property_id: uuid.UUID,
    current_user: CurrentUser,
    session: SessionDep,
    cache: CacheDep,
) -> MessageResponse:
    """
    Stop tracking a property.

    Disables monitoring for a property.
    """
    property_service = PropertyService(session, cache)

    property_obj = await property_service.get_by_id(property_id)

    if not property_obj:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Property not found",
        )

    property_obj.is_tracked = False
    await session.commit()

    return MessageResponse(message="Property tracking disabled")
