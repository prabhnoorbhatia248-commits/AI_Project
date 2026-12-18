import requests
BASE = "http://127.0.0.1:8000"

def main():
    s = requests.Session()
    r = s.get(BASE + "/api/health")
    assert r.status_code == 200, r.text
    print("PASS health")
    r = s.post(BASE + "/api/login", json={"username":"student","password":"Student@12345"})
    assert r.status_code == 200, r.text
    print("PASS demo login")
    r = s.get(BASE + "/api/facilities")
    assert r.status_code == 200 and isinstance(r.json(), list), r.text
    print("PASS facility listing")
    if r.json():
        assert any(x.get("is_demo") for x in r.json()), "Expected clearly-labelled demo seed records"
    print("PASS demo facilities clearly marked")
    print("NOTE: AI chat tests require a valid OPENAI_API_KEY and incur API usage.")
if __name__ == "__main__":
    main()
