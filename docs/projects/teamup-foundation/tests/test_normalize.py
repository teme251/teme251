"""Tests prove the normalization rules (R2, R3). Run: pytest -q"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.normalize.agent_id import normalize_agent_id, country_from_report
from src.normalize.location import load_mnemonic_map, resolve_location


def test_us_zero_pads_to_six():
    assert normalize_agent_id("12345", "US") == "012345"


def test_canada_gets_c_prefix():
    assert normalize_agent_id("12345", "CA") == "C12345"


def test_idempotent_on_already_normalized():
    assert normalize_agent_id("012345", "US") == "012345"
    assert normalize_agent_id("C12345", "CA") == "C12345"


def test_same_five_digits_distinguished_by_country():
    assert normalize_agent_id("12345", "US") != normalize_agent_id("12345", "CA")


def test_medallia_country_from_report():
    assert country_from_report("canada_p05") == "CA"
    assert country_from_report("us_p05") == "US"


def test_airport_shares_mnemonic():
    m = load_mnemonic_map(Path(__file__).resolve().parents[1] / "reference" / "location_mnemonic_map.csv")
    assert resolve_location("SMP-AIR", m)[0] == "SAMPLE_AIRPORT"


def test_local_market_three_mnemonics_one_location():
    m = load_mnemonic_map(Path(__file__).resolve().parents[1] / "reference" / "location_mnemonic_map.csv")
    assert resolve_location("SMP-CITY-A", m)[0] == resolve_location("SMP-CITY-B", m)[0] == "SAMPLE_CITY"


def test_unmapped_is_flagged_not_dropped():
    m = load_mnemonic_map(Path(__file__).resolve().parents[1] / "reference" / "location_mnemonic_map.csv")
    assert resolve_location("SMP-UNKNOWN", m)[3] == "unmapped_location"
