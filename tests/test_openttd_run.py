from ottd_scengen.openttd_run import _towns_nut, _pkt, _s
from ottd_scengen.towns import Town


def test_towns_nut_escapes_and_formats():
    nut = _towns_nut([Town('Lipník "nad" Bečvou', 640, False, 0.25, 0.5)])
    assert nut.startswith("TOWNS <- [")
    assert '"Lipník \\"nad\\" Bečvou", 640, false, 0.500000, 0.250000' in nut


def test_admin_packet_framing():
    p = _pkt(5, _s("save x"))
    assert p[:2] == (len(p)).to_bytes(2, "little") and p[2] == 5 and p.endswith(b"save x\0")
