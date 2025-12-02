"""Push notification service using Firebase Cloud Messaging."""

from typing import Optional

from daily_news_assistant.config import Settings, get_settings
from daily_news_assistant.utils.logger import get_logger

logger = get_logger(__name__)

# Firebase admin SDK is optional - only import if credentials are configured
_firebase_app = None


def _init_firebase(settings: Settings) -> bool:
    """Initialize Firebase Admin SDK."""
    global _firebase_app

    if _firebase_app is not None:
        return True

    if not settings.firebase_credentials_path:
        logger.warning("Firebase credentials not configured, push notifications disabled")
        return False

    try:
        import firebase_admin
        from firebase_admin import credentials

        cred = credentials.Certificate(settings.firebase_credentials_path)
        _firebase_app = firebase_admin.initialize_app(cred)
        logger.info("Firebase Admin SDK initialized successfully")
        return True
    except Exception as e:
        logger.error(f"Failed to initialize Firebase: {e}")
        return False


class PushService:
    """Service for sending push notifications via FCM."""

    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or get_settings()
        self._initialized = False

    def _ensure_initialized(self) -> bool:
        """Ensure Firebase is initialized."""
        if not self._initialized:
            self._initialized = _init_firebase(self.settings)
        return self._initialized

    async def send_to_device(
        self,
        fcm_token: str,
        title: str,
        body: str,
        data: Optional[dict] = None,
    ) -> bool:
        """Send push notification to a single device."""
        if not self._ensure_initialized():
            logger.warning("Push notification skipped - Firebase not initialized")
            return False

        try:
            from firebase_admin import messaging

            message = messaging.Message(
                notification=messaging.Notification(
                    title=title,
                    body=body,
                ),
                data=data or {},
                token=fcm_token,
            )

            response = messaging.send(message)
            logger.info(f"Push notification sent: {response}")
            return True

        except Exception as e:
            logger.error(f"Failed to send push notification: {e}")
            return False

    async def send_to_multiple(
        self,
        fcm_tokens: list[str],
        title: str,
        body: str,
        data: Optional[dict] = None,
    ) -> dict:
        """Send push notification to multiple devices."""
        if not self._ensure_initialized():
            logger.warning("Push notifications skipped - Firebase not initialized")
            return {"success": 0, "failure": len(fcm_tokens)}

        if not fcm_tokens:
            return {"success": 0, "failure": 0}

        try:
            from firebase_admin import messaging

            message = messaging.MulticastMessage(
                notification=messaging.Notification(
                    title=title,
                    body=body,
                ),
                data=data or {},
                tokens=fcm_tokens,
            )

            response = messaging.send_each_for_multicast(message)

            result = {
                "success": response.success_count,
                "failure": response.failure_count,
            }

            if response.failure_count > 0:
                # Collect failed tokens for cleanup
                failed_tokens = []
                for idx, resp in enumerate(response.responses):
                    if not resp.success:
                        failed_tokens.append(fcm_tokens[idx])
                        logger.warning(
                            f"Push failed for token: {fcm_tokens[idx][:20]}... "
                            f"Error: {resp.exception}"
                        )
                result["failed_tokens"] = failed_tokens

            logger.info(
                f"Push notifications sent: {result['success']} success, "
                f"{result['failure']} failure"
            )
            return result

        except Exception as e:
            logger.error(f"Failed to send push notifications: {e}")
            return {"success": 0, "failure": len(fcm_tokens), "error": str(e)}

    async def send_daily_report_notification(
        self,
        fcm_tokens: list[str],
        report_date: str,
        tldr: str,
    ) -> dict:
        """Send daily report notification to all registered devices."""
        title = f"📰 每日情报 - {report_date}"
        body = tldr[:100] if len(tldr) > 100 else tldr

        data = {
            "type": "daily_report",
            "report_date": report_date,
        }

        return await self.send_to_multiple(fcm_tokens, title, body, data)

    async def validate_token(self, fcm_token: str) -> bool:
        """Validate if an FCM token is valid."""
        if not self._ensure_initialized():
            # If Firebase is not configured, assume token is valid
            return True

        try:
            from firebase_admin import messaging

            # Send a dry run message to validate token
            message = messaging.Message(
                token=fcm_token,
            )
            messaging.send(message, dry_run=True)
            return True
        except Exception:
            return False
