"""Generate pcb-002 (motor + power board): schematic, board, libraries.

Run with KiCad's Python (pcbnew importable):
    python3 gen.py place        # footprints, pours, keep-outs -> power.kicad_pcb + power.kicad_sch
    python3 gen.py dsn          # export power.dsn for the autorouter
    python3 gen.py ses          # import power.ses, drop keep-outs, fill pours, save
build.sh runs all three with Freerouting in between.
"""
import gc
import json
import os
import shutil
import sys
import uuid

import pcbnew

gc.disable()          # pcbnew objects removed from a board must not be collected mid-run
KEEP = []

HERE = os.path.dirname(os.path.abspath(__file__))
STOCK = os.environ.get("KICAD_FOOTPRINTS", "/usr/share/kicad/footprints")
NAME = "power"
OX, OY = 100.0, 60.0            # board origin on the page
W, H = 100.0, 60.0
NS = uuid.UUID("6f1d1f0e-5a43-4a53-9f41-0c02a0c0b002")


def uid(*key):
    return str(uuid.uuid5(NS, "/".join(map(str, key))))


SHEET = uid("sheet")

# ---------------------------------------------------------------- footprints
FP = {  # local name -> stock library / name
    "RGE24": "Package_DFN_QFN/Texas_RGE0024H_VQFN-24-1EP_4x4mm_P0.5mm_EP2.7x2.7mm",
    "DFN5x6": "Package_DFN_QFN/AO_DFN-8-1EP_5.55x5.2mm_P1.27mm_EP4.12x4.6mm",
    "TO252": "Package_TO_SOT_SMD/TO-252-2",
    "R2512": "Resistor_SMD/R_2512_6332Metric",
    "R0603": "Resistor_SMD/R_0603_1608Metric",
    "C0603": "Capacitor_SMD/C_0603_1608Metric",
    "C0805": "Capacitor_SMD/C_0805_2012Metric",
    "CP8x10": "Capacitor_SMD/CP_Elec_8x10",
    "SMB": "Diode_SMD/D_SMB",
    "SMA": "Diode_SMD/D_SMA",
    "LED0603": "LED_SMD/LED_0603_1608Metric",
    "IDC2x8": "Connector_IDC/IDC-Header_2x08_P2.54mm_Vertical",
    "H1x3": "Connector_PinHeader_2.54mm/PinHeader_1x03_P2.54mm_Vertical",
    "H1x4": "Connector_PinHeader_2.54mm/PinHeader_1x04_P2.54mm_Vertical",
    "WIRE": "Connector_Wire/SolderWire-2.5sqmm_1x01_D2.4mm_OD4.4mm",
    "M3": "MountingHole/MountingHole_3.2mm_M3",
}

# ---------------------------------------------------------------- symbols: kind -> [(pin number, pin name)]
KINDS = {
    "R": [("1", "~"), ("2", "~")],
    "C": [("1", "~"), ("2", "~")],
    "CP": [("1", "+"), ("2", "-")],
    "D": [("1", "K"), ("2", "A")],
    "LED": [("1", "K"), ("2", "A")],
    "FET": [("4", "G"), ("1", "S"), ("2", "S"), ("3", "S"), ("5", "D")],
    "REG78": [("1", "IN"), ("2", "GND"), ("3", "OUT")],
    "REG317": [("3", "IN"), ("1", "ADJ"), ("2", "OUT")],
    "DRV8701P": [("1", "VM"), ("2", "VCP"), ("3", "CPH"), ("4", "CPL"), ("5", "GND"), ("6", "VREF"),
                 ("7", "AVDD"), ("8", "DVDD"), ("9", "nFAULT"), ("10", "SNSOUT"), ("11", "SO"),
                 ("12", "IDRIVE"), ("25", "PAD"),
                 ("13", "nSLEEP"), ("14", "IN2"), ("15", "IN1"), ("16", "GND"), ("17", "GH1"),
                 ("18", "SH1"), ("19", "GL1"), ("20", "SN"), ("21", "SP"), ("22", "GL2"),
                 ("23", "SH2"), ("24", "GH2")],
    "IDC16": [(str(i), str(i)) for i in range(1, 17, 2)] + [(str(i), str(i)) for i in range(2, 17, 2)],
    "H3": [(str(i), str(i)) for i in range(1, 4)],
    "H4": [(str(i), str(i)) for i in range(1, 5)],
    "PAD": [("1", "~")],
    "HOLE": [],
}
PREFIX = dict(R="R", C="C", CP="C", D="D", LED="D", FET="Q", REG78="U", REG317="U", DRV8701P="U",
              IDC16="J", H3="J", H4="J", PAD="W", HOLE="H")

