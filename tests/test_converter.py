"""
Integration tests for the converter
"""

from types import SimpleNamespace

import pytest
import responses
from tvtv2xmltv.config import Config
from tvtv2xmltv.converter import TVTVConverter

PROVIDERS_URL = (
    "https://tvlistings.gracenote.com/gapzap_webapi/api/Providers/"
    "getPostalCodeProviders/USA/12345/gapzap/en"
)
GRID_URL = "https://tvlistings.gracenote.com/api/grid"


@pytest.fixture
def test_config():
    """Create a test configuration"""
    config = Config()
    config.lineup_id = "12345_OTA"
    config.lineups = ["12345_OTA"]
    config.days = 1
    config.output_file = "/tmp/test_xmltv.xml"
    return config


@responses.activate
def test_converter_full_flow(test_config, monkeypatch):
    """Test full conversion flow"""
    monkeypatch.setattr("tvtv2xmltv.gracenote_client.time.sleep", lambda seconds: None)
    responses.add(
        responses.GET,
        PROVIDERS_URL,
        json={
            "Providers": [
                {
                    "type": "OTA",
                    "device": "",
                    "lineupId": "USA-lineupId-DEFAULT",
                    "headendId": "lineupId",
                    "postalCode": "12345",
                }
            ]
        },
        status=200,
    )

    grid_data = {
        "channels": [
            {
                "callSign": "WABC",
                "channelId": "12345",
                "channelNo": "2.1",
                "thumbnail": "//example.com/logo.png",
                "events": [
                    {
                        "startTime": "2023-05-23T20:00:00Z",
                        "duration": "30",
                        "filter": ["filter-news"],
                        "flag": ["New"],
                        "tags": [],
                        "program": {
                            "title": "Test Show",
                            "id": "PR123",
                            "tmsId": "PR123",
                            "episodeTitle": "Test Episode",
                        },
                    }
                ],
            }
        ]
    }

    responses.add(responses.GET, GRID_URL, json=grid_data, status=200)

    converter = TVTVConverter(test_config)
    result_dict = converter.convert()

    # Result should be a dict with lineup_id as key
    assert isinstance(result_dict, dict)
    assert "12345_OTA" in result_dict

    result = result_dict["12345_OTA"]
    assert '<?xml version="1.0" encoding="UTF-8"?>' in result
    assert '<channel id="2.1">' in result
    assert "WABC" in result
    assert "</tv>" in result

    # Check stats
    stats = converter.get_stats("12345_OTA")
    assert stats is not None
    assert stats["channels"] == 1
    assert stats["days"] == 1
    assert stats["programs"] == 4
    assert stats["lineup_id"] == "12345_OTA"
    assert stats["start_date"] == "2023-05-23"
    assert stats["end_date"] == "2023-05-23"
    assert stats["date_range"] == "2023-05-23"
    assert stats["dates"] == ["2023-05-23"]
    assert stats["last_refreshed"] is not None


@responses.activate
def test_converter_save_to_file_populates_stats(test_config, tmp_path, monkeypatch):
    """Test that save_to_file populates file_path, file_size_bytes, and file_size_human in stats"""
    monkeypatch.setattr("tvtv2xmltv.gracenote_client.time.sleep", lambda seconds: None)
    responses.add(
        responses.GET,
        PROVIDERS_URL,
        json={
            "Providers": [
                {
                    "type": "OTA",
                    "device": "",
                    "lineupId": "USA-lineupId-DEFAULT",
                    "headendId": "lineupId",
                    "postalCode": "12345",
                }
            ]
        },
        status=200,
    )
    grid_data = {
        "channels": [
            {
                "callSign": "WABC",
                "channelId": "12345",
                "channelNo": "2.1",
                "thumbnail": "//example.com/logo.png",
                "events": [
                    {
                        "startTime": "2023-05-23T20:00:00Z",
                        "duration": "30",
                        "filter": [],
                        "flag": [],
                        "tags": [],
                        "program": {
                            "title": "Test Show",
                            "id": "PR123",
                        },
                    }
                ],
            }
        ]
    }
    responses.add(responses.GET, GRID_URL, json=grid_data, status=200)

    out_file = str(tmp_path / "saved_guide.xml")
    converter = TVTVConverter(test_config)
    saved_files = converter.save_to_file(out_file)

    assert len(saved_files) == 1
    stats = converter.get_stats("12345_OTA")
    assert stats["file_path"] == out_file
    assert stats["file_size_bytes"] > 0
    assert stats["file_size_human"] != "N/A"
    assert stats["channels"] == 1
    assert stats["days"] == 1
    assert stats["programs"] == 4
    assert converter.get_stats() == converter.stats


@pytest.fixture
def mock_config(monkeypatch):
    """Configuration that uses the bundled fixtures through MockTVTVClient"""
    monkeypatch.setattr("tvtv2xmltv.mock_client.time.sleep", lambda seconds: None)
    config = Config()
    config.timezone = "America/Phoenix"
    config.stream_base_url = None
    config.external_url = "http://example.test"
    config.lineups = ["85142_OTA"]
    config.lineup_id = "85142_OTA"
    config.days = 1
    config.mock_mode = True
    return config


