def test_index_responde(client):
    assert client.get("/").status_code == 200


def test_sqli_en_login_es_rechazado(client):
    r = client.post("/login", data={"username": "admin", "password": "' OR '1'='1"})
    assert r.status_code != 302, "SQL Injection: el login acepto el payload"


def test_cabeceras_de_seguridad(client):
    r = client.get("/")
    for h in ("X-Content-Type-Options", "X-Frame-Options", "Content-Security-Policy"):
        assert h in r.headers, f"Falta la cabecera {h}"


def test_borrar_tarea_no_acepta_get(client):
    r = client.get("/delete_task/1")
    assert r.status_code == 405, "Borrar por GET permite CSRF"