# ---------------------------------------------------------------- parts
# (ref, kind, value, footprint, LCSC, x, y, rot, nets by pad, section)
P = []


def part(ref, kind, value, fp, lcsc, x, y, rot, nets, sec):
    P.append(dict(ref=ref, kind=kind, value=value, fp=fp, lcsc=lcsc, x=x, y=y, rot=rot,
                  nets=dict(zip([n for n, _ in KINDS[kind]], nets)) if isinstance(nets, (list, tuple)) else nets,
                  sec=sec))


def two(ref, kind, value, fp, lcsc, x, y, a, b, sec, rot=0):
    part(ref, kind, value, fp, lcsc, x, y, rot, [a, b], sec)


S1, S2, S3, S4, S5 = "01 / H-BRIDGE", "02 / GATE DRIVER", "03 / SUPPLIES", "04 / SENSING + INDICATORS", "05 / CONNECTORS"
FETN = "AON6512"
#            G      S      S      S      D
part("Q1", "FET", FETN, "DFN5x6", "C485679", 36, 20, 0, ["GH1", "OUTA", "OUTA", "OUTA", "VBAT"], S1)
part("Q2", "FET", FETN, "DFN5x6", "C485679", 22, 20, 0, ["GL1", "SRC", "SRC", "SRC", "OUTA"], S1)
part("Q3", "FET", FETN, "DFN5x6", "C485679", 36, 40, 0, ["GH2", "OUTB", "OUTB", "OUTB", "VBAT"], S1)
part("Q4", "FET", FETN, "DFN5x6", "C485679", 22, 40, 0, ["GL2", "SRC", "SRC", "SRC", "OUTB"], S1)
two("R1", "R", "3m 3W", "R2512", "C2903488", 7.5, 30, "GND", "SRC", S1)
two("C1", "CP", "470u 16V", "CP8x10", "C46550462", 53, 13, "VBAT", "GND", S1)
two("C2", "CP", "470u 16V", "CP8x10", "C46550462", 53, 49, "VBAT", "GND", S1)
two("C3", "C", "10u 25V", "C0805", "C15850", 52.2, 24, "VBAT", "GND", S1)
two("C4", "C", "10u 25V", "C0805", "C15850", 52.2, 36, "VBAT", "GND", S1)
two("D1", "D", "SMBJ15A", "SMB", "C19077569", 52.5, 30, "VBAT", "GND", S1)

part("U1", "DRV8701P", "DRV8701PRGER", "RGE24", "C114178", 67, 20, 0,
     {"1": "VM", "2": "VCP", "3": "CPH", "4": "CPL", "5": "GND", "6": "VREF", "7": "AVDD", "8": "DVDD",
      "9": "nFAULT", "10": None, "11": "SO", "12": None, "13": "nSLEEP", "14": "IN2", "15": "IN1",
      "16": "GND", "17": "GH1", "18": "SHA", "19": "GL1", "20": "SNSN", "21": "SNS", "22": "GL2",
      "23": "SHB", "24": "GH2", "25": "GND"}, S2)
two("C5", "C", "100n 50V", "C0603", "C14663", 60.5, 17.0, "VM", "GND", S2)
two("C6", "C", "1u 50V", "C0603", "C15849", 60.5, 18.6, "VM", "VCP", S2)
two("C7", "C", "100n 50V", "C0603", "C14663", 60.5, 20.2, "CPH", "CPL", S2)
two("C10", "C", "100n 50V", "C0603", "C14663", 60.5, 21.8, "GND", "VREF", S2)
two("C8", "C", "1u 50V", "C0603", "C15849", 65.0, 24.3, "GND", "AVDD", S2)
two("C9", "C", "1u 50V", "C0603", "C15849", 68.4, 24.3, "DVDD", "GND", S2)
two("R8", "R", "33k", "R0603", "C4216", 65.0, 26.2, "DVDD", "VREF", S2)
two("R9", "R", "10k", "R0603", "C25804", 68.4, 26.2, "VREF", "VDIV", S2)
two("R10", "R", "10k", "R0603", "C25804", 71.8, 26.2, "VDIV", "GND", S2)

