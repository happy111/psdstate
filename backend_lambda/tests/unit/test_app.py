from fastapi import FastAPI

from app import create_app
from src.core.config import get_settings


def test_create_app():

    app = create_app()
    settings = get_settings()

    assert isinstance(app, FastAPI)
    assert app.title == settings.app_name


def test_swagger_docs(client):

    response = client.get("/docs")

    assert response.status_code == 200


def test_openapi_schema(client):

    response = client.get("/openapi.json")
    settings = get_settings()

    assert response.status_code == 200

    data = response.json()

    assert data["info"]["title"] == settings.app_name
    assert data["info"]["version"] == settings.app_version


def test_unknown_route(client):

    response = client.get("/unknown")

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Not Found"
    }