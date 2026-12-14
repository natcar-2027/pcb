"""Check the released carrier against KiCad, car CAD and Teensy firmware."""

import argparse
import csv
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_geometry(car):
    sys.path.insert(0, str(car))
    from cad.params import MAIN_PCB, PCB_T
    from sim.pcb import _find, _get, _outline, _sexpr, _xy, load_kicad_pcb

    board = HERE / "carrier.kicad_pcb"
    model = load_kicad_pcb(board)
    for field, expected in [("width", MAIN_PCB["lx"]), ("height", MAIN_PCB["ly"]),
                            ("thickness", PCB_T)]:
        require(math.isclose(model[field] * 1000, expected), f"CAD mismatch in {field}")
    require(model["zones"] == 2 and model["segments"], "Missing planes or tracks")
    root = _sexpr(board.read_text())
    x0, y0, w, h = _outline(root)
    holes = set()
    for fp in _find(root, "footprint"):
        x, y = _xy(fp, "at")
        for pad in _find(fp, "pad"):
            if pad[2] == "np_thru_hole":
                require(_xy(pad, "at") == (0, 0) and float(_get(pad, "drill")[0]) == 3.2,
                        "Expected centred 3.2 mm clearance holes")
                holes.add((round(x - x0 - w*500, 4), round(y - y0 - h*500, 4)))
    expected = {(sx * MAIN_PCB["hx"]/2, sy * MAIN_PCB["hy"]/2)
                for sx in (-1, 1) for sy in (-1, 1)}
    require(holes == expected, f"Mounting pattern mismatch {holes}")
    print(f"CAD and sim import OK, {len(model['segments'])} trace segments")


def check_circuit(xml, car):
    values = {c.get("ref"): c.findtext("value") for c in xml.findall("./components/comp")}
    nodes = {(n.get("ref"), int(n.get("pin"))): net.get("name").lstrip("/")
             for net in xml.findall("./nets/net") for n in net.findall("node")}
    with (HERE / "bom.csv").open() as f:
        fitted = set()
        for row in csv.DictReader(f):
            if row["References"] in ("U1 sockets", "JP1 shunt"):
                continue
            refs = row["References"].split()
            require(len(refs) == int(row["Quantity"]), f"Bad quantity for {refs}")
            specs = row["Value"].split(" / ")
            if len(specs) == 1:
                specs *= len(refs)
            for ref, val in zip(refs, specs, strict=True):
                require(values[ref] == val, f"BOM mismatch for {ref}")
                fitted.add(ref)
    require(fitted == {r for r in values if not r.startswith("H")}, "BOM coverage mismatch")

    def expect(ref, names):
        for pin, net in enumerate(names.split(), 1):
            require(nodes.get((ref, pin)) == net, f"Expected {ref}.{pin} on {net}")

    expect("J1", "GND REG_5V BAT_SENSE")
    expect("JP1", "VIN REG_5V")
    expect("J2", "GND 3V3 AO_FAR CLK_FAR SI_FAR")
    expect("J3", "GND 3V3 AO_NEAR CLK_NEAR SI_NEAR")
    expect("J4", "GND IN1 nSLEEP nFAULT IN2 SO")
    expect("J5", "GND SERVO")
    expect("J6", "HALL_A HALL_B 3V3 GND")
    for i, pair in enumerate(["BAT_SENSE ADC_BAT", "GND ADC_BAT", "ADC_SO SO", "ADC_SO GND",
                              "CLK_FAR CAM_CLK", "CAM_CLK CLK_NEAR", "ADC_FAR AO_FAR",
                              "ADC_NEAR AO_NEAR", "GND nSLEEP", "nFAULT 3V3", "PWM SERVO",
                              "HALL_A 3V3", "HALL_B 3V3"], 1):
        expect(f"R{i}", pair)

    require(values["R1"] == "33k" and values["R2"] == "10k", "Battery divider mismatch")
    if car is None:
        print("BOM, harnesses and divider OK. Use --car for firmware and CAD checks.")
        return
    src = car / "firmware/teensy/src"
    defines = dict(re.findall(r"#define PIN_(\w+)\s+(\w+)", (src / "pins.h").read_text()))
    # From the PJRC top view, numbered down each physical socket from USB to SD.
    sockets = ("GND 0 1 2 3 4 5 6 7 8 9 10 11 12 3V3 24 25 26 27 28 29 30 31 32 "
               "VIN GND 3V3 23 22 21 20 19 18 A3 A2 A1 A0 13 GND 41 40 39 38 37 36 35 34 33")
    pinmap = dict(enumerate(sockets.split(), 1))
    for pad, fn in pinmap.items():
        if fn in ("VIN", "3V3", "GND"):
            require(nodes["U1", pad] == fn, f"Power pin U1.{pad}")
    signals = dict(CAM_CLK="CAM_CLK", CAM_SI_NEAR="SI_NEAR", CAM_SI_FAR="SI_FAR",
                   CAM_AO_NEAR="ADC_NEAR", CAM_AO_FAR="ADC_FAR", DRV_IN1="IN1", DRV_IN2="IN2",
                   DRV_NSLEEP="nSLEEP", DRV_NFAULT="nFAULT", DRV_SO="ADC_SO", SERVO="PWM",
                   HALL_A="HALL_A", HALL_B="HALL_B", VBAT="ADC_BAT")
    for name, net in signals.items():
        actual = [pinmap[p] for (r, p), n in nodes.items() if r == "U1" and n == net]
        require(actual == [defines[name]], f"PIN_{name} mismatch on {net}")
    scale = float(re.search(r"VBAT_DIVIDER\s*=\s*([\d.]+)", (src / "main.cpp").read_text())[1])
    require(values["R1"].endswith("k") and values["R2"].endswith("k"), "Expected kΩ divider")
    ratio = 1 + float(values["R1"][:-1]) / float(values["R2"][:-1])
    require(math.isclose(scale, ratio), "Firmware divider ratio mismatch")
    print(f"BOM, harnesses, {len(signals)} firmware signals and {ratio:g}x divider OK")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--car", type=Path, help="Path to the simulator repository's car directory")
    args = parser.parse_args()
    cli = os.environ.get("KICAD_CLI", "kicad-cli")
    with tempfile.TemporaryDirectory() as tmp:
        for kind, check, options in [("sch", "erc", []),
                                     ("pcb", "drc", ["--refill-zones", "--schematic-parity"])]:
            report = Path(tmp) / check
            result = subprocess.run([cli, kind, check, *options, "--exit-code-violations",
                                     "-o", report, HERE / f"carrier.kicad_{kind}"], cwd=HERE)
            if result.returncode and report.exists():
                print(report.read_text())
            result.check_returncode()
        xml = Path(tmp) / "netlist.xml"
        subprocess.run([cli, "sch", "export", "netlist", "--format", "kicadxml",
                        "-o", xml, HERE / "carrier.kicad_sch"], cwd=HERE, check=True)
        check_circuit(ET.parse(xml), args.car)
    if args.car is not None:
        check_geometry(args.car)


if __name__ == "__main__":
    main()