part("U2", "REG78", "L78M05ABDT", "TO252", "C58069", 68, 34, 0, ["VIN", "GND", "+5V"], S3)
part("U3", "REG317", "LM317 TO-252", "TO252", "C75510", 68, 48, 0, ["VIN", "ADJ", "VSERVO"], S3)
two("C11", "C", "10u 25V", "C0805", "C15850", 59.2, 31.7, "VIN", "GND", S3)
two("C12", "C", "10u 25V", "C0805", "C15850", 59.2, 36.3, "GND", "+5V", S3)
two("R2", "R", "240", "R0603", "C23350", 64.0, 39.5, "VSERVO", "ADJ", S3)
two("R3", "R", "1k", "R0603", "C21190", 64.0, 41.2, "GND", "ADJ", S3)
two("R4", "R", "4.7k", "R0603", "C23162", 64.0, 42.9, "GND", "ADJ", S3)
two("C13", "C", "10u 25V", "C0805", "C15850", 75.6, 43.5, "VSERVO", "GND", S3)
two("C14", "CP", "470u 16V", "CP8x10", "C46550462", 81, 51, "VSERVO", "GND", S3)
two("D2", "D", "SS34", "SMA", "C8678", 77, 36, "5V_MCU", "+5V", S3)

two("R5", "R", "33k", "R0603", "C4216", 60.0, 39.2, "VM", "VBAT_ADC", S4)
two("R6", "R", "10k", "R0603", "C25804", 60.0, 40.9, "GND", "VBAT_ADC", S4)
two("C15", "C", "100n 50V", "C0603", "C14663", 60.0, 42.6, "GND", "VBAT_ADC", S4)
two("R7", "R", "1k", "R0603", "C21190", 71.8, 24.3, "SO", "ISENSE", S4)
two("C16", "C", "100n 50V", "C0603", "C14663", 75.2, 24.3, "ISENSE", "GND", S4)
two("R11", "R", "10k", "R0603", "C25804", 75.2, 26.2, "nFAULT", "+3V3", S4)
two("R12", "R", "1k", "R0603", "C21190", 78.6, 26.2, "+3V3", "LEDF", S4)
two("D3", "LED", "red FAULT", "LED0603", "C2286", 78.6, 24.3, "nFAULT", "LEDF", S4)
two("R13", "R", "1k", "R0603", "C21190", 76.6, 30.0, "+5V", "LEDP", S4)
two("D4", "LED", "red POWER", "LED0603", "C2286", 80.0, 30.0, "GND", "LEDP", S4)
two("R14", "R", "100", "R0603", "C22775", 91, 42.5, "SERVO_MCU", "SERVO_SIG", S4)
two("R15", "R", "4.7k", "R0603", "C23162", 91, 36.5, "HALL_A", "+3V3", S4)
two("R16", "R", "4.7k", "R0603", "C23162", 91, 38.3, "HALL_B", "+3V3", S4)

# single-point ties: every pad of a poured net sits on its pour, everything else gets its own net
two("R17", "R", "0", "R0603", "C21189", 52.0, 20.5, "VBAT", "VM", S2)
two("R18", "R", "0", "R0603", "C21189", 27, 25.6, "SHA", "OUTA", S2, rot=90)
two("R19", "R", "0", "R0603", "C21189", 27, 34.4, "OUTB", "SHB", S2, rot=90)
two("R20", "R", "0", "R0603", "C21189", 9.6, 26, "SNS", "SRC", S2)
two("R21", "R", "0", "R0603", "C21189", 5.6, 26, "GND", "SNSN", S2)
two("D5", "D", "SS34", "SMA", "C8678", 53.3, 40.8, "VIN", "VBAT", S3, rot=180)

RIBBON = ["5V_MCU", "GND", "+3V3", "GND", "VBAT_ADC", "ISENSE", "GND", "IN1", "IN2", "nSLEEP",
          "SERVO_MCU", "nFAULT", "HALL_A", "HALL_B", "TX", "RX"]
part("J1", "IDC16", "MCU ribbon", "IDC2x8", "", 86, 10, 0, {str(i + 1): n for i, n in enumerate(RIBBON)}, S5)
part("J2", "H3", "SERVO", "H1x3", "", 91, 46, 0, ["GND", "VSERVO", "SERVO_SIG"], S5)
part("J3", "H4", "HALL", "H1x4", "", 96, 34, 0, ["HALL_A", "HALL_B", "+5V", "GND"], S5)
part("J4", "H3", "UART", "H1x3", "", 86, 36, 0, ["GND", "TX", "RX"], S5)
part("W1", "PAD", "BAT+", "WIRE", "", 43, 5, 0, ["VBAT"], S5)
part("W2", "PAD", "BAT-", "WIRE", "", 57, 5, 0, ["GND"], S5)
part("W3", "PAD", "MOT A", "WIRE", "", 27, 5, 0, ["OUTA"], S5)
part("W4", "PAD", "MOT B", "WIRE", "", 27, 55, 0, ["OUTB"], S5)
for i, (x, y) in enumerate([(4, 4), (96, 4), (4, 56), (96, 56)], 1):
    part(f"H{i}", "HOLE", "M3", "M3", "", x, y, 0, [], S5)

