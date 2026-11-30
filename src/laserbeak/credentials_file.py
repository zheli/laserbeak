from __future__ import annotations

import json
import re
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import TypedDict

_COOKIE_VALUE = re.compile(r"[\x21-\x3A\x3C-\x7E]+")


class CredentialFileError(ValueError):
    pass


class SavedCredentials(TypedDict):
    authToken: str
    ct0: str


def _validate(auth_token: object, ct0: object) -> SavedCredentials:
    if (
        not isinstance(auth_token, str)
        or not _COOKIE_VALUE.fullmatch(auth_token)
        or not isinstance(ct0, str)
        or not _COOKIE_VALUE.fullmatch(ct0)
    ):
        raise CredentialFileError("Expected non-empty authToken and ct0 without whitespace or semicolons.")
    return {"authToken": auth_token, "ct0": ct0}


def read_credentials_file(path: Path) -> SavedCredentials:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        raise CredentialFileError("Invalid JSON in credentials file.") from None
    except OSError:
        raise CredentialFileError("Cannot read credentials file.") from None

    if not isinstance(data, dict):
        raise CredentialFileError("Expected a JSON object with authToken and ct0.")
    return _validate(data.get("authToken"), data.get("ct0"))


def write_credentials_file(path: Path, auth_token: str, ct0: str) -> None:
    data = _validate(auth_token, ct0)
    temporary: Path | None = None
    try:
        with NamedTemporaryFile(mode="w", dir=path.parent, encoding="utf-8", delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(data, stream, indent=2)
            stream.write("\n")
        path.hardlink_to(temporary)
    except FileExistsError:
        raise CredentialFileError("Credentials file already exists. Choose a new destination.") from None
    except OSError:
        raise CredentialFileError("Cannot write credentials file. Choose an existing, writable directory.") from None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
