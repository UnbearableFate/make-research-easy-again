"""Small, explicit, content-addressed attachments. Never follow the original on read."""

import os
import tempfile
from hashlib import blake2b
from pathlib import Path

LIMIT = 4 * 1024 * 1024


def small(data: bytes, source: str) -> bytes:
    if len(data) > LIMIT:
        raise ValueError(f"{source}: exceeds 4 MiB; attach a small manifest instead")
    return data


def local(name: str) -> tuple[str, bytes]:
    path = Path(name).absolute()
    if not path.is_file():
        raise ValueError(f"Not a regular file: {path}")
    with path.open('rb') as f:
        return str(path), small(f.read(LIMIT + 1), name)


def digest(data: bytes) -> str:
    return blake2b(data, digest_size=32).hexdigest()


def save(root: Path, source: str, data: bytes) -> dict:
    key = digest(data)
    target = root / key
    root.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=root) as tmp:
        tmp.write(data)
        tmp.flush()
        os.fsync(tmp.fileno())
        try:
            os.link(tmp.name, target)
        except FileExistsError:
            if target.read_bytes() != data:
                raise ValueError(f"Existing snapshot is corrupt: {target}")
    fd = os.open(root, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return {'source': source, 'object': key}


def load(root: Path, ref: dict) -> dict:
    path = root / ref['object']
    result = dict(ref, path=str(path))
    try:
        with path.open('rb') as f:
            data = f.read(LIMIT + 1)
        if digest(data) != ref['object']:
            result['error'] = 'Corrupt attachment: BLAKE2b checksum mismatch'
        else:
            try:
                result['content'] = data.decode()
            except UnicodeDecodeError:
                result['binary'] = True
    except OSError as exc:
        result['error'] = f'Cannot read attachment: {exc}'
    return result