# copper pours on F.Cu: net -> rectangle (x0, y0, x1, y1); keep-outs for the autorouter are these
# rectangles minus a small window at each gate pad
POURS = {
    "SRC": (9.7, 14, 20.0, 46),
    "OUTA": (20.25, 1.5, 34.0, 25.5),
    "OUTB": (20.25, 34.5, 34.0, 58.5),
    "VBAT": (34.3, 1.5, 52.0, 58.5),
}
KEEPOUT = [   # polygons, clockwise, with gate windows notched out of the right-hand edge
    [(11.3, 14), (20.0, 14), (20.0, 21.2), (17.0, 21.2), (17.0, 26.0), (20.0, 26.0),
     (20.0, 41.2), (17.0, 41.2), (17.0, 46), (11.3, 46)],
    [(20.25, 1.5), (34.0, 1.5), (34.0, 21.2), (31.0, 21.2), (31.0, 25.5), (20.25, 25.5)],
    [(20.25, 34.5), (34.0, 34.5), (34.0, 41.2), (31.0, 41.2), (31.0, 46.0), (34.0, 46.0), (34.0, 58.5), (20.25, 58.5)],
    [(34.3, 1.5), (50.3, 1.5), (50.3, 58.5), (34.3, 58.5)],
]
GND_VIAS = ([(2.6, y) for y in (12, 17, 22, 27, 30, 33, 38, 43, 48)] +
            [(6.5, y) for y in (14, 19, 24, 36, 41, 46)] +
            [(x, y) for x in (54.6, 57.8) for y in (10.3, 15.7, 46.3, 51.7)] +
            [(57.3, 28.4), (54.3, 24), (54.3, 36), (73.5, 40.5), (84.2, 46.3), (84.2, 55.6)])
SILK = [("BAT+", 48.8, 5), ("BAT-", 62.8, 5), ("MOT A", 20.8, 5), ("MOT B", 20.8, 55),
        ("NATCAR pcb-002 rev A", 30, 30), ("SERVO", 91, 54.3), ("G", 88.3, 46), ("S", 88.3, 51.1),
        ("HALL", 96, 31.2), ("UART", 80.5, 39.4), ("MCU", 88, 3.4)]


def mm(v):
    return pcbnew.FromMM(v)


def pt(x, y):
    return pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))


def copy_libs():
    os.makedirs(f"{HERE}/Natcar2.pretty", exist_ok=True)
    for local, stock in FP.items():
        lib, name = stock.split("/")
        dst = f"{HERE}/Natcar2.pretty/{name}.kicad_mod"
        if not os.path.exists(dst):
            shutil.copy(f"{STOCK}/{lib}.pretty/{name}.kicad_mod", dst)


def fpname(local):
    return FP[local].split("/")[1]


def zone(board, net, layer, poly, prio=0, full=True):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    if net:
        z.SetNet(board.FindNet(net))
    o = z.Outline()
    o.NewOutline()
    for x, y in poly:
        o.Append(mm(OX + x), mm(OY + y))
    z.SetAssignedPriority(prio)
    z.SetMinThickness(mm(0.25))
    z.SetLocalClearance(mm(0.3))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if full else pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(mm(0.3))
    z.SetThermalReliefSpokeWidth(mm(0.6))
    board.Add(z)
    return z


