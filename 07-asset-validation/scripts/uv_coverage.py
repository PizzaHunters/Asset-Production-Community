"""UV0 area inside the unit tile. No image resolution or Blender state required."""
from math import fsum
import re

MAX_TRIANGLES = 100_000
MAX_WORK = 5_000_000
MAX_STORED = 400_000
TILE = ((0, 0), (1, 0), (1, 1), (0, 1))


def texture_set(names):
    """Only merge slots with an unambiguous project texture-set name."""
    prefixes = {}
    for name in names:
        match = re.fullmatch(r"(T_[A-Za-z][A-Za-z0-9_]*?)_(?:D|DA|N|ORM|Mask|A|R|M|AO|E|S|B)"
                             r"\.[a-z0-9]+(?:\.\d{3})?", name, re.I)
        if match:
            prefixes.setdefault(match[1].casefold(), match[1])
    return next(iter(prefixes.values())) if len(prefixes) == 1 else None


def signed_area(poly):
    return 0.5 * fsum(poly[i-1][0] * y - poly[i-1][1] * x
                      for i, (x, y) in enumerate(poly))


def split(poly, a, b):
    """Split a convex polygon into the parts left and right of oriented line AB."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    left, right = [], []
    x, y = poly[-1]
    prev = dx * (y - a[1]) - dy * (x - a[0])
    for point in poly:
        u, v = point
        side = dx * (v - a[1]) - dy * (u - a[0])
        if (prev < 0 < side) or (side < 0 < prev):
            t = prev / (prev - side)
            hit = (x + (u - x) * t, y + (v - y) * t)
            left.append(hit)
            right.append(hit)
        if side >= 0:
            left.append(point)
        if side <= 0:
            right.append(point)
        x, y, prev = u, v, side
    return left, right


def subtract(poly, triangle):
    """Keep only the parts outside a counterclockwise triangle, without overlap."""
    for i, point in enumerate(triangle):
        poly, outside = split(poly, triangle[i-1], point)
        if len(outside) >= 3 and signed_area(outside) > 1e-15:
            yield outside
        if len(poly) < 3 or signed_area(poly) <= 1e-15:
            return


def union_percent(triangles):
    """Sweep in U. Subtract earlier triangles from each new one before summing."""
    if len(triangles) > MAX_TRIANGLES:
        return None
    boxes = []
    for tri in triangles:
        area = signed_area(tri)
        if abs(area) <= 5e-15:
            continue
        u, v = zip(*tri)
        lo, hi = max(0, min(u)), min(1, max(u))
        low, high = max(0, min(v)), min(1, max(v))
        if hi > lo and high > low:
            boxes.append((lo, hi, low, high, tri if area > 0 else tri[::-1]))
    boxes.sort(key=lambda box: box[0])
    active, areas, work = [], [], 0
    for lo, hi, low, high, tri in boxes:
        poly = tri
        if any(x < 0 or x > 1 or y < 0 or y > 1 for x, y in tri):
            for i, point in enumerate(TILE):
                poly, _ = split(poly, TILE[i-1], point)
                if len(poly) < 3:
                    break
        if len(poly) < 3 or signed_area(poly) <= 1e-15:
            continue
        work += len(active)
        if work > MAX_WORK:
            return None
        active = [box for box in active if box[0] > lo]
        pieces = [poly]
        for _, bottom, top, other in active:
            if top <= low or bottom >= high:
                continue
            work += 10 * len(pieces)
            if work > MAX_WORK:
                return None
            pieces = [p for part in pieces for p in subtract(part, other)]
            if not pieces:
                break
        if pieces:
            areas.append(fsum(signed_area(piece) for piece in pieces))
            active.append((hi, low, high, tri))
    # FBX UVs are float32. Keep four decimal places in percentage points.
    return round(min(100.0, 100 * fsum(areas)), 4)


class Coverage:
    """Collect plain UV coordinates between Blender resets. No partial group scores."""

    def __init__(self):
        self.groups = {}
        self.stored = 0
        self.unresolved = set()

    def measure(self, mesh, parts):
        records = []
        mixed = None in parts and len(parts) > 1
        if mixed:
            self.unresolved.update(name.casefold() for name in parts if name)
        for name, triangles in parts.items():
            value = union_percent(triangles)
            record = {"texture_set": name, "local_percent": value, "percent": value}
            records.append(record)
            if name is None:
                if mixed:
                    record.update(percent=None, unresolved=True)
                continue
            members, combined = self.groups.setdefault(name.casefold(), ([], []))
            members.append(record)
            if combined is None:
                continue
            if (value is None or len(combined) + len(triangles) > MAX_TRIANGLES
                    or self.stored + len(triangles) > MAX_STORED):
                self.stored -= len(combined)
                self.groups[name.casefold()] = members, None
            else:
                combined.extend(triangles)
                self.stored += len(triangles)
        mesh["uv_sets"] = records
        if len(records) == 1:
            mesh["uv_utilization"] = records[0]["local_percent"]

    def finish(self):
        for key, (members, combined) in self.groups.items():
            if key in self.unresolved:
                for record in members:
                    record.update(percent=None, unresolved=True)
            elif len(members) > 1:
                total = union_percent(combined) if combined is not None else None
                for record in members:
                    record["percent"] = total
