import os
import sys
import shutil
import tempfile
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.backend.app import app as flask_app
import app.backend.app as backend_app
from app.backend.youtube_downloader import YouTubeDownloader
from app.backend.video_renderer import VideoRenderer


@pytest.fixture
def temp_dirs():
    temp_root = tempfile.mkdtemp(prefix="cutline_test_")
    upload_dir = os.path.join(temp_root, "uploads")
    output_dir = os.path.join(temp_root, "outputs")
    samples_dir = os.path.join(temp_root, "samples")
    os.makedirs(upload_dir, exist_ok=True)
    os.makedirs(output_dir, exist_ok=True)
    os.makedirs(samples_dir, exist_ok=True)

    orig_upload = backend_app.UPLOAD_DIR
    orig_output = backend_app.OUTPUT_DIR
    orig_samples = backend_app.SAMPLES_DIR
    orig_workspace = backend_app.WORKSPACE_DIR
    orig_downloader = backend_app.downloader
    orig_renderer = backend_app.renderer

    backend_app.UPLOAD_DIR = upload_dir
    backend_app.OUTPUT_DIR = output_dir
    backend_app.SAMPLES_DIR = samples_dir
    backend_app.WORKSPACE_DIR = temp_root
    backend_app.downloader = YouTubeDownloader(download_dir=upload_dir)
    backend_app.renderer = VideoRenderer(output_dir=output_dir)

    yield {
        "root": temp_root,
        "uploads": upload_dir,
        "outputs": output_dir,
        "samples": samples_dir,
    }

    backend_app.UPLOAD_DIR = orig_upload
    backend_app.OUTPUT_DIR = orig_output
    backend_app.SAMPLES_DIR = orig_samples
    backend_app.WORKSPACE_DIR = orig_workspace
    backend_app.downloader = orig_downloader
    backend_app.renderer = orig_renderer

    shutil.rmtree(temp_root, ignore_errors=True)


@pytest.fixture
def client(temp_dirs):
    flask_app.config["TESTING"] = True
    with flask_app.test_client() as client:
        yield client


@pytest.fixture
def sample_video(temp_dirs):
    path = os.path.abspath("tests/fixtures/sample.mp4")
    assert os.path.exists(path), f"Sample video not found at {path}"
    # Copy into temp samples and uploads so test routes can resolve it by filename
    dest_samples = os.path.join(temp_dirs["samples"], os.path.basename(path))
    dest_uploads = os.path.join(temp_dirs["uploads"], os.path.basename(path))
    shutil.copy(path, dest_samples)
    shutil.copy(path, dest_uploads)
    return path
