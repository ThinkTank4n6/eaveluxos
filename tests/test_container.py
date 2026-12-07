# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""3.4 container support: data folder from EAVELUXOS_DATA_DIR, host names
from EAVELUXOS_ALLOWED_HOSTS, port changes refused, non-root image."""
import os
import re
import shutil
import tempfile
import unittest
from pathlib import Path

from eaveluxos import server
from eaveluxos.store import resolve_data_dir

ROOT = Path(__file__).resolve().parent.parent


class Container(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())

    def tearDown(self):
        for k in ("EAVELUXOS_DATA_DIR", "EAVELUXOS_ALLOWED_HOSTS"):
            os.environ.pop(k, None)
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_data_dir_from_environment(self):
        os.environ["EAVELUXOS_DATA_DIR"] = str(self.dir / "vol")
        (self.dir / "vol").mkdir()
        self.assertEqual(resolve_data_dir(self.dir / "app"), self.dir / "vol")

    def test_allowed_hosts_from_environment(self):
        os.environ["EAVELUXOS_ALLOWED_HOSTS"] = " Lights.Home.Arpa , nas.local"
        self.assertEqual(server.env_allowed_hosts(), ["lights.home.arpa", "nas.local"])
        self.assertTrue(server.host_allowed("lights.home.arpa:8787", server.env_allowed_hosts()))
        self.assertFalse(server.host_allowed("evil.example", server.env_allowed_hosts()))

    def test_port_change_refused_in_container(self):
        app = server.App(self.dir, start=False)
        old = server.IN_CONTAINER
        server.IN_CONTAINER = True
        try:
            with self.assertRaises(server.ApiError) as e:
                app.change_port(9000)
            self.assertIn("HOST_PORT", str(e.exception))
            self.assertEqual(server.lan_addresses(), [])
        finally:
            server.IN_CONTAINER = old
            app.store.close()

    def test_image_and_compose_never_run_as_root(self):
        df = (ROOT / "Dockerfile").read_text(encoding="utf-8")
        users = re.findall(r"^USER\s+(\S+)", df, re.M)
        self.assertEqual(users[-1], "10001:10001")
        self.assertIn("EAVELUXOS_DATA_DIR=/data", df)
        compose = (ROOT / "compose.yaml").read_text(encoding="utf-8")
        for needle in ('user: "10001:10001"', "read_only: true", "cap_drop: [ALL]", "no-new-privileges:true",
                       "${BIND_ADDRESS:-127.0.0.1}"):
            self.assertIn(needle, compose)


class Published(unittest.TestCase):
    """4.43.2: an image with every release, for amd64 and arm64."""
    def test_the_release_publishes_it_after_the_downloads(self):
        from tests.test_release_workflow import WF, jobs
        text = WF.read_text(encoding="utf-8")
        j = jobs(text)
        self.assertIn("needs: build", j["container"])
        self.assertIn("needs: container", j["container-tags"])
        for job in ("container", "container-tags"):
            self.assertIn("startsWith(github.ref, 'refs/tags/')", j[job])
            self.assertIn("packages: write", j[job])
            self.assertIn("--password-stdin", j[job], "the token never goes on a command line")
            self.assertNotIn("${{ secrets.GITHUB_TOKEN }}\" |", j[job])
        self.assertIn("ubuntu-24.04-arm", j["container"], "arm64 built on an arm64 machine")
        self.assertIn("${GITHUB_REPOSITORY_OWNER,,}", j["container"], "image names must be lower case")
        self.assertIn('-t "$image:$version" -t "$image:latest"', j["container-tags"])
        self.assertNotIn("packages: write", text.split("\njobs:\n", 1)[0], "only those jobs can push images")

    def test_compose_runs_it_and_says_how_to_update(self):
        compose = (ROOT / "compose.yaml").read_text(encoding="utf-8")
        self.assertIn("image: ghcr.io/thinktank4n6/eaveluxos:${EAVELUXOS_TAG:-latest}", compose)
        self.assertIn("build: .", compose, "--build still builds from source")
        self.assertIn("docker compose pull", compose)
        self.assertIn("# network_mode: host", compose, "offered, never on by default")
        self.assertIn("EAVELUXOS_TAG=latest", (ROOT / "env.example").read_text(encoding="utf-8"))
        self.assertIn('org.opencontainers.image.source="https://github.com/ThinkTank4n6/eaveluxos"',
                      (ROOT / "Dockerfile").read_text(encoding="utf-8"))

    def test_updates_in_a_container_say_pull(self):
        js = (ROOT / "eaveluxos" / "static" / "app.js").read_text(encoding="utf-8")
        self.assertIn("u.container ?", js)
        self.assertIn("<code>docker compose pull</code>", js)
        self.assertIn('"container": os.environ.get("EAVELUXOS_CONTAINER") == "1"',
                      (ROOT / "eaveluxos" / "updates.py").read_text(encoding="utf-8"))

if __name__ == "__main__":
    unittest.main()
