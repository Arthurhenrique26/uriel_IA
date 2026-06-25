import unittest
from threading import Lock

try:
    from fastapi.testclient import TestClient
except Exception:
    TestClient = None

try:
    from src.uriel.app.app.interfaces.web_api import criar_api_app
except Exception:
    criar_api_app = None

skip_if_no_fastapi = unittest.skipIf(TestClient is None or criar_api_app is None, "fastapi not installed")


def _processar_comando(comando, falar):
    return {"visual": f"ok:{comando}", "fala": "fala" if falar else ""}


@skip_if_no_fastapi
def test_comando_sem_token_funciona_quando_api_desprotegida():
    app = criar_api_app(_processar_comando, Lock(), token=None)
    client = TestClient(app)

    response = client.post("/comando", json={"comando": "oi", "falar": False})

    assert response.status_code == 200
    assert response.json()["resposta"] == "ok:oi"


@skip_if_no_fastapi
def test_comando_rejeita_token_invalido_quando_api_protegida():
    app = criar_api_app(_processar_comando, Lock(), token="segredo")
    client = TestClient(app)

    response = client.post(
        "/comando",
        json={"comando": "oi", "falar": False},
        headers={"Authorization": "Bearer errado"},
    )

    assert response.status_code == 401


@skip_if_no_fastapi
def test_comando_aceita_token_valido_em_header_novo():
    app = criar_api_app(_processar_comando, Lock(), token="segredo")
    client = TestClient(app)

    response = client.post(
        "/comando",
        json={"comando": "oi", "falar": True},
        headers={"X-Uriel-Token": "segredo"},
    )

    assert response.status_code == 200
    assert response.json()["resposta"] == "ok:oi"
    assert response.json()["fala"] == "fala"
