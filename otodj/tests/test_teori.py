"""Hesaplamaların kaynaktaki sayılarla tutarlılığı."""
import numpy as np
import pytest

from otodj import camelot, ordering


@pytest.mark.parametrize("pc,mode,code", [
    (0, "major", "8B"), (9, "minor", "8A"), (7, "major", "9B"), (4, "minor", "9A"),
    (6, "minor", "11A"), (11, "major", "1B"), (8, "minor", "1A"), (5, "major", "7B"),
    (1, "major", "3B"), (10, "minor", "3A"),
])
def test_camelot_kodlari(pc, mode, code):
    assert camelot.camelot_code(pc, mode) == code


def test_camelot_uzaklik():
    assert camelot.camelot_distance("8A", "8A") == 0
    assert camelot.camelot_distance("8A", "9A") == 1
    assert camelot.camelot_distance("8A", "8B") == 1
    assert camelot.camelot_distance("12A", "1A") == 1      # çember
    assert camelot.camelot_distance("8A", "9B") == 2
    assert camelot.camelot_distance("3A", "9A") == 6


def test_ishizaki_rahatsizlik_esikleri():
    # 1.227 hızlanma ve 0.852 yavaşlama aynı rahatsızlık düzeyini (~0.174) verir
    assert ordering.discomfort(1.227) == pytest.approx(0.174, abs=0.001)
    assert ordering.discomfort(0.852) == pytest.approx(0.174, abs=0.001)


def test_ishizaki_bulusma_temposu():
    T, L = ordering.meeting_tempo(120, 128)
    assert T == pytest.approx(124.46, abs=0.05)
    assert L == pytest.approx(0.0284, abs=0.001)
    # yalnız hızlandırma / yalnız yavaşlatma daha rahatsız edicidir
    assert L < ordering.discomfort(128 / 120) and L < ordering.discomfort(120 / 128)
    T2, L2 = ordering.meeting_tempo(110, 140)
    assert T2 == pytest.approx(126.0, abs=0.1)
    assert L2 == pytest.approx(0.111, abs=0.002)


def test_tempo_siniri():
    T, L, ok = ordering.clamp_tempo(124, 128, 0.08)
    assert ok and 124 <= T <= 128
    _, _, ok = ordering.clamp_tempo(100, 128, 0.08)   # 1.28 > 1.08/0.92
    assert not ok


def test_ton_etiketi():
    assert camelot.parse_key_tag("8A") == (9, "minor")
    assert camelot.parse_key_tag("1d") == (0, "major")       # Open Key
    assert camelot.parse_key_tag("Bbm") == (10, "minor")
    assert camelot.parse_key_tag("Db major") == (1, "major")
    assert camelot.parse_key_tag("bilinmiyor") is None


def test_ton_tahmini_profilin_kendisi():
    # şablonun kendisi verilirse doğru tonu bulmalı
    for pc in range(12):
        for mode, prof in (("major", camelot.TEMPLATE_MAJOR), ("minor", camelot.TEMPLATE_MINOR)):
            got_pc, got_mode, conf, _ = camelot.estimate_key(np.roll(prof, pc))
            assert (got_pc, got_mode) == (pc, mode)


def test_enerji_egrisi():
    assert ordering.energy_target(0.0, "isinma") == pytest.approx(2.5)
    assert ordering.energy_target(0.72, "isinma") == pytest.approx(9.0)
    assert ordering.energy_target(1.0, "isinma") == pytest.approx(7.5)
    assert ordering.energy_target(0.5, "sabit") is None
