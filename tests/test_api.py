"""Tests for API endpoints."""

from datetime import date, datetime

import pytest
from fastapi.testclient import TestClient

from daily_news_assistant.main import app


class TestHealthAPI:
    """Test health check endpoints."""

    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)

    def test_health_check(self, client):
        """Test health check endpoint returns healthy status."""
        response = client.get("/health")

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "version" in data
        assert "timestamp" in data

    def test_root_endpoint(self, client):
        """Test root endpoint returns service info."""
        response = client.get("/")

        assert response.status_code == 200
        data = response.json()
        assert data["service"] == "Daily News Assistant"
        assert "version" in data
        assert data["docs"] == "/docs"


class TestReportsAPI:
    """Test reports API endpoints."""

    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)

    def test_list_reports_empty(self, client):
        """Test listing reports when none exist."""
        response = client.get("/api/v1/reports")

        assert response.status_code == 200
        data = response.json()
        assert "reports" in data
        assert "total" in data
        assert data["page"] == 1

    def test_list_reports_pagination(self, client):
        """Test report listing pagination parameters."""
        response = client.get("/api/v1/reports?page=1&page_size=5")

        assert response.status_code == 200
        data = response.json()
        assert data["page"] == 1
        assert data["page_size"] == 5

    def test_get_latest_report_not_found(self, client):
        """Test getting latest report when none exist."""
        response = client.get("/api/v1/reports/latest")

        # Should return 404 when no reports exist
        assert response.status_code == 404

    def test_get_report_by_date_not_found(self, client):
        """Test getting report by date when not found."""
        response = client.get("/api/v1/reports/date/2024-01-01")

        assert response.status_code == 404

    def test_get_feeds_config(self, client):
        """Test getting feeds configuration."""
        response = client.get("/api/v1/reports/config/feeds")

        assert response.status_code == 200
        data = response.json()
        assert "feeds" in data
        assert isinstance(data["feeds"], list)


class TestDevicesAPI:
    """Test devices API endpoints."""

    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)

    def test_register_device_invalid_platform(self, client):
        """Test device registration with invalid platform."""
        response = client.post(
            "/api/v1/devices/register",
            json={
                "platform": "invalid",
                "fcm_token": "test_token_12345",
            },
        )

        assert response.status_code == 422  # Validation error

    def test_register_device_missing_token(self, client):
        """Test device registration without token."""
        response = client.post(
            "/api/v1/devices/register",
            json={
                "platform": "ios",
            },
        )

        assert response.status_code == 422

    def test_get_device_not_found(self, client):
        """Test getting non-existent device."""
        response = client.get("/api/v1/devices/nonexistent-id")

        assert response.status_code == 404

    def test_delete_device_not_found(self, client):
        """Test deleting non-existent device."""
        response = client.delete("/api/v1/devices/nonexistent-id")

        assert response.status_code == 404
