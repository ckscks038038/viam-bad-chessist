import os
from pathlib import Path


CREDENTIALS_FILE = Path(__file__).with_name("viam_credentials.env")


def load_viam_credentials() -> None:
    if not CREDENTIALS_FILE.exists():
        raise RuntimeError(f"Credentials file not found: {CREDENTIALS_FILE}")

    for raw_line in CREDENTIALS_FILE.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        name, separator, value = line.partition("=")
        if not separator:
            raise RuntimeError(f"Invalid line in {CREDENTIALS_FILE}: {raw_line!r}")

        os.environ.setdefault(name.strip(), value.strip().strip("\"'"))

    for name in ("VIAM_API_KEY", "VIAM_API_KEY_ID"):
        value = os.environ.get(name, "")
        if not value or value.startswith("replace-with-"):
            raise RuntimeError(
                f"Set {name} in {CREDENTIALS_FILE} before running the script."
            )
