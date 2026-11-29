import os


def test_app_client(client, temp_dirs):
    res = client.get("/api/settings")
    assert res.status_code == 200
    data = res.get_json()
    assert "default_max_duration" in data


def test_sample_fixture(sample_video):
    assert os.path.exists(sample_video)
    assert os.path.getsize(sample_video) > 1000
