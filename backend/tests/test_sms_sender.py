"""Tests for the SMS sending service.

Covers the fake sender, the Twilio sender against mocked SDK responses
(success, invalid number, network error), and the settings-driven factory.
No network and no database needed.
"""

from collections.abc import Iterator
from unittest.mock import MagicMock, patch

import pytest
import requests
from twilio.base.exceptions import TwilioRestException

from app.core.config import get_settings
from app.services.sms import FakeSender, TwilioSender, get_sms_sender

SMS_ENV_VARS = ("SMS_PROVIDER", "SMS_FROM", "TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN")


@pytest.fixture
def clear_settings_cache() -> Iterator[None]:
    """Clear ``get_settings``'s cache so environment changes are picked up."""
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def twilio_env(monkeypatch: pytest.MonkeyPatch, clear_settings_cache: None) -> None:
    """Set a complete Twilio configuration in the environment."""
    monkeypatch.setenv("SMS_PROVIDER", "twilio")
    monkeypatch.setenv("SMS_FROM", "+15551234567")
    monkeypatch.setenv("TWILIO_ACCOUNT_SID", "ACtest")
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "test-token")


def _build_twilio_sender(mock_client: MagicMock) -> TwilioSender:
    """Build a ``TwilioSender`` whose underlying Twilio client is mocked."""
    with patch("app.services.sms.Client", return_value=mock_client):
        return TwilioSender("ACtest", "test-token", "+15551234567")


def test_fake_sender_send_returns_ok_and_records_message():
    sender = FakeSender()
    result = sender.send("+15557654321", "Test")
    assert result.ok is True
    assert result.error is None
    assert result.provider_message_id is not None
    assert sender.sent == [("+15557654321", "Test")]


def test_fake_sender_provider_message_ids_are_unique():
    sender = FakeSender()
    first = sender.send("+15557654321", "one")
    second = sender.send("+15557654321", "two")
    assert first.provider_message_id != second.provider_message_id


def test_twilio_sender_send_success_returns_provider_message_id():
    mock_client = MagicMock()
    mock_client.messages.create.return_value.sid = "SMabc123"
    sender = _build_twilio_sender(mock_client)
    result = sender.send("+15557654321", "Test message")
    assert result.ok is True
    assert result.provider_message_id == "SMabc123"
    assert result.error is None
    mock_client.messages.create.assert_called_once_with(
        to="+15557654321", from_="+15551234567", body="Test message"
    )


def test_twilio_sender_invalid_number_returns_error_result():
    mock_client = MagicMock()
    mock_client.messages.create.side_effect = TwilioRestException(
        status=400,
        uri="https://api.twilio.com/2010-04-01/Accounts/ACtest/Messages",
        msg="To: 5551234567 is not a valid phone number",
        code=63350,
    )
    sender = _build_twilio_sender(mock_client)
    result = sender.send("5551234567", "Test")
    assert result.ok is False
    assert result.provider_message_id is None
    assert result.error is not None
    assert "63350" in result.error
    assert "not a valid phone number" in result.error


def test_twilio_sender_network_error_returns_error_result():
    mock_client = MagicMock()
    mock_client.messages.create.side_effect = requests.exceptions.ConnectionError(
        "connection refused"
    )
    sender = _build_twilio_sender(mock_client)
    result = sender.send("+15557654321", "Test")
    assert result.ok is False
    assert result.provider_message_id is None
    assert result.error is not None
    assert "Twilio network error" in result.error


def test_get_sms_sender_defaults_to_fake(monkeypatch, clear_settings_cache):
    for var in SMS_ENV_VARS:
        monkeypatch.delenv(var, raising=False)
    sender = get_sms_sender()
    assert isinstance(sender, FakeSender)


def test_get_sms_sender_fake_mode_ignores_twilio_credentials(monkeypatch, twilio_env):
    monkeypatch.setenv("SMS_PROVIDER", "fake")
    sender = get_sms_sender()
    assert isinstance(sender, FakeSender)


def test_get_sms_sender_twilio_mode_returns_twilio_sender(twilio_env):
    sender = get_sms_sender()
    assert isinstance(sender, TwilioSender)


def test_get_sms_sender_unknown_provider_raises_value_error(monkeypatch, clear_settings_cache):
    for var in SMS_ENV_VARS:
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("SMS_PROVIDER", "vonage")
    with pytest.raises(ValueError, match="vonage"):
        get_sms_sender()
