import httpx
from datetime import datetime
from .config import settings


async def get_zoom_access_token() -> str:
    """Get Zoom server-to-server OAuth token"""
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"https://zoom.us/oauth/token?grant_type=account_credentials&account_id={settings.ZOOM_ACCOUNT_ID}",
            auth=(settings.ZOOM_CLIENT_ID, settings.ZOOM_CLIENT_SECRET),
        )
        response.raise_for_status()
        return response.json()["access_token"]


async def create_zoom_meeting(
    topic: str, start_time: datetime, duration_minutes: int
) -> dict:
    """Create Zoom meeting and return meeting details"""
    access_token = await get_zoom_access_token()

    async with httpx.AsyncClient() as client:
        response = await client.post(
            "https://api.zoom.us/v2/users/me/meetings",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
            },
            json={
                "topic": topic,
                "type": 2,  # Scheduled meeting
                "start_time": start_time.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "duration": duration_minutes,
                "settings": {
                    "host_video": True,
                    "participant_video": True,
                    "join_before_host": False,
                    "waiting_room": False,
                    "auto_recording": "none",
                },
            },
        )
        response.raise_for_status()
        meeting_data = response.json()
        return {
            "meeting_id": str(meeting_data["id"]),
            "join_url": meeting_data["join_url"],
        }
