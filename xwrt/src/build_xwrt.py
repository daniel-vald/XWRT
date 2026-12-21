"""Sign and verify a local XWRT image using OpenWrt tools."""

import shutil
import subprocess

from build_base import require, run, sha256




def sign(output, secret_key, public_key, certificate, work):
    signature = work / "firmware.sig"
    embedded = work / "firmware.ucert"
    extracted = work / "extracted.ucert"
    unsigned_hash = sha256(output)
    shutil.copyfile(certificate, embedded)
    run("usign", "-S", "-m", output, "-s", secret_key, "-x", signature)
    # ucert's append command returns the boolean result of its write.
    appended = subprocess.run(["ucert", "-A", "-c", embedded, "-x", signature])
    require(appended.returncode in (0, 1) and embedded.stat().st_size > certificate.stat().st_size,
            "ucert did not append the release signature")
    run("fwtool", "-S", embedded, output)
    stripped = work / "unsigned.bin"
    with stripped.open("wb") as stream:
        subprocess.run(["fwtool", "-T", "-s", extracted, output], stdout=stream, check=True)
    require(sha256(stripped) == unsigned_hash, "Unexpected signed payload")
    require(extracted.read_bytes() == embedded.read_bytes(), "Embedded certificate changed")
    run("ucert", "-V", "-p", public_key, "-c", extracted, "-m", stripped)
    with stripped.open("r+b") as stream:
        stream.seek(1024)
        original = stream.read(1)
        stream.seek(1024)
        stream.write(bytes([original[0] ^ 1]))
    invalid = subprocess.run(["ucert", "-V", "-p", public_key, "-c", extracted, "-m", stripped],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    require(invalid.returncode != 0, "Modified firmware was accepted by signature verifier")