def rect(r):
    x0, y0, x1, y1 = r
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def place():
    copy_libs()
    write_project()
    board = pcbnew.CreateEmptyBoard()
    nets = sorted({n for p in P for n in p["nets"].values() if n})
    for n in nets:
        board.Add(pcbnew.NETINFO_ITEM(board, n))
    for p in P:
        fp = pcbnew.FootprintLoad(f"{HERE}/Natcar2.pretty", fpname(p["fp"]))
        fp.SetFPID(pcbnew.LIB_ID("Natcar2", fpname(p["fp"])))
        fp.SetReference(p["ref"])
        fp.SetValue(p["value"])
        fp.SetPosition(pt(p["x"], p["y"]))
        fp.SetOrientationDegrees(p["rot"])
        fp.SetPath(pcbnew.KIID_PATH(f"/{uid('sym', p['ref'])}"))
        fp.Reference().SetLayer(pcbnew.F_Fab)
        fp.Reference().SetTextSize(pcbnew.VECTOR2I(mm(0.6), mm(0.6)))
        fp.Reference().SetTextThickness(mm(0.1))
        fp.Reference().SetPosition(pt(p["x"], p["y"]))
        board.Add(fp)
        for pad in fp.Pads():
            num = pad.GetNumber()
            n = p["nets"].get(num)
            if n is None and num in p["nets"]:
                n = f"unconnected-({p['ref']}-{dict(KINDS[p['kind']])[num]}-Pad{num})"
                board.Add(pcbnew.NETINFO_ITEM(board, n))
            if n:
                pad.SetNet(board.FindNet(n))
        p["no_bom"] = bool(fp.GetAttributes() & pcbnew.FP_EXCLUDE_FROM_BOM)
        p["no_pos"] = bool(fp.GetAttributes() & pcbnew.FP_EXCLUDE_FROM_POS_FILES)
    edge = pcbnew.PCB_SHAPE(board)
    edge.SetShape(pcbnew.SHAPE_T_RECT)
    edge.SetStart(pt(0, 0))
    edge.SetEnd(pt(W, H))
    edge.SetLayer(pcbnew.Edge_Cuts)
    edge.SetWidth(mm(0.1))
    board.Add(edge)
    for net, r in POURS.items():
        zone(board, net, pcbnew.F_Cu, rect(r), prio=2)
    full = rect((0.4, 0.4, W - 0.4, H - 0.4))
    zone(board, "GND", pcbnew.B_Cu, full, prio=0)
    for i, poly in enumerate(KEEPOUT):
        z = zone(board, None, pcbnew.F_Cu, poly)
        z.SetIsRuleArea(True)
        z.SetDoNotAllowTracks(True)
        z.SetDoNotAllowVias(False)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
        z.SetDoNotAllowZoneFills(False)
        z.SetZoneName(f"route-keepout-{i}")
    u1 = next(p for p in P if p["ref"] == "U1")     # tie U1's ground pad to the bottom plane
    pad_vias = [(u1["x"] + dx, u1["y"] + dy, 0.3, 0.6) for dx in (-0.7, 0.7) for dy in (-0.7, 0.7)]
    for x, y, drill, dia in [(x, y, 0.4, 0.8) for x, y in GND_VIAS] + pad_vias:
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(pt(x, y))
        v.SetDrill(mm(drill))
        v.SetWidth(pcbnew.F_Cu, mm(dia))
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetNet(board.FindNet("GND"))
        board.Add(v)
    # gate escapes: a short stub from each gate pad to a via the router continues from on the bottom
    for ref in ("Q1", "Q2", "Q3", "Q4"):
        q = next(p for p in P if p["ref"] == ref)
        gx, gy = q["x"] - 2.75, q["y"] + 1.905
        net = board.FindNet(q["nets"]["4"])
        for a, c in (((gx, gy), (gx, gy + 1.5)), ((gx, gy + 1.5), (gx - 0.9, gy + 2.4))):
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(pt(*a))
            t.SetEnd(pt(*c))
            t.SetWidth(mm(0.3))
            t.SetLayer(pcbnew.F_Cu)
            t.SetNet(net)
            board.Add(t)
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(pt(gx - 0.9, gy + 2.4))
        v.SetDrill(mm(0.3))
        v.SetWidth(pcbnew.F_Cu, mm(0.65))
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetNet(net)
        board.Add(v)
    for text, x, y in SILK:
        t = pcbnew.PCB_TEXT(board)
        t.SetText(text)
        t.SetPosition(pt(x, y))
        t.SetLayer(pcbnew.F_SilkS)
        t.SetTextSize(pcbnew.VECTOR2I(mm(1.0), mm(1.0)))
        t.SetTextThickness(mm(0.15))
        board.Add(t)
    pcbnew.SaveBoard(f"{HERE}/{NAME}.kicad_pcb", board)
    write_schematic()
    write_bom()


def dsn():
    board = pcbnew.LoadBoard(f"{HERE}/{NAME}.kicad_pcb")
    ok = pcbnew.ExportSpecctraDSN(board, f"{HERE}/{NAME}.dsn")
    print("dsn export", ok)


