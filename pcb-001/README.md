# pcb-001 · NATCAR 2027 · Teensy 4.1 carrier · Rev A

**Prototype for bench review.** Open [carrier.kicad_pro](carrier.kicad_pro) in KiCad 10 with this directory intact. Symbols, footprints and simplified STEP models are local to the project. The board carries a socketed Teensy, two line cameras, two Hall inputs and the control interfaces for external steering and drive electronics.

[Assembly preview](outputs/assembly.png) · [Bare board](outputs/bare.png) · [Schematic PDF](outputs/schematic.pdf) · [BOM](bom.csv) · [SMD placements](outputs/placement.csv) · [STEP assembly](outputs/carrier-rev-a-step.zip) · [Gerbers and drills](outputs/carrier-rev-a-fab.zip)

![Assembled carrier with simplified component models](outputs/assembly.png)

## Power and wiring

**Leave JP1 open when USB is connected.** The stock Teensy joins VUSB and VIN. For vehicle operation, unplug USB, power down the harness and fit JP1 to feed VIN from J1.2. There is no automatic source selection, reverse protection or regulator on this carrier. Provide a regulated 5 V supply upstream, with that regulator's required capacitors. J1.3 is a switched voltage measurement only. Keep it and all external signal sources off when the Teensy is unpowered. See [PJRC's power guidance](https://www.pjrc.com/store/teensy41.html).

The headers are **unkeyed**. Viewed from above with USB to the left, the square pad on the left is pin 1 on every connector. Numbers increase to the right. Check polarity, crimp orientation and continuity at both ends before applying power. Label the harnesses and provide strain relief. All 3V markings mean 3.3 V.

| Header | Pin order from 1 | Connection |
|---|---|---|
| J1 SUPPLY | GND, regulated +5 V, switched 2S positive | Logic power and battery sense. Never put pack voltage on the centre pin. |
| JP1 VIN_LINK | Teensy VIN, regulated +5 V | Removable shunt, normally open during development |
| J2 FAR | GND, 3V3, AO, CLK, SI | AO to A1, CLK from D2, SI from D4 |
| J3 NEAR | GND, 3V3, AO, CLK, SI | AO to A0, CLK from D2, SI from D3 |
| J4 DRV8701P | GND, IN1, nSLEEP, nFAULT, IN2, SO | D6, D7, D8, D9 and A2 respectively after ground |
| J5 STEER | GND, servo signal | D10 through 220 Ω. Supply the servo separately. |
| J6 HALL | A, B, 3V3, GND | D11 and D12, open-drain sensor outputs |

- Keep the total external 3V3 load within [PJRC's 250 mA recommendation](https://www.pjrc.com/store/teensy41.html). The Teensy inputs are 3.3 V only. Check the servo accepts 3.3 V pulses. Route motor and servo supply and load returns directly to their power distribution point, with a shared signal ground.
- The camera order follows [Yahboom's TSL1401 description](https://github.com/YahboomTechnology/TSL1401-Linear-CCD-module). Use the supplied sensor cable with a suitable carrier-end termination. Verify the physical plug and wire order. Use 3.3 V supply, keep wires short and check AO stays in 0–3.3 V. R5/R6 damp the two D2 branches separately. R7/R8 are 100 Ω series resistors. Confirm clock edges and ADC settling on the real harness.
- J6 has 4.7 kΩ pull-ups. Provide local bypass capacitors at both [DRV5013](https://www.ti.com/product/DRV5013) latches and both cameras. C4, C5 and C7 are on the carrier end.
- J4 targets the [TI DRV8701P PWM variant](https://www.ti.com/lit/ds/symlink/drv8701.pdf). R9 pulls nSLEEP low during reset. R10 pulls open-drain nFAULT up to 3V3. R3/R4 halve SO for A2, with 470 pF at the ADC. Limit SO to 0–5 V. The firmware reserves A2 for future measurements. The motor power stage is a separate design.
- R1/R2 and C2 filter the battery sample. At 8.4 V, A3 should read 1.953 V nominal. The firmware multiplies by 4.3. Calibrate against a meter before relying on the voltage reading.

## Assembly and fit

![Bare board showing pin legends, pad positions and reference designators](outputs/bare.png)

1. Confirm the proposed stack with the fabricator. Use 1.6 mm FR-4, four copper layers in order F.Cu signals, In1.Cu GND, In2.Cu 3V3, B.Cu signals. The archive includes front paste and silk, masks on both sides, Edge.Cuts and separate plated and non-plated drill files. The nominal outline follows the centre of the 0.05 mm edge stroke. The job file includes the stroke width in its bounding box.
2. Fit the 20 top-side 0805 parts before the headers. Five sit below the module. The placement CSV uses KiCad's absolute origin in mm with positive Y up. Confirm your assembler's origin and rotation conventions. The BOM specifies generic component requirements. Choose exact supplier parts and check their land patterns before ordering.
3. Fit two 1×24 socket strips, 2.54 mm pitch and 15.24 mm between rows. Align the [Teensy](https://www.pjrc.com/teensy/card11a_rev4_web.pdf) with USB left, SD right, VIN upper left and GND lower left. The U1 footprint numbers the lower row 1–24 and upper row 25–48, each starting from USB. These are socket pad numbers. Use the pin names for firmware.
4. The board measures 80 × 60 mm with R2 corners and four Ø3.2 mm non-plated holes on 72 × 52 mm centres. The STEP origin is the centre of the underside. For the current [car CAD](https://github.com/natcar-2027/simulator/blob/59a143666784899651570b677e8fbf65c0ae06f1/car/cad/params.py), replace the main_pcb placeholder at (168, 0, 86) mm, with SD toward the front. The exported envelopes clear the other modelled solids. Module, header and socket heights are estimates. Check actual plug clearance, card removal, cable bends and fastening hardware with the mast and driver installed.

## First power-up

Start with the Teensy removed and all loads disconnected. Check for shorts, confirm JP1 is open and verify J1 pin voltages with a current-limited bench supply. Power down before inserting the Teensy. Start on USB alone. Verify 3V3, then test external power separately with USB removed and JP1 fitted. Check A3 against a known input and nSLEEP during reset. Connect sensors one at a time. Confirm both camera channels and Hall phase order. Keep the motor disconnected while checking PWM, reset and fault behaviour. No physical prototype has been tested.

## Repeat the checks

Run `python3 pcb-001/verify.py` from the repository root with Python 3.10+ and KiCad 10's `kicad-cli` on PATH. Set `KICAD_CLI` to override the executable. This checks ERC, DRC, schematic parity, the BOM, the harnesses and the battery divider.

For the additional firmware, mounting geometry and simulator import checks, run `python3 pcb-001/verify.py --car ../simulator/car` with the [simulator repository](https://github.com/natcar-2027/simulator/tree/car-sim) checked out alongside this one. Adjust the path to match your checkout.

Rev A passed with KiCad 10.0.8. The simulator reads the outline and tracks, but its resistance solver skips multilayer vias and plane currents. Do not use the carrier as the simulator's motor-driver netlist.

After editing, refresh the files in `outputs/` from the KiCad sources. The STEP export uses a user origin of 140 × 100 mm in the drawing. Fabrication and placement files use the absolute drawing origin.
