"""Catch silent resolver drift even when upstream changes happen to pass API tests."""
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name
from packaging.version import Version


def pins(path):
    result = {}
    for line in path.read_text(encoding='utf-8').splitlines():
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        requirement = Requirement(line)
        name = canonicalize_name(requirement.name)
        assert name not in result, f'Duplicate pin for {name} in {path.name}'
        assert len(requirement.specifier) == 1 and str(requirement.specifier).startswith('==')
        result[name] = str(requirement.specifier)
    return result


def test_requirements_profiles_are_constrained_and_every_direct_package_has_a_compatible_pin():
    base = Path(__file__).resolve().parents[1]
    locked = pins(base / 'requirements-lock.txt')
    for profile in ('requirements.txt', 'requirements-ocr.txt'):
        lines = [s.strip() for s in (base / profile).read_text('utf8').splitlines()
                 if s.strip() and not s.lstrip().startswith('#')]
        assert lines[0] == '-c requirements-lock.txt'
        direct = {canonicalize_name(req.name): req for req in map(Requirement, lines[1:])}
        for name, req in direct.items():
            assert name in locked and Version(locked[name][2:]) in req.specifier, (profile, name)
        if profile == 'requirements.txt':
            assert {'fastapi', 'httpx', 'httpx2', 'pytest'} <= direct.keys()
            assert not {'rapidocr', 'rapid-latex-ocr', 'onnxruntime', 'opencv-python'} & direct.keys()


def test_client_uses_the_pinned_transport_and_can_serve_a_request():
    # The production server uses a separate lock. Test-only packages can
    # be loaded from an isolated directory without altering that venv.
    import httpx2
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    locked = pins(Path(__file__).resolve().parents[1] / 'requirements-lock.txt')
    for name in ('httpx2', 'httpcore2', 'truststore'):
        assert '==' + version(name) == locked[name]
    app = FastAPI()

    @app.get('/example')
    def example():
        return {'ok': True}

    with TestClient(app) as client:
        response = client.get('/example')
    assert isinstance(response, httpx2.Response)
    assert response.status_code == 200 and response.json() == {'ok': True}


def test_installed_shared_dependencies_match_validated_locks():
    root = Path(__file__).resolve().parents[2]
    local = pins(root / 'backend/requirements-lock.txt')
    server_path = root / 'deploy/requirements-server-lock.txt'
    # Docker copies only backend/ and uses the local profile.
    server = pins(server_path) if server_path.exists() else local
    # OCR/NumPy profiles intentionally differ. Check their common runtime pins,
    # including transitive Starlette, Pydantic and OpenTelemetry dependencies.
    mismatches = []
    for name, constraint in local.items():
        if server.get(name) != constraint:
            continue
        try:
            installed = version(name)
        except PackageNotFoundError:
            continue  # Optional OCR packages need not be installed.
        if not Requirement(name + constraint).specifier.contains(installed):
            mismatches.append(f'{name}=={installed}, expected {constraint}')
    assert not mismatches, 'Reinstall the project requirements: ' + '; '.join(mismatches)
