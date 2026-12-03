"""
STL to the American Pinbed CSV converter

This version:
1. Reads an STL/OBJ file.
2. Automatically fits the 4x5 pin grid over the STL shape.
3. Samples the STL surface height at each pin location.
4. Converts final heights into movement amounts.
5. Writes Book1.csv for playback.

To run it:
1. Alt D
2. cmd
3. cad_to_apb_csv.py NAMEOFFILE.STL

new Book1.csv will be created in the same folder as the STL file.
"""

import argparse #Use this STL file and save the output with this name
import csv # how  program writes the final list of servo heights
import numpy as np
import trimesh

NUM_ROWS = 4
NUM_COLS = 5

MIN_HEIGHT = 0.0
MAX_HEIGHT = 2.0

INCREMENT_STEP = 0.01 #Pins move in small steps of 0.01 inches instead of all at once
PIN_ORDER = list(range(20))

def clamp(value: float) -> float: # makes sure the program never tells a servo to move lower than the minimum height or higher than the maximum height
    return max(MIN_HEIGHT, min(MAX_HEIGHT, value))

def make_pin_grid_from_mesh_bounds(vertices: np.ndarray): #
    # Find the STL size/location in X and Y.
    x_min, y_min = vertices[:, 0].min(), vertices[:, 1].min()
    x_max, y_max = vertices[:, 0].max(), vertices[:, 1].max()

    # Create 5 X sample points across the STL.
    xs = np.linspace(x_min, x_max, NUM_COLS)

    # Create 4 Y sample points across the STL.
    ys = np.linspace(y_min, y_max, NUM_ROWS)

    points = []

    # Row-major order: first row left to right, then second row, etc.
    for y in ys:
        for x in xs:
            points.append((x, y))

    return points


def z_intersections_for_xy(vertices: np.ndarray, faces: np.ndarray, x: float, y: float):
    zs = []
    p = np.array([x, y], dtype=float)

    for face in faces:
        tri = vertices[face] # Gets the three corners of the current triangle
        xy = tri[:, :2]
        z = tri[:, 2]

        if x < xy[:, 0].min() or x > xy[:, 0].max():
            continue
        if y < xy[:, 1].min() or y > xy[:, 1].max():
            continue

        a, b, c = xy[0], xy[1], xy[2]

        v0 = b - a
        v1 = c - a
        v2 = p - a

        den = v0[0] * v1[1] - v1[0] * v0[1]

        if abs(den) < 1e-12:
            continue
        u = (v2[0] * v1[1] - v1[0] * v2[1]) / den
        v = (v0[0] * v2[1] - v2[0] * v0[1]) / den
        w = 1.0 - u - v

        eps = 1e-9

        if u >= -eps and v >= -eps and w >= -eps:
            zi = w * z[0] + u * z[1] + v * z[2]
            zs.append(float(zi))

    return zs

def mesh_to_heights(mesh_path: str):
    mesh = trimesh.load(mesh_path, force="mesh")

    if mesh.is_empty:
        raise ValueError("Mesh loaded empty. Export the desired Fusion part as STL/OBJ and try again.")

    vertices = np.asarray(mesh.vertices, dtype=float)
    faces = np.asarray(mesh.faces, dtype=int)

    # Use STL bounds instead of fixed 1-inch grid.
    pin_points = make_pin_grid_from_mesh_bounds(vertices)

    raw_heights = []

    for x, y in pin_points:
        zs = z_intersections_for_xy(vertices, faces, x, y)

        if not zs:
            height = 0.0
        else:
            height = max(zs)

        raw_heights.append(height) # save pins height

    # Normalize so the lowest sampled point becomes 0.
    min_sampled_height = min(raw_heights)
    normalized_heights = [h - min_sampled_height for h in raw_heights]

    # Clamp to safe machine limits.
    safe_heights = [round(clamp(h), 3) for h in normalized_heights]

    # Reorder if needed.
    ordered = [safe_heights[i] for i in PIN_ORDER]

    return ordered, pin_points


def generate_incremental_rows(final_heights, step=0.01):
    rows = []

    max_height = max(abs(h) for h in final_heights)
    max_steps = int(np.ceil(max_height / step))

    for step_number in range(1, max_steps + 1):
        current_row = []

        for target in final_heights:
            already_moved = (step_number - 1) * step
            remaining = abs(target) - already_moved

            if remaining >= step:
                move_amount = step
            elif remaining > 0:
                move_amount = remaining
            else:
                move_amount = 0.0

            if target < 0:
                move_amount = -move_amount

            current_row.append(round(move_amount, 3))

        rows.append(current_row)

    return rows

def write_incremental_csv(rows, output_path: str):
    with open(output_path, "w", newline="") as f:
        writer = csv.writer(f)

        for row in rows:
            writer.writerow(row)

def main():  # Main function that runs the whole program.
    parser = argparse.ArgumentParser(description="Convert STL/OBJ shape into Pinbed movement CSV.")  # Creates command-line input settings
    parser.add_argument("mesh", help="Path to STL/OBJ file") 
    parser.add_argument("-o", "--output", default="Book1.csv", help="Output CSV file name")  
    args = parser.parse_args()  # Reads the user's command-line inputs

    final_heights, points = mesh_to_heights(args.mesh)

    incremental_rows = generate_incremental_rows(final_heights, step=INCREMENT_STEP) 

    write_incremental_csv(incremental_rows, args.output)  # Write the movement steps into the CSV file.

    print("Input mesh:", args.mesh)  # Show which STL/OBJ file was used.
    print("Output CSV:", args.output)  # Show the name of the CSV file created.
    print("Pin count:", len(final_heights))  # Show how many pins were calculated.
    print("Increment step:", INCREMENT_STEP)  # Show the movement step size.
    print("Number of movement rows:", len(incremental_rows))  # Show how many CSV rows were created.
    print("Final target heights:")  # Label the final height values.
    print(",".join(str(h) for h in final_heights))  # Print all final pin heights in one line.
    print("\nNOTE: Grid is now fitted across STL bounds automatically.")  # Remind user the grid fits the STL size.

if __name__ == "__main__":
    main()