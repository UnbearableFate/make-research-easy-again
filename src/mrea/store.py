"""One bounded directory lock covers open through close, including first publication."""

import fcntl
import os
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

from latticedb import Database, LatticeError

from .graph import Graph

SCHEMA = '1'


@contextmanager
def locked(home, writing):
    fd = os.open(home, os.O_DIRECTORY)
    mode = fcntl.LOCK_EX if writing else fcntl.LOCK_SH
    deadline = time.monotonic() + 10
    try:
        while True:
            try:
                fcntl.flock(fd, mode | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise TimeoutError('Timed out waiting for the research store lock')
                time.sleep(0.025)
        yield
    finally:
        os.close(fd)


@contextmanager
def transaction(home: Path, writing: bool):
    store = home / 'store'
    with locked(home, writing):
        created = not store.exists()
        if created:
            if not writing:
                raise ValueError('No store found. Check MREA_HOME before writing')
            if any(p.name != 'sources.toml' or not p.is_file() for p in home.iterdir()):
                raise ValueError('Refusing to create a store: the directory must be empty except for an optional sources.toml')
        else:
            schema = store / 'schema'
            version = schema.read_text().strip() if schema.is_file() else 'unknown'
            if version != SCHEMA:
                raise ValueError(f'Unsupported store schema {version}; expected {SCHEMA}. No migration performed')
            if not (store / 'graph').is_file() or not (store / 'graph').stat().st_size:
                raise ValueError('Graph file is missing or empty; refusing to rebuild it')

        try:
            if created:
                # Publish only after a successful first transaction and close.
                # A killed initializer must not turn an empty home into an unknown store.
                with tempfile.TemporaryDirectory(dir=home.parent, prefix='.mrea-init-') as tmp:
                    root = Path(tmp)
                    (root / 'schema').write_text(SCHEMA + '\n')
                    with Database(root / 'graph', create=True) as db:
                        db.create_node_property_index('Note', 'id')
                        with db.write() as tx:
                            yield Graph(tx, root), True
                            tx.commit()
                    root.rename(store)
            else:
                with (
                    Database(store / 'graph', read_only=not writing) as db,
                    (db.write() if writing else db.read()) as tx,
                ):
                    yield Graph(tx, store), False
                    if writing:
                        tx.commit()
        except LatticeError as error:
            raise RuntimeError(f'{store}: {error}') from error