def ses():
    """Import Freerouting's session file.  KiCad's own importer drops some wires, so parse it here."""
    import re
    board = pcbnew.LoadBoard(f"{HERE}/{NAME}.kicad_pcb")
    text = open(f"{HERE}/{NAME}.ses").read()
    scale = 1e6 / (1000 * int(re.search(r"\(resolution um (\d+)\)", text)[1]))     # file units -> nm
    routes = text[text.index("(network_out"):]
    count = 0
    have = {(t.GetPosition().x, t.GetPosition().y) for t in board.GetTracks() if t.GetClass() == "PCB_VIA"}
    done = {(t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y, t.GetLayer())
            for t in board.GetTracks() if t.GetClass() == "PCB_TRACK"}
    for chunk in routes.split("(net ")[1:]:
        name = chunk.split()[0].strip('"')
        net = board.FindNet(name)
        assert net, name
        for layer, width, pts in re.findall(r"\(path (\S+) (\d+)\s+([-\d\s]+)\)", chunk):
            xy = [int(round(int(v) * scale)) for v in pts.split()]
            pts = [(xy[i], -xy[i + 1]) for i in range(0, len(xy), 2)]
            for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
                lid = board.GetLayerID(layer)
                if (x0, y0, x1, y1, lid) in done or (x1, y1, x0, y0, lid) in done:
                    continue
                t = pcbnew.PCB_TRACK(board)
                t.SetStart(pcbnew.VECTOR2I(x0, y0))
                t.SetEnd(pcbnew.VECTOR2I(x1, y1))
                t.SetWidth(int(round(int(width) * scale)))
                t.SetLayer(board.GetLayerID(layer))
                t.SetNet(net)
                board.Add(t)
                count += 1
        for dia, drill, x, y in re.findall(r'\(via "?Via\[0-1\]_(\d+):(\d+)_um"? (-?\d+) (-?\d+)', chunk):
            at = (int(round(int(x) * scale)), -int(round(int(y) * scale)))
            if at in have:
                continue
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(pcbnew.VECTOR2I(*at))
            v.SetDrill(int(drill) * 1000)
            v.SetWidth(pcbnew.F_Cu, int(dia) * 1000)
            v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            v.SetNet(net)
            board.Add(v)
            count += 1
    print("imported", count, "segments and vias")
    for z in list(board.Zones()):
        if z.GetIsRuleArea():
            board.Remove(z)
            KEEP.append(z)
    # the router only sees the bottom ground plane; the top-side ground pour goes in after it
    zone(board, "GND", pcbnew.F_Cu, rect((0.4, 0.4, W - 0.4, H - 0.4)), prio=0)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    print("stitched", stitch(board), "ground vias")
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(f"{HERE}/{NAME}.kicad_pcb", board)


def stitch(board):
    """Tie the two ground pours together wherever both have copper, so no piece of either is left alone."""
    fills = {z.GetLayer(): z.GetFilledPolysList(z.GetLayer()) for z in board.Zones() if z.GetNetname() == "GND"}
    holes = [(t.GetPosition().x, t.GetPosition().y) for t in board.GetTracks() if t.GetClass() == "PCB_VIA"]
    pads = []
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            bb = pad.GetBoundingBox()
            pads.append((bb.GetLeft() - mm(0.5), bb.GetTop() - mm(0.5), bb.GetRight() + mm(0.5), bb.GetBottom() + mm(0.5)))
    ring = [(0, 0)] + [(dx, dy) for dx in (-0.55, 0, 0.55) for dy in (-0.55, 0, 0.55) if dx or dy]

    def free(x, y):
        if any(a <= x <= c and b <= y <= d for a, b, c, d in pads):
            return False
        if any(abs(x - hx) < mm(1.3) and abs(y - hy) < mm(1.3) for hx, hy in holes):
            return False
        return all(f.Contains(pcbnew.VECTOR2I(x + mm(dx), y + mm(dy))) for f in fills.values() for dx, dy in ring)

    def add(x, y):
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(pcbnew.VECTOR2I(x, y))
        v.SetDrill(mm(0.3))
        v.SetWidth(pcbnew.F_Cu, mm(0.6))
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetNet(board.FindNet("GND"))
        board.Add(v)
        holes.append((x, y))

    n = 0
    for f in fills.values():                 # small pieces first: up to three vias each, on a fine grid
        for i in range(f.OutlineCount()):
            bb = f.Outline(i).BBox()
            if bb.GetWidth() * bb.GetHeight() > mm(30) * mm(30):
                continue
            got = 0
            for x in range(bb.GetLeft(), bb.GetRight(), mm(0.5)):
                for y in range(bb.GetTop(), bb.GetBottom(), mm(0.5)):
                    if got < 3 and f.Outline(i).PointInside(pcbnew.VECTOR2I(x, y)) and free(x, y):
                        add(x, y)
                        got += 1
            n += got
    for gx in range(3, int(W) - 2, 6):       # then a coarse grid over the whole board
        for gy in range(9, int(H) - 8, 6):
            x, y = mm(OX + gx), mm(OY + gy)
            if free(x, y):
                add(x, y)
                n += 1
    return n


