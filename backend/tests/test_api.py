"""Each endpoint: one good request and one bad one."""


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["database"] == "ok" and r.json()["llm"] is False


def test_crops_and_climate(client):
    crops = client.get("/crops").json()
    assert {c["id"] for c in crops} == {"aman", "boro", "aus", "mustard", "mung", "wheat"}
    cl = client.get("/climate").json()
    assert len(cl["years"]) == 30 and cl["years"][0] == {"year": 1995, "rain_mm": 1844}
    assert "NASA POWER" in cl["source"]


def test_rotations(client):
    rows = client.get("/rotations").json()
    assert [r["id"] for r in rows] == ["now", "a", "b", "c"] and all(r["method"] == "sample" for r in rows)


def test_score_ranks_rotation_a_first(client):
    r = client.post("/rotations/score", json={"drop": 20}).json()
    assert r["rotations"][0]["id"] == "a" and r["rotations"][0]["after"] == 76.6


def test_score_bad_input(client):
    assert client.post("/rotations/score", json={"weights": [1, 2]}).status_code == 422
    assert client.post("/rotations/score", json={"drop": 15}).status_code == 422
    assert client.post("/rotations/score", json={"weights": [0, 0, 0, 0, 0]}).status_code == 422
    assert client.post("/rotations/score", json={"plot_id": 999}).status_code == 404


def test_place(client):
    ok = client.post("/rotations/place", json={"crops": ["aman", "mustard", "boro"]}).json()
    assert ok["fits"] and ok["placed"][1] == {"crop": "mustard", "start": 9, "end": 15}
    bad = client.post("/rotations/place", json={"crops": ["aus", "aus", "aus"]}).json()
    assert bad == {"fits": False, "misfit": "aus", "message": "Aus rice has no open season in two years."}
    assert client.post("/rotations/place", json={"crops": ["rice"]}).status_code == 422


def test_margin(client):
    assert client.post("/rotations/margin", json={"rotation_id": "a"}).json()["margin"] == 20
    assert client.post("/rotations/margin", json={"rotation_id": "zz"}).status_code == 404
    assert client.post("/rotations/margin", json={}).status_code == 422


def test_plots_soil_and_plans(client):
    assert len(client.get("/plots").json()) == 6
    p = client.post("/plots", json={"name_en": "Test plot", "area_ha": 0.3, "land_type": "low"}).json()
    assert p["name_bn"] == "Test plot" and p["is_sample"] is False
    assert client.post("/plots", json={"name_en": "", "area_ha": -1}).status_code == 422
    s = client.post(f"/plots/{p['id']}/soil", data={"ph": "6.4", "texture": "loam"},
                    files={"photo": ("card.png", b"\x89PNG fake", "image/png")}).json()
    assert s["confirmed"] is False and s["photo_path"].endswith(".png")
    assert client.post(f"/plots/{p['id']}/soil", data={"ph": "12"}).status_code == 422
    assert client.post(f"/plots/{p['id']}/soil", files={"photo": ("x.gif", b"GIF", "image/gif")}).status_code == 415
    ok = client.patch(f"/soil/{s['id']}", json={"confirmed": True}).json()
    assert ok["confirmed"] is True
    assert client.patch("/soil/9999", json={"confirmed": True}).status_code == 404
    check = client.post(f"/rotations/check?plot_id={p['id']}", json={"crops": ["aman", "mung", "boro"]}).json()
    assert check["allowed"] is False  # low land floods in the Aman season
    canal = client.post("/rotations/check?plot_id=2", json={"crops": ["aman"]}).json()
    assert canal["crops"][0]["checks"][0]["passed"] is True  # rice stands shallow water on medium-low land
    plan = client.post("/plans", json={"plot_id": p["id"], "crops": ["aman", "mustard", "boro"]}).json()
    assert client.get(f"/plans/{plan['id']}").json()["crops"] == ["aman", "mustard", "boro"]
    assert client.post("/plans", json={"crops": ["aus", "aus", "aus"]}).status_code == 422
    assert client.get("/plans/9999").status_code == 404


def test_agent_english(client):
    r = client.post("/agent/ask", json={"question": "Why is Rotation A first?"}).json()
    assert r["route"] == "ranking" and "Rotation A ranks first at 82.6" in r["answer"]
    assert r["sources"] and r["checks"][-1]["results"][0]["passed"]
    assert client.get(f"/agent/runs/{r['id']}").json()["answer"] == r["answer"]


def test_agent_bangla_in_bangla_out(client):
    r = client.post("/agent/ask", json={"question": "বৃষ্টি ৩০% কমলে কোনটা ভালো?"}).json()
    assert r["language"] == "bn" and r["route"] == "rain" and "৩০%" in r["answer"]


def test_agent_guide_has_source(client):
    r = client.post("/agent/ask", json={"question": "When should I plant mungbean?"}).json()
    assert r["route"] == "guide" and any("seasons" in s["name"] for s in r["sources"])


def test_agent_bad_input(client):
    assert client.post("/agent/ask", json={"question": ""}).status_code == 422
    assert client.get("/agent/runs/9999").status_code == 404


def test_rl_without_policies_uses_rules(client):
    r = client.post("/rl/propose", json={"land_type": "low", "history": ["boro"]}).json()
    assert r["simulated"] is True and r["policy"] == "rules_only"
    assert all(p["allowed"] for p in r["proposals"])
    full = client.post("/rl/propose", json={"plot_id": 1, "history": ["mung", "boro"]}).json()
    assert full["proposals"][0]["crop"] != "fallow"  # a full plan still gets next-season ideas
    assert client.post("/rl/propose", json={"history": ["rice"]}).status_code == 422
