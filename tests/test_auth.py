def test_login(client):
    r = client.post("/login", data={"email":"admin@test.com","password":"123456"}, follow_redirects=True)
    assert r.status_code == 200
    assert "Início".encode("utf-8") in r.data

def test_login_invalid(client):
    r = client.post("/login", data={"email":"admin@test.com","password":"errada"}, follow_redirects=True)
    assert "inválidos".encode("utf-8") in r.data
