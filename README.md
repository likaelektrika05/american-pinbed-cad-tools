# American Pinbed: CAD to Pin-Height CSV Tools

**Where:** NSF HAMMER Engineering Research Center REU, The Ohio State University
**When:** Summer 2026

Python tools I wrote for the **American Pinbed (APB)**, a reconfigurable pin-bed forming tool with
20 servo-driven pins in a 4 × 5 grid. The APB reads a CSV file with 20 pin heights (in inches) and moves the pins to match.

Before this, the pin heights were typed into Excel by hand. These tools make the CSV automatically:
first from simple test shapes, then straight from a CAD model.

```
Fusion 360 shape → export STL → cad_to_apb_csv.py → Book1.csv → APB web page → pins move
```

## Tools

### 1. `apb_height_tool.py`: test-shape generator

Makes a one-row CSV with 20 target heights for simple shapes. Good for safe first tests on the machine
and for checking the servo order.

| Shape | What it does |
|-------|--------------|
| `flat` | all pins at one height (safest test) |
| `onepin` | only one pin moves, to check the pin mapping |
| `dome` | center high, edges low |
| `slope` | left low, right high |
| `wave` | sine wave across the columns |
| `valley` | middle low, sides high |
| `custom` | your own 20 values |

```
python apb_height_tool.py --shape dome --out Book1.csv
python apb_height_tool.py --shape onepin --pin 1 --height 0.2
python apb_height_tool.py --shape custom --values 0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0
```

Heights are clamped to ±0.7 in for safety. It prints the 4 × 5 height grid so you can check it before uploading.
With `--upload`, it also sends the file straight to the APB's ESP32 web server (when the laptop is on the APB Wi-Fi).

### 2. `cad_to_apb_csv.py`: CAD (STL) to pin heights

Reads an STL or OBJ mesh of the shape you want to form and turns it into pin movements.

How it works:
1. **Fit the grid:** places the 4 × 5 pin grid evenly across the shape's X–Y size.
2. **Sample the surface:** for each pin, finds the triangles above that point (barycentric point-in-triangle test)
   and takes the highest surface Z.
3. **Normalize:** shifts all heights so the lowest pin is at 0, then clamps to the safe range (0 to 2 in).
4. **Break into small steps:** splits each move into 0.01 in steps, so all pins rise gradually together
   instead of jumping. Each CSV row is one step.

```
python cad_to_apb_csv.py examples/Vshape1.stl -o Book1.csv
```

Example output for the V-shape in `examples/`:

```
Pin count: 20
Number of movement rows: 200
Final target heights:
2.0,2.0,0.0,2.0,2.0,2.0,2.0,0.0,2.0,2.0,2.0,2.0,0.0,2.0,2.0,2.0,2.0,0.0,2.0,2.0
```

The middle column stays down and the outer columns rise, making the V.

## Files

| File | What it is |
|------|------------|
| `apb_height_tool.py` | test-shape CSV generator |
| `cad_to_apb_csv.py` | STL → pin-height CSV converter |
| `examples/Vshape1.stl` | sample V-shape exported from Fusion 360 |
| `examples/generated_csv/` | sample CSVs from the shape generator |
| `requirements.txt` | Python packages |

## Setup

```
pip install -r requirements.txt
```

`apb_height_tool.py` only needs standard Python. `cad_to_apb_csv.py` needs `numpy` and `trimesh`.

## Notes

- Pin order is row-major: pins 1–5 are the first row, 6–10 the second, and so on.
  If the real servo order is different, change `PIN_ORDER` in `cad_to_apb_csv.py`.
- Always test with `flat` and `onepin` first before running a new shape on the machine.
- The APB firmware (ESP32 + servo driver) is not part of this repo. These tools only make the CSV files it reads.

## What I'd do next

- Use the real pin spacing instead of stretching the grid over the part
- Support more pins and different grid sizes
- Show a 3D preview of the pin heights before sending them to the machine

## Thanks

Thanks to my mentor Princess Munnie Maiga and to Dr. Vishnu Ramasamy at the NSF HAMMER ERC.
