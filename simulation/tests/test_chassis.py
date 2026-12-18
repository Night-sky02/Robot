import json
import math

from robotmax_sim import catalog


def test_chassis_par_defaut_10_ports():
    assert len(catalog.BODY_PORTS) == 10
    assert catalog.BODY_PORTS[1].yaw == math.radians(90)


def test_chassis_personnalise(tmp_path):
    """Recâbler les cartes de port ne demande que de modifier le fichier."""
    data = json.loads(catalog.CHASSIS_FILE.read_text(encoding="utf-8"))
    data["ports"]["1"], data["ports"]["2"] = data["ports"]["2"], data["ports"]["1"]
    f = tmp_path / "chassis.json"
    f.write_text(json.dumps(data), encoding="utf-8")
    ports = catalog.load_body_ports(f)
    assert ports[0] == catalog.BODY_PORTS[1]
    assert ports[1] == catalog.BODY_PORTS[0]