class StubClient:
    """Minimal client returning canned lineup and grid data"""

    def __init__(self, lineup, grid_by_call):
        self.lineup = lineup
        self.grid_by_call = list(grid_by_call)
        self.grid_calls = []

    def get_lineup_channels(self):
        return self.lineup

    def get_grid_data(self, start_time, end_time, channels):
        self.grid_calls.append((start_time, end_time, channels))
        return self.grid_by_call.pop(0)


def test_convert_lineup_mock_mode_uses_fixtures(mock_config):
    """Mock mode reads fixture files and records stats from them"""
    converter = TVTVConverter(mock_config)
    xml = converter.convert_lineup("85142_OTA")

    assert '<channel id="2.1">' in xml
    assert "KAET" in xml
    assert "PBS NewsHour" in xml
    assert 'source-info-url="http://example.test/85142_OTA.xml"' in xml

    stats = converter.get_stats("85142_OTA")
    assert stats["channels"] == 6
    assert stats["programs"] == 2
    assert stats["dates"] == ["2025-12-28"]
    assert stats["date_range"] == "2025-12-28"
    assert stats["days_requested"] == 1
    assert stats["file_path"] is None
    assert stats["file_size_human"] == "N/A"


def test_convert_lineup_missing_fixture_raises(mock_config):
    """An empty lineup response is reported as a fetch failure"""
    converter = TVTVConverter(mock_config)
    with pytest.raises(ValueError, match="Failed to fetch lineup data for 99999_NONE"):
        converter.convert_lineup("99999_NONE")
    assert converter.get_stats("99999_NONE") is None


def test_convert_lineup_without_station_ids_raises(mock_config, monkeypatch):
    """Lineup entries without stationId (or not dicts) are rejected"""
    stub = StubClient([{"channelNumber": "2.1"}, "garbage", None], [])
    monkeypatch.setattr("tvtv2xmltv.converter.MockTVTVClient", lambda lineup_id: stub)
    converter = TVTVConverter(mock_config)
    with pytest.raises(ValueError, match="No valid stationId"):
        converter.convert_lineup("85142_OTA")
    assert stub.grid_calls == []


def test_convert_lineup_skips_empty_days_and_passes_valid_station_ids(mock_config, monkeypatch):
    """Days with no listings are dropped; only valid stationIds are queried"""
    lineup = [
        {"channelNumber": "2.1", "stationId": 10212, "stationCallSign": "KAET", "logo": ""},
        # No stationId: still listed as a channel, but never queried for grid data
        {"channelNumber": "3.1", "stationCallSign": "KTVK", "logo": ""},
    ]
    day_two = [
        [
            {
                "programId": "EP1",
                "title": "Show",
                "startTime": "2025-12-29T20:00:00.000Z",
                "duration": 1800,
                "runTime": 30,
            }
        ]
    ]
    stub = StubClient(lineup, [[], day_two, None])
    monkeypatch.setattr("tvtv2xmltv.converter.MockTVTVClient", lambda lineup_id: stub)
    mock_config.days = 3

    converter = TVTVConverter(mock_config)
    converter.convert_lineup("85142_OTA")

    assert len(stub.grid_calls) == 3
    assert all(call[2] == [10212] for call in stub.grid_calls)
    for start_time, end_time, _ in stub.grid_calls:
        assert start_time.endswith("T04:00:00.000Z")
        assert end_time.endswith("T03:59:00.000Z")

    stats = converter.get_stats("85142_OTA")
    assert stats["channels"] == 2
    assert stats["programs"] == 1
    assert stats["days"] == 1
    assert stats["dates"] == ["2025-12-29"]


def test_calculate_stats_multi_day_range(mock_config):
    """Date range spans days, using local dates rather than UTC ones"""
    converter = TVTVConverter(mock_config)
    listings_by_day = [
        [
            [
                # 2025-12-28 06:00Z is 2025-12-27 23:00 in America/Phoenix
                {"startTime": "2025-12-28T06:00:00Z"},
                {"startTime": "2025-12-28T20:00:00Z"},
                {"title": "no start time"},
            ]
        ],
        # Full timestamp is invalid but the date prefix is usable
        [[{"startTime": "2025-12-30Tnot-a-time"}]],
    ]

    stats = converter._calculate_stats("L1", [{"stationId": 1}], listings_by_day)

    assert stats["programs"] == 4
    assert stats["channels"] == 1
    assert stats["dates"] == ["2025-12-27", "2025-12-28", "2025-12-30"]
    assert stats["days"] == 3
    assert stats["start_date"] == "2025-12-27"
    assert stats["end_date"] == "2025-12-30"
    assert stats["date_range"] == "2025-12-27 to 2025-12-30"


