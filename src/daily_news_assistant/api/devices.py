"""Device registration API endpoints."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from daily_news_assistant.models.database import Device, get_db_session
from daily_news_assistant.models.schemas import DeviceCreate, DeviceResponse, DeviceUpdate
from daily_news_assistant.services.push_service import PushService

router = APIRouter(prefix="/api/v1/devices", tags=["Devices"])


async def get_push_service() -> PushService:
    """Dependency for push service."""
    return PushService()


@router.post(
    "/register",
    response_model=DeviceResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register_device(
    device: DeviceCreate,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    push_service: Annotated[PushService, Depends(get_push_service)],
) -> DeviceResponse:
    """
    Register a new device for push notifications.

    If the FCM token already exists, updates the existing device record.
    """
    # Check if device with this token already exists
    result = await session.execute(
        select(Device).where(Device.fcm_token == device.fcm_token)
    )
    existing = result.scalar_one_or_none()

    if existing:
        # Update existing device
        existing.platform = device.platform
        existing.device_name = device.device_name
        existing.is_active = True
        existing.updated_at = datetime.utcnow()
        await session.commit()
        await session.refresh(existing)
        return DeviceResponse.model_validate(existing)

    # Validate FCM token (optional - depends on Firebase config)
    is_valid = await push_service.validate_token(device.fcm_token)
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid FCM token",
        )

    # Create new device
    new_device = Device(
        platform=device.platform,
        fcm_token=device.fcm_token,
        device_name=device.device_name,
    )
    session.add(new_device)
    await session.commit()
    await session.refresh(new_device)

    return DeviceResponse.model_validate(new_device)


@router.get("/{device_id}", response_model=DeviceResponse)
async def get_device(
    device_id: str,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> DeviceResponse:
    """Get device information by ID."""
    result = await session.execute(
        select(Device).where(Device.id == device_id)
    )
    device = result.scalar_one_or_none()

    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Device not found",
        )

    return DeviceResponse.model_validate(device)


@router.put("/{device_id}", response_model=DeviceResponse)
async def update_device(
    device_id: str,
    update: DeviceUpdate,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> DeviceResponse:
    """Update device information."""
    result = await session.execute(
        select(Device).where(Device.id == device_id)
    )
    device = result.scalar_one_or_none()

    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Device not found",
        )

    if update.fcm_token is not None:
        device.fcm_token = update.fcm_token
    if update.device_name is not None:
        device.device_name = update.device_name
    if update.is_active is not None:
        device.is_active = update.is_active

    device.updated_at = datetime.utcnow()
    await session.commit()
    await session.refresh(device)

    return DeviceResponse.model_validate(device)


@router.delete("/{device_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_device(
    device_id: str,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> None:
    """Delete/unregister a device."""
    result = await session.execute(
        select(Device).where(Device.id == device_id)
    )
    device = result.scalar_one_or_none()

    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Device not found",
        )

    await session.delete(device)
    await session.commit()