# ---------------------------------------------------------------- project + libraries
def write_project():
    power = ["VBAT", "VIN", "VSERVO", "+5V", "5V_MCU"]
    gate = ["GH1", "GL1", "GH2", "GL2"]
    pro = {
        "meta": {"filename": f"{NAME}.kicad_pro", "version": 1},
        "board": {"design_settings": {"rules": {
            "min_clearance": 0.2, "min_track_width": 0.2, "min_hole_clearance": 0.25,
            "min_copper_edge_clearance": 0.35, "min_via_diameter": 0.6,
            "min_through_hole_diameter": 0.3, "min_via_annular_width": 0.15}}},
        "net_settings": {
            "classes": [
                {"name": "Default", "clearance": 0.2, "track_width": 0.25, "via_diameter": 0.65, "via_drill": 0.3},
                {"name": "Power", "clearance": 0.2, "track_width": 0.5, "via_diameter": 0.8, "via_drill": 0.4},
                {"name": "Gate", "clearance": 0.2, "track_width": 0.3, "via_diameter": 0.65, "via_drill": 0.3},
            ],
            "netclass_patterns": ([{"netclass": "Power", "pattern": n} for n in power] +
                                  [{"netclass": "Gate", "pattern": n} for n in gate]),
            "meta": {"version": 3},
        },
    }
    with open(f"{HERE}/{NAME}.kicad_pro", "w") as f:
        json.dump(pro, f, indent=2)
    with open(f"{HERE}/fp-lib-table", "w") as f:
        f.write('(fp_lib_table (version 7) (lib (name "Natcar2")(type "KiCad")(uri "${KIPRJMOD}/Natcar2.pretty")'
                '(options "")(descr "NATCAR pcb-002")))\n')
    with open(f"{HERE}/sym-lib-table", "w") as f:
        f.write('(sym_lib_table (version 7) (lib (name "Natcar2")(type "KiCad")(uri "${KIPRJMOD}/Natcar2.kicad_sym")'
                '(options "")(descr "NATCAR pcb-002")))\n')


FONT = "(effects (font (size 1.27 1.27)))"
HIDE = "(effects (font (size 1.27 1.27)) (hide yes))"


def geometry(kind):
    """Box half-width, and pin positions {number: (x, y, side)} in symbol coordinates (y up)."""
    pins = KINDS[kind]
    if len(pins) <= 2:
        hw = 2.54
        left, right = pins[:1], pins[1:]
    else:
        hw = 7.62
        half = (len(pins) + 1) // 2
        left, right = pins[:half], pins[half:]
        if kind in ("REG78", "REG317"):
            left, right = pins[:2], pins[2:]
        if kind == "FET":
            left, right = pins[:1], pins[1:]
    rows = max(len(left), len(right), 1)
    top = (rows - 1) * 1.27
    top = round(top / 2.54) * 2.54
    pos = {}
    for side, group in ((-1, left), (1, right)):
        for i, (num, _) in enumerate(group):
            pos[num] = (side * (hw + 2.54), top - i * 2.54, side)
    return hw, top + 2.54, top - (rows - 1) * 2.54 - 2.54, pos


def lib_symbol(kind, prefix=""):
    hw, y1, y0, pos = geometry(kind)
    names = dict(KINDS[kind])
    out = [f'(symbol "{prefix}{kind}" (pin_names (offset 0.508)) (exclude_from_sim no) (in_bom yes) (on_board yes)',
           f'(property "Reference" "{PREFIX[kind]}" (at 0 {y1 + 1.27:.2f} 0) {FONT})',
           f'(property "Value" "{kind}" (at 0 {y0 - 1.27:.2f} 0) {FONT})',
           f'(property "Footprint" "" (at 0 0 0) {HIDE})',
           f'(property "Datasheet" "" (at 0 0 0) {HIDE})',
           f'(property "Description" "" (at 0 0 0) {HIDE})',
           f'(symbol "{kind}_0_1" (rectangle (start {-hw:.2f} {y1:.2f}) (end {hw:.2f} {y0:.2f}) '
           f'(stroke (width 0.254) (type default)) (fill (type background))))',
           f'(symbol "{kind}_1_1"']
    for num, (x, y, side) in pos.items():
        out.append(f'(pin passive line (at {x:.2f} {y:.2f} {0 if side < 0 else 180}) (length 2.54) '
                   f'(name "{names[num]}" {FONT}) (number "{num}" {FONT}))')
    out.append("))")
    return "\n".join(out)


