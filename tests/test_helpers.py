"""
Test of module pytrms.helpers

"""
import io
import logging

import pytest

from pytrms.helpers import (
        dump_transmission_txt,
        parse_presets_directory,
        vmr_rate,
    )


def test_dump_transmission_txt_uses_dos_line_endings():
    raw_file = io.BytesIO()
    fp = io.TextIOWrapper(raw_file, newline='\r\n')

    dump_transmission_txt(fp, [21, 22.5], [0.1, 1])
    fp.flush()

    assert raw_file.getvalue() == (
        b'21.000000\t22.500000\r\n'
        b'0.100000\t1.000000\r\n'
    )


def test_parse_presets_directory(tmp_path):
    (tmp_path / '01_N2x.csv').write_text(
        'ParaIdName;DataType;ServerName;Index;Value;Use\n'
        'PrimionIdx;;;-1;0;1\n'
        'DPS_Pdrift_Ctrl_Val;;;-1;2.3;1\n'
        'DPS_Pdrift_Ctrl_OnOff;;;-1;True;1\n'
        'Disabled;;;-1;42;0\n',
        encoding='utf-8',
    )
    (tmp_path / '00_H3O+.csv').write_text(
        'ParaIdName;DataType;ServerName;Index;Value;Use\n'
        'TransmissionIdx;;;-1;6;1\n',
        encoding='utf-8',
    )
    (tmp_path / 'notes.csv').write_text('not a preset', encoding='utf-8')

    presets = parse_presets_directory(tmp_path)

    assert [name for name, _ in presets.values()] == ['H3O+', 'N2x']
    n2x_values = presets[1][1]
    assert {key.name: value for key, value in n2x_values.items()} == {
        'PrimionIdx': 0,
        'DPS_Pdrift_Ctrl_Val': 2.3,
        'DPS_Pdrift_Ctrl_OnOff': True,
    }


def test_vmr_rate_calculation_has_not_changed():
    # values computed in v1.0.2
    # these are not tested against aspect
    # although the calculation is copied from there:
    assert 117138.5614525661  == vmr_rate(u_drift=300, p_drift=2.3, T_drift_degC=80.0, drift_tube_length_cm=9.3)
    assert 125570.02935549847 == vmr_rate(u_drift=456, p_drift=2.7, T_drift_degC=75.0, drift_tube_length_cm=9.3)
    assert 203800.9352403277  == vmr_rate(u_drift=456, p_drift=2.7, T_drift_degC=75.0, drift_tube_length_cm=7.3)