def test_calculate_stats_skips_unparseable_start_time(mock_config):
    """A start time with no usable date counts as a program but not as a day"""
    converter = TVTVConverter(mock_config)
    listings_by_day = [[[{"startTime": "2025-12-28T20:00:00Z"}, {"startTime": "garbage-value"}]]]

    stats = converter._calculate_stats("L1", [{"stationId": 1}], listings_by_day)

    assert stats["programs"] == 2
    assert stats["dates"] == ["2025-12-28"]
    assert stats["days"] == 1
    assert stats["end_date"] == "2025-12-28"
    assert stats["date_range"] == "2025-12-28"


def test_calculate_stats_only_unparseable_start_times(mock_config):
    """With no usable dates at all, the range is N/A"""
    converter = TVTVConverter(mock_config)
    stats = converter._calculate_stats("L1", [{"stationId": 1}], [[[{"startTime": "garbage"}]]])

    assert stats["programs"] == 1
    assert stats["days"] == 0
    assert stats["dates"] == []
    assert stats["date_range"] == "N/A"


def test_calculate_stats_no_listings(mock_config):
    """No listings and no lineup gives empty stats with N/A range"""
    converter = TVTVConverter(mock_config)
    stats = converter._calculate_stats("L1", None, [])
    assert stats["channels"] == 0
    assert stats["programs"] == 0
    assert stats["days"] == 0
    assert stats["start_date"] is None
    assert stats["end_date"] is None
    assert stats["date_range"] == "N/A"
    assert stats["dates"] == []


def test_convert_multiple_lineups_waits_between_lineups(mock_config, monkeypatch):
    """A delay is inserted between lineups but not before the first one"""
    sleeps = []
    # Replace only the converter's reference to the time module, so the
    # mock client's simulated network delays are not recorded here.
    monkeypatch.setattr("tvtv2xmltv.converter.time", SimpleNamespace(sleep=sleeps.append))
    mock_config.lineups = ["85142_OTA", "85142_AZ02490"]

    converter = TVTVConverter(mock_config)
    results = converter.convert()

    assert list(results) == ["85142_OTA", "85142_AZ02490"]
    assert sleeps == [3]
    assert converter.get_stats("85142_AZ02490")["channels"] == 4
    assert set(converter.get_stats()) == {"85142_OTA", "85142_AZ02490"}


def test_save_to_file_multiple_lineups_writes_one_file_each(mock_config, monkeypatch, tmp_path):
    """With several lineups, each is written to <lineup_id>.xml next to config.output_file"""
    monkeypatch.setattr("tvtv2xmltv.converter.time.sleep", lambda seconds: None)
    out_dir = tmp_path / "data"
    out_dir.mkdir()
    cwd_dir = tmp_path / "cwd"
    cwd_dir.mkdir()
    monkeypatch.chdir(cwd_dir)
    mock_config.output_file = str(out_dir / "xmltv.xml")
    mock_config.lineups = ["85142_OTA", "85142_AZ02490"]

    converter = TVTVConverter(mock_config)
    saved = converter.save_to_file("ignored.xml")

    expected = [str(out_dir / "85142_OTA.xml"), str(out_dir / "85142_AZ02490.xml")]
    assert saved == expected
    assert not (out_dir / "ignored.xml").exists()
    assert not (cwd_dir / "ignored.xml").exists()
    for lineup_id, path in zip(mock_config.lineups, expected):
        assert not (cwd_dir / f"{lineup_id}.xml").exists()
        content = (out_dir / f"{lineup_id}.xml").read_bytes()
        assert content.startswith(b'<?xml version="1.0" encoding="UTF-8"?>')
        assert f'source-info-url="http://example.test/{lineup_id}.xml"'.encode() in content
        stats = converter.get_stats(lineup_id)
        assert stats["file_path"] == path
        assert stats["file_size_bytes"] == len(content)
        assert stats["file_size_human"].endswith("KB")


def test_save_to_file_single_lineup_defaults_to_config_output(mock_config, monkeypatch, tmp_path):
    """Without a filename, a single lineup is saved to config.output_file"""
    monkeypatch.chdir(tmp_path)
    mock_config.output_file = "guide.xml"

    converter = TVTVConverter(mock_config)
    saved = converter.save_to_file()

    assert saved == [str(tmp_path / "guide.xml")]
    assert (tmp_path / "guide.xml").exists()
    assert converter.get_stats("85142_OTA")["file_path"] == str(tmp_path / "guide.xml")


def test_format_file_size():
    """Test human-readable file size formatting"""
    from tvtv2xmltv.converter import format_file_size

    assert format_file_size(None) == "N/A"
    assert format_file_size(500) == "500 B"
    assert format_file_size(1024) == "1.0 KB"
    assert format_file_size(1536) == "1.5 KB"
    assert format_file_size(1048576) == "1.0 MB"
    assert format_file_size(1073741824) == "1.0 GB"
