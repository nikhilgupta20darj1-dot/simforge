def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}


def test_materials_seeded(client):
    names = {m["name"] for m in client.get("/api/v1/materials").json()}
    assert {"steel", "aluminium", "copper"} <= names


def test_create_and_get_job(client, heat_job):
    r = client.post("/api/v1/jobs", json=heat_job)
    assert r.status_code == 201, r.text
    job = r.json()
    assert job["status"] == "submitted" and job["cores"] == 4
    assert client.get(f"/api/v1/jobs/{job['id']}").json()["name"] == "brake-disc-cooling"


def test_unknown_material_rejected(client, heat_job):
    heat_job["params"]["material"] = "unobtanium"
    assert client.post("/api/v1/jobs", json=heat_job).status_code == 422


def test_bad_grid_rejected(client, heat_job):
    heat_job["params"]["grid"] = "200 by 200"
    assert client.post("/api/v1/jobs", json=heat_job).status_code == 422


def test_too_many_cores_rejected(client, heat_job):
    heat_job["cores"] = 500
    assert client.post("/api/v1/jobs", json=heat_job).status_code == 422


def test_bad_name_rejected(client, heat_job):
    heat_job["name"] = "Brake Disc!"
    assert client.post("/api/v1/jobs", json=heat_job).status_code == 422


def test_status_lifecycle(client, heat_job):
    job_id = client.post("/api/v1/jobs", json=heat_job).json()["id"]
    url = f"/api/v1/jobs/{job_id}"
    assert client.patch(url, json={"status": "queued", "slurm_job_id": "101"}).status_code == 200
    assert client.patch(url, json={"status": "running"}).status_code == 200
    done = client.patch(url, json={"status": "done", "runtime_s": 2.7}).json()
    assert done["status"] == "done" and done["slurm_job_id"] == "101" and done["runtime_s"] == 2.7


def test_invalid_transition_is_409(client, heat_job):
    job_id = client.post("/api/v1/jobs", json=heat_job).json()["id"]
    r = client.patch(f"/api/v1/jobs/{job_id}", json={"status": "done"})
    assert r.status_code == 409  # can't jump from submitted to done


def test_filter_by_status(client):
    jobs = client.get("/api/v1/jobs", params={"status": "done"}).json()
    assert jobs and all(j["status"] == "done" for j in jobs)


def test_missing_job_is_404(client):
    assert client.get("/api/v1/jobs/999999").status_code == 404
    assert client.patch("/api/v1/jobs/999999", json={"status": "queued"}).status_code == 404
