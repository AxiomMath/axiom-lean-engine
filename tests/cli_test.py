"""CLI file encodings must not depend on the system locale."""

from argparse import Namespace
from collections.abc import Iterator
from functools import partial, partialmethod
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from axle.cli.main import (
    build_request_kwargs,
    handle_multiple_files_output,
    read_file_or_stdin,
    run_command,
)
from axle.endpoints import ENDPOINTS


@pytest.fixture(autouse=True)
def non_utf8_defaults() -> Iterator[None]:
    # Simulate Windows defaults even on UTF-8 hosts. Explicit encodings take precedence.
    with (
        patch.object(Path, "read_text", partialmethod(Path.read_text, encoding="cp1252")),
        patch.object(Path, "write_text", partialmethod(Path.write_text, encoding="cp1252")),
        patch("axle.cli.main.open", partial(open, encoding="cp1252"), create=True),
    ):
        yield


def test_read_lean_file(tmp_path: Path) -> None:
    source = tmp_path / "example.lean"
    source.write_bytes("def f : ℕ → ℕ := id".encode())
    assert read_file_or_stdin(str(source)) == "def f : ℕ → ℕ := id"


def test_read_declarations_file(tmp_path: Path) -> None:
    path = tmp_path / "names.json"
    path.write_bytes('{"α": "β"}'.encode())
    args = Namespace(declarations_file=str(path))
    kwargs = build_request_kwargs(args, "rename", ENDPOINTS["rename"])
    assert kwargs["declarations"] == {"α": "β"}


async def test_write_lean_file(tmp_path: Path) -> None:
    output = tmp_path / "result.lean"
    args = Namespace(command="rename", url=None, json=False, output=str(output))
    with patch("axle.cli.main.AxleClient") as client:
        client.return_value.__aenter__.return_value.run_one = AsyncMock(
            return_value={"content": "def β := 1"}
        )
        assert await run_command(args) == 0
    assert output.read_bytes() == "def β := 1".encode()


def test_write_multiple_lean_files(tmp_path: Path) -> None:
    result = {"documents": ["def α := 1", "def β := 2"]}
    assert handle_multiple_files_output(result, Namespace(output_dir=tmp_path), {}) == 0
    assert (tmp_path / "output_0.lean").read_bytes() == "def α := 1".encode()
    assert (tmp_path / "output_1.lean").read_bytes() == "def β := 2".encode()
