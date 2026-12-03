"""
APB Height Generator
Creates APB-ready CSV files with exactly 20 servo height values per row.
Matches the Pinbed_Servo code format: s1_in,s2_in,...,s20_in

Usage examples:
  python apb_height_tool.py --shape flat --height 0
  python apb_height_tool.py --shape dome
  python apb_height_tool.py --shape slope
  python apb_height_tool.py --shape wave
  python apb_height_tool.py --shape custom --values 0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0

Optional direct upload, only if your laptop is connected to ESP32_DEV Wi-Fi:
  python apb_height_tool.py --shape dome --upload
"""

import argparse
import csv
import math
import os
import sys
from urllib import request, error
import uuid

NUM_SERVOS = 20
ROWS = 4
COLS = 5
DEFAULT_OUT = "Book1.csv"
ESP32_DEFAULT_IP = "192.168.4.1"

# Conservative limits based on the sample CSV you were given (+/-0.5 to +/-0.7).
# You can increase later after Princess confirms safe travel.
MIN_HEIGHT = -0.70
MAX_HEIGHT = 0.70


def clamp(x):
    return max(MIN_HEIGHT, min(MAX_HEIGHT, float(x)))


def round3(x):
    return round(clamp(x), 3)


def shape_flat(height=0.0):
    return [round3(height)] * NUM_SERVOS


def shape_dome():
    vals = []
    center_r = (ROWS - 1) / 2.0
    center_c = (COLS - 1) / 2.0
    max_dist = math.sqrt(center_r**2 + center_c**2)
    for r in range(ROWS):
        for c in range(COLS):
            dist = math.sqrt((r - center_r)**2 + (c - center_c)**2)
            # edges about 0.25, center about 0.65
            h = 0.65 - 0.40 * (dist / max_dist)
            vals.append(round3(h))
    return vals


def shape_slope():
    vals = []
    for r in range(ROWS):
        for c in range(COLS):
            # left low, right high
            h = -0.50 + (c / (COLS - 1)) * 1.00
            vals.append(round3(h))
    return vals


def shape_wave():
    vals = []
    for r in range(ROWS):
        for c in range(COLS):
            h = 0.50 * math.sin((c / (COLS - 1)) * math.pi)
            vals.append(round3(h))
    return vals


def shape_valley():
    vals = []
    center_c = (COLS - 1) / 2.0
    for r in range(ROWS):
        for c in range(COLS):
            dist = abs(c - center_c)
            # middle low, sides higher
            h = -0.45 + 0.28 * dist
            vals.append(round3(h))
    return vals


def shape_test_one_pin(pin_number=1, height=0.2):
    vals = [0.0] * NUM_SERVOS
    idx = int(pin_number) - 1
    if idx < 0 or idx >= NUM_SERVOS:
        raise ValueError("pin number must be 1 through 20")
    vals[idx] = round3(height)
    return vals


def parse_custom(values_text):
    parts = [p.strip() for p in values_text.split(',') if p.strip() != '']
    if len(parts) != NUM_SERVOS:
        raise ValueError(f"custom needs exactly {NUM_SERVOS} numbers, got {len(parts)}")
    return [round3(float(p)) for p in parts]


def write_csv(path, values, two_way=False):
    if len(values) != NUM_SERVOS:
        raise ValueError(f"Expected {NUM_SERVOS} values, got {len(values)}")
    with open(path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(values)
        if two_way:
            writer.writerow([round3(-v) for v in values])


def print_matrix(values):
    print("\n20 servo height values, inches:")
    for r in range(ROWS):
        row = values[r*COLS:(r+1)*COLS]
        print("  " + "  ".join(f"{v:>6.3f}" for v in row))
    print("\nCSV row:")
    print(",".join(str(v) for v in values))


def upload_file_to_esp32(csv_path, ip):
    # Multipart/form-data upload with field name "csv", matching webpage.h.
    boundary = "----APBFormBoundary" + uuid.uuid4().hex
    with open(csv_path, "rb") as f:
        file_bytes = f.read()
    filename = os.path.basename(csv_path)
    body = b"".join([
        f"--{boundary}\r\n".encode(),
        f'Content-Disposition: form-data; name="csv"; filename="{filename}"\r\n'.encode(),
        b"Content-Type: text/csv\r\n\r\n",
        file_bytes,
        b"\r\n",
        f"--{boundary}--\r\n".encode(),
    ])
    url = f"http://{ip}/upload"
    req = request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
    req.add_header("Content-Length", str(len(body)))
    with request.urlopen(req, timeout=8) as resp:
        return resp.status, resp.read().decode(errors="replace")


def build_values(args):
    if args.shape == "flat":
        return shape_flat(args.height)
    if args.shape == "dome":
        return shape_dome()
    if args.shape == "slope":
        return shape_slope()
    if args.shape == "wave":
        return shape_wave()
    if args.shape == "valley":
        return shape_valley()
    if args.shape == "onepin":
        return shape_test_one_pin(args.pin, args.height)
    if args.shape == "custom":
        if not args.values:
            raise ValueError("--values is required for --shape custom")
        return parse_custom(args.values)
    raise ValueError("Unknown shape")


def main():
    parser = argparse.ArgumentParser(description="Generate APB 20-servo CSV height file.")
    parser.add_argument("--shape", choices=["flat", "dome", "slope", "wave", "valley", "onepin", "custom"], default="flat")
    parser.add_argument("--height", type=float, default=0.0, help="flat height or onepin height in inches")
    parser.add_argument("--pin", type=int, default=1, help="pin number for --shape onepin, 1 to 20")
    parser.add_argument("--values", default="", help="20 comma-separated values for --shape custom")
    parser.add_argument("--out", default=DEFAULT_OUT, help="output CSV filename")
    parser.add_argument("--two-way", action="store_true", help="write second row with negative values, like Princess sample")
    parser.add_argument("--upload", action="store_true", help="upload to ESP32 /upload after generating")
    parser.add_argument("--ip", default=ESP32_DEFAULT_IP, help="ESP32 IP address")
    args = parser.parse_args()

    try:
        values = build_values(args)
        write_csv(args.out, values, two_way=args.two_way)
        print(f"Generated {args.out}")
        print_matrix(values)
        if args.upload:
            print(f"\nUploading {args.out} to http://{args.ip}/upload ...")
            status, text = upload_file_to_esp32(args.out, args.ip)
            print(f"Upload response status: {status}")
            print(text)
            print("Now open the APB page and press Forward, or POST /csvNext.")
    except Exception as exc:
        print("ERROR:", exc)
        sys.exit(1)


if __name__ == "__main__":
    main()
