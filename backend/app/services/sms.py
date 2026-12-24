"""SMS sending service.

Provider-agnostic SMS delivery for the worker (task 08): a ``SmsSender``
protocol, a Twilio implementation on the official Python SDK, an in-memory
fake for tests and local development, and a settings-driven factory.

Senders never raise: every failure (bad number, provider 4xx/5xx, network)
is reported through :class:`SendResult` so callers can record it on the
delivery event.
"""

from dataclasses import dataclass
from typing import Protocol, final

from twilio.base.exceptions import TwilioRestException
from twilio.rest import Client

from app.core.config import get_settings


@dataclass
class SendResult:
    """Outcome of a single SMS send attempt.

    Attributes:
        ok: Whether the provider accepted the message for delivery.
        provider_message_id: Provider-side message id (the Twilio message
            SID) when the send was accepted, else ``None``.
        error: Human-readable failure reason, only set when ``ok`` is False.
    """

    ok: bool
    provider_message_id: str | None = None
    error: str | None = None


class SmsSender(Protocol):
    """Provider-agnostic SMS delivery interface."""

    def send(self, to: str, body: str) -> SendResult:
        """Send one SMS.

        Args:
            to: Recipient phone number in E.164 format.
            body: The final SMS text.

        Returns:
            A :class:`SendResult` describing success or failure. Never
            raises.
        """
        ...


@final
class TwilioSender:
    """Twilio SMS sender built on the official Python SDK.

    Constructed with explicit credentials so it can be built in tests
    without touching settings; use :func:`get_sms_sender` for the
    settings-driven path.
    """

    def __init__(self, account_sid: str, auth_token: str, from_number: str) -> None:
        self._client = Client(account_sid, auth_token)
        self._from_number = from_number

    def send(self, to: str, body: str) -> SendResult:
        """Send one SMS through the Twilio Messages API.

        Args:
            to: Recipient phone number in E.164 format.
            body: The final SMS text.

        Returns:
            ``ok=True`` with the Twilio message SID on success. On any
            provider error (bad number, 4xx/5xx) or network failure,
            ``ok=False`` with a reason — never raises.
        """
        try:
            message = self._client.messages.create(to=to, from_=self._from_number, body=body)
        except TwilioRestException as exc:
            code = f" (code {exc.code})" if exc.code is not None else ""
            return SendResult(ok=False, error=f"Twilio API error{code}: {exc.msg}")
        except Exception as exc:  # noqa: BLE001 - senders must never raise
            return SendResult(ok=False, error=f"Twilio network error: {exc}")
        return SendResult(ok=True, provider_message_id=message.sid)


@final
class FakeSender:
    """In-memory SMS sender for tests and local development.

    Records every message it "sends" so callers and tests can inspect what
    was delivered without any external provider or credentials.
    """

    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []

    def send(self, to: str, body: str) -> SendResult:
        """Record the message and report success.

        Args:
            to: Recipient phone number in E.164 format.
            body: The final SMS text.

        Returns:
            ``ok=True`` with a fake provider message id.
        """
        self.sent.append((to, body))
        return SendResult(ok=True, provider_message_id=f"fake-{len(self.sent)}")


def get_sms_sender() -> SmsSender:
    """Build the configured :class:`SmsSender` from application settings.

    Returns:
        A :class:`FakeSender` when ``sms_provider`` is ``"fake"`` (the
        default), otherwise a :class:`TwilioSender`.

    Raises:
        ValueError: If ``sms_provider`` names an unknown provider.
    """
    settings = get_settings()
    provider = settings.sms_provider.strip().lower()
    if provider == "fake":
        return FakeSender()
    if provider == "twilio":
        return TwilioSender(
            account_sid=settings.twilio_account_sid,
            auth_token=settings.twilio_auth_token,
            from_number=settings.sms_from,
        )
    raise ValueError(f"Unknown SMS provider: {settings.sms_provider!r}")