def prop(name, value, x, y, hide=False):
    return (f'(property "{name}" "{value}" (at {x:.2f} {y:.2f} 0) (show_name no) (do_not_autoplace no) '
            f'{HIDE if hide else FONT})')


def write_schematic():
    with open(f"{HERE}/Natcar2.kicad_sym", "w") as f:
        f.write('(kicad_symbol_lib (version 20231120) (generator "gen.py")\n' +
                "\n".join(lib_symbol(k) for k in KINDS) + "\n)\n")
    out = [f'(kicad_sch (version 20260306) (generator "eeschema") (generator_version "10.0") (uuid "{SHEET}")',
           '(paper "A2")',
           '(title_block (title "NATCAR   /   pcb-002 motor + power board") (rev "A") '
           '(company "NATCAR 2027    |    Prototype"))',
           "(lib_symbols", "\n".join(lib_symbol(k, "Natcar2:") for k in KINDS), ")"]
    col_w, x0, y_top, y_max = 76.2, 50.8, 38.1, 380.0
    col, y, sec = 0, y_top, None
    for p in P:
        hw, y1, y0, pos = geometry(p["kind"])
        height = (y1 - y0) + 10.16
        if p["sec"] != sec or y + height > y_max:
            if p["sec"] != sec and sec is not None or y + height > y_max:
                col, y = col + 1, y_top
            if p["sec"] != sec:
                sec = p["sec"]
                out.append(f'(text "{sec}" (exclude_from_sim no) (at {x0 + col * col_w - 20:.2f} {y_top - 12:.2f} 0) '
                           f'(effects (font (size 2.5 2.5) (bold yes)) (justify left)) (uuid "{uid("text", sec)}"))')
        cx = round((x0 + col * col_w) / 2.54) * 2.54
        cy = round((y + y1 + 3.81) / 2.54) * 2.54
        y += height
        fpid = f"Natcar2:{fpname(p['fp'])}"
        out.append(f'(symbol (lib_id "Natcar2:{p["kind"]}") (at {cx:.2f} {cy:.2f} 0) (unit 1) (body_style 1) '
                   f'(exclude_from_sim no) (in_bom {"no" if p.get("no_bom") else "yes"}) (on_board yes) '
                   f'(in_pos_files {"no" if p.get("no_pos") else "yes"}) (dnp no) (uuid "{uid("sym", p["ref"])}")')
        out.append(prop("Reference", p["ref"], cx, cy - y1 - 1.27))
        out.append(prop("Value", p["value"], cx, cy - y0 + 1.27))
        out.append(prop("Footprint", fpid, cx, cy, True))
        out.append(prop("Datasheet", "", cx, cy, True))
        out.append(prop("Description", "", cx, cy, True))
        for num in pos:
            out.append(f'(pin "{num}" (uuid "{uid("pin", p["ref"], num)}"))')
        out.append(f'(instances (project "{NAME}" (path "/{SHEET}" (reference "{p["ref"]}") (unit 1)))))')
        for num, (x, yy, side) in pos.items():
            px, py = cx + x, cy - yy
            net = p["nets"].get(num)
            if net is None:
                out.append(f'(no_connect (at {px:.2f} {py:.2f}) (uuid "{uid("nc", p["ref"], num)}"))')
            else:
                out.append(f'(global_label "{net}" (shape passive) (at {px:.2f} {py:.2f} {180 if side < 0 else 0}) '
                           f'(effects (font (size 1.27 1.27)) (justify {"right" if side < 0 else "left"})) '
                           f'(uuid "{uid("lab", p["ref"], num)}"))')
    out.append('(sheet_instances (path "/" (page "1")))')
    out.append("(embedded_fonts no))")
    with open(f"{HERE}/{NAME}.kicad_sch", "w") as f:
        f.write("\n".join(out) + "\n")


def write_bom():
    groups = {}
    for p in P:
        if p["kind"] == "HOLE":
            continue
        groups.setdefault((p["value"], fpname(p["fp"]), p["lcsc"]), []).append(p["ref"])
    with open(f"{HERE}/bom.csv", "w") as f:
        f.write("References,Quantity,Value,Footprint,LCSC,Fitted by\n")
        for (value, fp, lcsc), refs in groups.items():
            f.write(f'{" ".join(refs)},{len(refs)},{value},{fp},{lcsc},{"JLCPCB" if lcsc else "hand"}\n')


if __name__ == "__main__":
    dict(place=place, dsn=dsn, ses=ses)[sys.argv[1]]()
    sys.stdout.flush()
    os._exit(0)
