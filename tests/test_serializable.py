from __future__ import annotations

import dataclasses
import json
from typing import TYPE_CHECKING

import meteorjson
import pytest

from volunteer_recording.serializable import (
    Database,
    MappingDatabase,
    Record,
    Serializable,
    SerializableMutableMapping,
    SerializableMutableSequence,
    SerializableSequence,
)

if TYPE_CHECKING:
    from pathlib import Path


@dataclasses.dataclass
class Item:
    """Test item."""

    name: str
    count: int = 0


class JsonSerializable(Serializable[object]):
    """JSON-serializable."""

    __slots__ = ()


class IntDatabase(Database[int]):
    """Integer database."""

    def deserialize_entry(self, entry: object) -> int:  # noqa: D102
        assert isinstance(entry, str)
        return int(entry)


class ItemMappingDatabase(MappingDatabase[int, Item]):
    """Int to Item database."""

    def deserialize_key(self, key: object) -> int:  # noqa: D102
        assert isinstance(key, str)
        return int(key)

    def deserialize_entry(self, entry: object) -> Item:  # noqa: D102
        assert isinstance(entry, dict)
        return Item(**entry)

    def serialize(self) -> bytes:
        """Return serialized data to write to file."""
        return meteorjson.dumps(
            self.data,
            default=self.serialize_default,
            option=meteorjson.OPT_APPEND_NEWLINE
            | meteorjson.OPT_UTC_Z
            | meteorjson.OPT_NAIVE_UTC
            | meteorjson.OPT_PASSTHROUGH_DATACLASS
            | meteorjson.OPT_NON_STR_KEYS,
        )


@pytest.mark.trio
async def test_serializable_loads_and_writes_json(tmp_path: Path) -> None:
    path = tmp_path / "data.json"
    path.write_text('{"answer": 42}', encoding="utf-8")

    async with JsonSerializable(path) as store:
        assert store.data == {"answer": 42}
        store.data = {"answer": 43}

    assert json.loads(path.read_text(encoding="utf-8")) == {"answer": 43}


@pytest.mark.trio
async def test_serializable_rejects_writing_before_load(
    tmp_path: Path,
) -> None:
    store = JsonSerializable(tmp_path / "data.json")
    with pytest.raises(RuntimeError, match="Not currently loaded"):
        await store.write_file()


@pytest.mark.trio
async def test_serializable_mapping_access_requires_load(
    tmp_path: Path,
) -> None:
    path = tmp_path / "mapping.json"
    path.write_text("{}", encoding="utf-8")
    store: SerializableMutableMapping[str, str] = SerializableMutableMapping(
        path,
    )

    with pytest.raises(RuntimeError, match="Not currently loaded"):
        _ = store["key"]

    async with store:
        store["key"] = "value"
        assert store["key"] == "value"
        assert list(store) == ["key"]
        assert len(store) == 1
        del store["key"]
        assert len(store) == 0


@pytest.mark.trio
async def test_serializable_sequence_access_and_mutation(
    tmp_path: Path,
) -> None:
    path = tmp_path / "items.json"
    path.write_text("[1, 2, 3]", encoding="utf-8")

    async with SerializableMutableSequence[int](path) as items:
        assert items[0] == 1
        assert items[1:] == [2, 3]

        items[0] = 10
        items[1:] = [20, 30]
        items.insert(1, 15)
        del items[-1]

        assert list(items) == [10, 15, 20]

    assert json.loads(path.read_text(encoding="utf-8")) == [10, 15, 20]


@pytest.mark.trio
async def test_database_creates_missing_file_and_supports_records(
    tmp_path: Path,
) -> None:
    path = tmp_path / "nested" / "records.json"

    async with IntDatabase(path) as database:
        assert len(database) == 0
        assert database.add(12) == 0
        assert database.add(34) == 1
        assert database.get(1) == 34
        assert database.get(2) is None
        assert list(database.yield_all_entries()) == [
            Record(0, 12),
            Record(1, 34),
        ]

    assert json.loads(path.read_text(encoding="utf-8")) == [12, 34]


@pytest.mark.trio
async def test_database_filters_entries_by_attributes(tmp_path: Path) -> None:
    path = tmp_path / "records.json"
    path.write_text(
        '[{"name":"Ada","count":1},{"name":"Lin","count":2}]',
        encoding="utf-8",
    )

    class ItemDatabase(Database[Item]):
        def deserialize_entry(self, entry: object) -> Item:
            assert isinstance(entry, dict)
            return Item(**entry)

    async with ItemDatabase(path) as database:
        matches = list(database.yield_entries_by_attributes(count=2))
        assert matches == [Record(1, Item("Lin", 2))]

        # An entry missing an attribute does not match.
        assert (
            list(database.yield_entries_by_attributes(missing="value")) == []
        )


@pytest.mark.trio
async def test_mapping_database_converts_json_keys_and_entries(
    tmp_path: Path,
) -> None:
    path = tmp_path / "mapping.json"
    path.write_text(
        '{"7":{"name":"Ada","count":0}}',
        encoding="utf-8",
    )

    async with ItemMappingDatabase(path) as database:
        assert database[7] == Item("Ada")
        database[8] = Item("Lin", 2)

    assert json.loads(path.read_text(encoding="utf-8")) == {
        "7": {"name": "Ada"},
        "8": {"name": "Lin", "count": 2},
    }


@pytest.mark.trio
async def test_mapping_database_creates_missing_file(tmp_path: Path) -> None:
    path = tmp_path / "nested" / "mapping.json"

    async with ItemMappingDatabase(path) as database:
        assert len(database) == 0
        database[1] = Item("Ada")

    assert json.loads(path.read_text(encoding="utf-8")) == {
        "1": {"name": "Ada"},
    }


@pytest.mark.trio
async def test_serializable_sequence_reads_existing_json(
    tmp_path: Path,
) -> None:
    path = tmp_path / "sequence.json"
    path.write_text('["a", "b"]', encoding="utf-8")

    async with SerializableSequence[str](path) as items:
        assert list(items) == ["a", "b"]
        assert items[-1] == "b"
