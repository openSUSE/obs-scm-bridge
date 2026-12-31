import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def _git(cwd, *args):
    subprocess.run(
        ["git"] + list(args),
        cwd=str(cwd),
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        universal_newlines=True,
    )


def test_manifest_submodule_packages(tmp_path):
    subrepo = tmp_path / "subrepo"
    subrepo.mkdir()
    _git(subrepo, "init", "-q", "-b", "main")
    _git(subrepo, "config", "user.email", "test@example.com")
    _git(subrepo, "config", "user.name", "Test")
    for name in ("package3", "package4"):
        (subrepo / name).mkdir()
        (subrepo / name / (name + ".spec")).write_text("")
    _git(subrepo, "add", ".")
    _git(subrepo, "commit", "-qm", "sub packages")
    subrev = subprocess.check_output(
        ["git", "-C", str(subrepo), "rev-parse", "HEAD"],
        universal_newlines=True,
    ).strip()

    repo = tmp_path / "main"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test")
    for name in ("package1", "package2"):
        (repo / name).mkdir()
        (repo / name / (name + ".spec")).write_text("")
    _git(repo, "add", ".")
    _git(repo, "commit", "-qm", "root packages")
    _git(
        repo,
        "-c",
        "protocol.file.allow=always",
        "submodule",
        "add",
        "-q",
        "../subrepo",
        "submodule1",
    )
    (repo / "_manifest").write_text("subdirectories:\n  - submodule1\n")
    _git(repo, "add", "_manifest", ".gitmodules", "submodule1")
    _git(repo, "commit", "-qm", "manifest")

    outdir = tmp_path / "out"
    script = Path(__file__).resolve().parent.parent / "obs_scm_bridge"
    env = os.environ.copy()
    env["SCM_BRIDGE_TESTCASE"] = "1"
    env["GIT_CONFIG_COUNT"] = "1"
    env["GIT_CONFIG_KEY_0"] = "protocol.file.allow"
    env["GIT_CONFIG_VALUE_0"] = "always"
    subprocess.run(
        [
            sys.executable,
            str(script),
            "--outdir",
            str(outdir),
            "--url",
            repo.as_uri(),
            "--projectmode",
            "1",
        ],
        check=True,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        universal_newlines=True,
    )

    assert (outdir / "package1.xml").exists()
    assert (outdir / "package2.xml").exists()
    for name in ("package3", "package4"):
        pkg_meta = ET.fromstring((outdir / (name + ".xml")).read_text())
        assert pkg_meta.attrib["name"] == name
        scm_sync = pkg_meta.findall("scmsync")
        assert len(scm_sync) == 1
        assert scm_sync[0].text == subrepo.as_uri() + "?subdir=" + name + "#" + subrev
        assert (outdir / (name + ".info")).read_text().strip() == subrev
