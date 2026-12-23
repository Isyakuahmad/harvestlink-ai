from app.main import app
from fastapi.testclient import TestClient


def test_dashboard_is_served():
    response = TestClient(app).get("/dashboard")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "HarvestLink AI" in response.text
    assert 'id="login"' in response.text
    for panel in ("aggregatorPanel", "storagePanel", "marketPanel", "adminReviewPanel"):
        assert f'id="{panel}"' in response.text
    for form in ("stockForm", "storageProfileForm", "marketObservationForm", "shareForm"):
        assert f'id="{form}"' in response.text
    assert 'value="storage_operator"' in response.text
