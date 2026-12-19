"""Check pcb-002 with KiCad: ERC, DRC with schematic parity, and the key circuit facts."""
import csv
import os
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
RIBBON = ("5V_MCU GND +3V3 GND VBAT_ADC ISENSE GND IN1 IN2 nSLEEP SERVO_MCU nFAULT "
          "HALL_A HALL_B TX RX")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def kohm(text):
    return float(text[:-1]) * (1 if text.endswith("k") else 0.001)


def main():
    cli = os.environ.get("KICAD_CLI", "kicad-cli")
    with tempfile.TemporaryDirectory() as tmp:
        for kind, check, options in [("sch", "erc", []),
                                     ("pcb", "drc", ["--refill-zones", "--schematic-parity"])]:
            report = Path(tmp) / check
            result = subprocess.run([cli, kind, check, *options, "--severity-all", "--exit-code-violations",
                                     "-o", report, HERE / f"power.kicad_{kind}"], cwd=HERE)
            text = report.read_text() if report.exists() else ""
            if result.returncode:
                print(text)
            result.check_returncode()
            require("unconnected" not in text or "Found 0 unconnected" in text, "Unconnected items")
        xml = Path(tmp) / "netlist.xml"
        subprocess.run([cli, "sch", "export", "netlist", "--format", "kicadxml", "-o", xml,
                        HERE / "power.kicad_sch"], cwd=HERE, check=True)
        tree = ET.parse(xml)
    values = {c.get("ref"): c.findtext("value") for c in tree.findall("./components/comp")}
    nodes = {(n.get("ref"), n.get("pin")): net.get("name")
             for net in tree.findall("./nets/net") for n in net.findall("node")}

    def expect(ref, names):
        for pin, net in enumerate(names.split(), 1):
            require(nodes.get((ref, str(pin))) == net, f"Expected {ref}.{pin} on {net}")

    expect("J1", RIBBON)
    expect("J2", "GND VSERVO SERVO_SIG")
    expect("J3", "HALL_A HALL_B +5V GND")
    expect("J4", "GND TX RX")
    # H-bridge: high side drains on the battery, low side sources on the shunt
    for ref, gate, source, drain in [("Q1", "GH1", "OUTA", "VBAT"), ("Q2", "GL1", "SRC", "OUTA"),
                                     ("Q3", "GH2", "OUTB", "VBAT"), ("Q4", "GL2", "SRC", "OUTB")]:
        require([nodes[ref, p] for p in "12345"] == [source] * 3 + [gate, drain], f"{ref} wiring")
    # zero-ohm ties: SH1/SH2 to the outputs, Kelvin sense pair to the shunt, VM to the battery
    for ref, a, b in [("R17", "VBAT", "VM"), ("R18", "SHA", "OUTA"), ("R19", "OUTB", "SHB"),
                      ("R20", "SNS", "SRC"), ("R21", "GND", "SNSN")]:
        require(values[ref] == "0" and (nodes[ref, "1"], nodes[ref, "2"]) == (a, b), f"{ref} tie")
    require([nodes["U1", p] for p in ("1", "18", "20", "21", "23")] == ["VM", "SHA", "SNSN", "SNS", "SHB"], "U1 ties")
    vref = 3.3 * (kohm(values["R9"]) + kohm(values["R10"])) / (kohm(values["R8"]) + kohm(values["R9"]) + kohm(values["R10"]))
    limit = (vref - 0.05) / (20 * float(values["R1"].split("m")[0]) / 1000)
    require(19 < limit < 21, f"Current limit {limit:.1f} A")
    adj = 1 / (1 / kohm(values["R3"]) + 1 / kohm(values["R4"]))
    servo = 1.25 * (1 + adj / (float(values["R2"]) / 1000))
    require(5.3 < servo < 6.1, f"Servo rail {servo:.2f} V")
    ratio = 1 + kohm(values["R5"]) / kohm(values["R6"])
    with (HERE / "bom.csv").open() as f:
        refs = {r for row in csv.DictReader(f) for r in row["References"].split()}
    require(refs == {r for r in values if not r.startswith("H")}, "BOM coverage mismatch")
    print(f"ERC, DRC and parity clean. Current limit {limit:.1f} A, servo rail {servo:.2f} V, "
          f"battery divider {ratio:g}x")


if __name__ == "__main__":
    main()
