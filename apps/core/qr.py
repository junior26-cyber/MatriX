"""Générateur QR Code ISO/IEC 18004 pur Python (mode octet UTF-8, niveau de correction M).

Aucune dépendance externe : produit une matrice booléenne (pour le dessin vectoriel PDF)
et un SVG compact (pour l'affichage web compatible CSP).
"""

from __future__ import annotations

# Paramètres EC Level M : version -> (total_codewords, ec_per_block, g1_blocks, g1_data, g2_blocks, g2_data)
_VERSION_SPECS_M: dict[int, tuple[int, int, int, int, int, int]] = {
    1: (26, 10, 1, 16, 0, 0),
    2: (44, 16, 1, 28, 0, 0),
    3: (70, 26, 1, 44, 0, 0),
    4: (100, 18, 2, 32, 0, 0),
    5: (134, 24, 2, 43, 0, 0),
    6: (172, 16, 4, 27, 0, 0),
    7: (196, 18, 4, 31, 0, 0),
    8: (242, 22, 2, 38, 2, 39),
    9: (292, 22, 3, 36, 2, 37),
    10: (346, 26, 4, 43, 1, 44),
}

_ALIGNMENT_CENTERS: dict[int, tuple[int, ...]] = {
    1: (),
    2: (6, 18),
    3: (6, 22),
    4: (6, 26),
    5: (6, 30),
    6: (6, 34),
    7: (6, 22, 38),
    8: (6, 24, 42),
    9: (6, 26, 46),
    10: (6, 28, 50),
}

# Capacités en octets pour le mode Byte à EC level M (versions 1..10)
_BYTE_CAPACITY_M: dict[int, int] = {
    1: 14,
    2: 26,
    3: 42,
    4: 62,
    5: 84,
    6: 106,
    7: 122,
    8: 152,
    9: 180,
    10: 213,
}

# Tables exponentielles/logarithmiques pour GF(256) avec polynôme primitif 0x11D
_GF_EXP = [0] * 512
_GF_LOG = [0] * 256
_x = 1
for _i in range(255):
    _GF_EXP[_i] = _x
    _GF_LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _GF_EXP[_i] = _GF_EXP[_i - 255]


def _gf_mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def _rs_generator(degree: int) -> list[int]:
    poly = [1]
    for i in range(degree):
        next_poly = [0] * (len(poly) + 1)
        root = _GF_EXP[i]
        for idx, coeff in enumerate(poly):
            next_poly[idx] ^= coeff
            next_poly[idx + 1] ^= _gf_mul(coeff, root)
        poly = next_poly
    return poly


def _rs_remainder(data: list[int], ec_count: int) -> list[int]:
    generator = _rs_generator(ec_count)
    buffer = list(data) + [0] * ec_count
    for i in range(len(data)):
        factor = buffer[i]
        if factor == 0:
            continue
        for j, gen_coeff in enumerate(generator):
            buffer[i + j] ^= _gf_mul(gen_coeff, factor)
    return buffer[len(data) :]


def _select_version(byte_length: int) -> int:
    for version in range(1, 11):
        if byte_length <= _BYTE_CAPACITY_M[version]:
            return version
    raise ValueError(f"Données trop longues pour un QR code version 1-10 ({byte_length} octets).")


def _encode_data_codewords(payload: bytes, version: int) -> list[int]:
    _, _, g1_blocks, g1_data, g2_blocks, g2_data = _VERSION_SPECS_M[version]
    total_data_codewords = g1_blocks * g1_data + g2_blocks * g2_data
    count_bits = 8 if version <= 9 else 16

    bits = "0100"  # Mode Byte
    bits += f"{len(payload):0{count_bits}b}"
    for byte in payload:
        bits += f"{byte:08b}"

    max_bits = total_data_codewords * 8
    terminator_len = min(4, max_bits - len(bits))
    bits += "0" * terminator_len
    if len(bits) % 8 != 0:
        bits += "0" * (8 - (len(bits) % 8))

    codewords = [int(bits[i : i + 8], 2) for i in range(0, len(bits), 8)]
    pad_bytes = (0xEC, 0x11)
    pad_index = 0
    while len(codewords) < total_data_codewords:
        codewords.append(pad_bytes[pad_index % 2])
        pad_index += 1
    return codewords


def _interleave_with_ec(codewords: list[int], version: int) -> list[int]:
    _, ec_len, g1_blocks, g1_data, g2_blocks, g2_data = _VERSION_SPECS_M[version]
    data_blocks: list[list[int]] = []
    ec_blocks: list[list[int]] = []
    offset = 0
    for _ in range(g1_blocks):
        block = codewords[offset : offset + g1_data]
        offset += g1_data
        data_blocks.append(block)
        ec_blocks.append(_rs_remainder(block, ec_len))
    for _ in range(g2_blocks):
        block = codewords[offset : offset + g2_data]
        offset += g2_data
        data_blocks.append(block)
        ec_blocks.append(_rs_remainder(block, ec_len))

    result: list[int] = []
    max_data_len = max(len(block) for block in data_blocks)
    for i in range(max_data_len):
        for block in data_blocks:
            if i < len(block):
                result.append(block[i])
    for i in range(ec_len):
        for ec in ec_blocks:
            result.append(ec[i])
    return result


def _bch_format_bits(ec_level_bits: int, mask_pattern: int) -> int:
    data = (ec_level_bits << 3) | mask_pattern
    remainder = data << 10
    generator = 0b10100110111
    for bit in range(14, 9, -1):
        if remainder & (1 << bit):
            remainder ^= generator << (bit - 10)
    return ((data << 10) | remainder) ^ 0b101010000010010


def _bch_version_bits(version: int) -> int:
    remainder = version << 12
    generator = 0b1111100100101
    for bit in range(17, 11, -1):
        if remainder & (1 << bit):
            remainder ^= generator << (bit - 12)
    return (version << 12) | remainder


def _place_finder(modules: list[list[bool]], reserved: list[list[bool]], row: int, col: int) -> None:
    size = len(modules)
    for dr in range(-1, 8):
        for dc in range(-1, 8):
            r = row + dr
            c = col + dc
            if not (0 <= r < size and 0 <= c < size):
                continue
            reserved[r][c] = True
            if 0 <= dr <= 6 and 0 <= dc <= 6:
                is_border = dr in (0, 6) or dc in (0, 6)
                is_center = 2 <= dr <= 4 and 2 <= dc <= 4
                modules[r][c] = is_border or is_center
            else:
                modules[r][c] = False


def _place_alignment(modules: list[list[bool]], reserved: list[list[bool]], row: int, col: int) -> None:
    for dr in range(-2, 3):
        for dc in range(-2, 3):
            r = row + dr
            c = col + dc
            reserved[r][c] = True
            dist = max(abs(dr), abs(dc))
            modules[r][c] = dist in (0, 2)


def _apply_format_info(modules: list[list[bool]], mask_pattern: int) -> None:
    size = len(modules)
    # EC level M = 00
    fmt = _bch_format_bits(0b00, mask_pattern)
    coords_a = [
        (8, 0),
        (8, 1),
        (8, 2),
        (8, 3),
        (8, 4),
        (8, 5),
        (8, 7),
        (8, 8),
        (7, 8),
        (5, 8),
        (4, 8),
        (3, 8),
        (2, 8),
        (1, 8),
        (0, 8),
    ]
    coords_b = [
        (size - 1, 8),
        (size - 2, 8),
        (size - 3, 8),
        (size - 4, 8),
        (size - 5, 8),
        (size - 6, 8),
        (size - 7, 8),
        (8, size - 8),
        (8, size - 7),
        (8, size - 6),
        (8, size - 5),
        (8, size - 4),
        (8, size - 3),
        (8, size - 2),
        (8, size - 1),
    ]
    for i in range(15):
        bit = bool((fmt >> (14 - i)) & 1)
        r_a, c_a = coords_a[i]
        r_b, c_b = coords_b[i]
        modules[r_a][c_a] = bit
        modules[r_b][c_b] = bit


def _apply_version_info(modules: list[list[bool]], reserved: list[list[bool]], version: int) -> None:
    if version < 7:
        return
    size = len(modules)
    info = _bch_version_bits(version)
    for i in range(18):
        bit = bool((info >> i) & 1)
        row = i // 3
        col = size - 11 + (i % 3)
        modules[row][col] = bit
        reserved[row][col] = True
        modules[col][row] = bit
        reserved[col][row] = True


def _mask_condition(mask_pattern: int, row: int, col: int) -> bool:
    if mask_pattern == 0:
        return (row + col) % 2 == 0
    if mask_pattern == 1:
        return row % 2 == 0
    if mask_pattern == 2:
        return col % 3 == 0
    if mask_pattern == 3:
        return (row + col) % 3 == 0
    if mask_pattern == 4:
        return ((row // 2) + (col // 3)) % 2 == 0
    if mask_pattern == 5:
        return ((row * col) % 2) + ((row * col) % 3) == 0
    if mask_pattern == 6:
        return (((row * col) % 2) + ((row * col) % 3)) % 2 == 0
    return (((row + col) % 2) + ((row * col) % 3)) % 2 == 0


def _penalty_score(modules: list[list[bool]]) -> int:
    size = len(modules)
    score = 0
    for row in range(size):
        run_len = 1
        for col in range(1, size):
            if modules[row][col] == modules[row][col - 1]:
                run_len += 1
            else:
                if run_len >= 5:
                    score += run_len - 2
                run_len = 1
        if run_len >= 5:
            score += run_len - 2
    for col in range(size):
        run_len = 1
        for row in range(1, size):
            if modules[row][col] == modules[row - 1][col]:
                run_len += 1
            else:
                if run_len >= 5:
                    score += run_len - 2
                run_len = 1
        if run_len >= 5:
            score += run_len - 2
    for row in range(size - 1):
        for col in range(size - 1):
            val = modules[row][col]
            if val == modules[row][col + 1] == modules[row + 1][col] == modules[row + 1][col + 1]:
                score += 3
    dark = sum(1 for row in modules for cell in row if cell)
    total = size * size
    deviation = abs(dark * 100 // total - 50) // 5
    score += deviation * 10
    return score


def generer_matrice_qr(data: str) -> list[list[bool]]:
    """Retourne une matrice carrée de booléens représentant le QR code."""
    payload = data.encode("utf-8")
    version = _select_version(len(payload))
    size = 17 + 4 * version
    codewords = _encode_data_codewords(payload, version)
    stream = _interleave_with_ec(codewords, version)
    bit_stream = "".join(f"{byte:08b}" for byte in stream)

    base_modules = [[False] * size for _ in range(size)]
    reserved = [[False] * size for _ in range(size)]

    # Finder patterns
    _place_finder(base_modules, reserved, 0, 0)
    _place_finder(base_modules, reserved, 0, size - 7)
    _place_finder(base_modules, reserved, size - 7, 0)

    # Timing patterns
    for i in range(8, size - 8):
        val = i % 2 == 0
        base_modules[6][i] = val
        reserved[6][i] = True
        base_modules[i][6] = val
        reserved[i][6] = True

    # Alignment patterns
    centers = _ALIGNMENT_CENTERS[version]
    for r in centers:
        for c in centers:
            if not reserved[r][c]:
                _place_alignment(base_modules, reserved, r, c)

    # Format info reservation + dark module
    for i in range(9):
        if i != 6:
            reserved[8][i] = True
            reserved[i][8] = True
    for i in range(size - 8, size):
        reserved[8][i] = True
    for i in range(size - 7, size):
        reserved[i][8] = True
    base_modules[4 * version + 9][8] = True
    reserved[4 * version + 9][8] = True

    _apply_version_info(base_modules, reserved, version)

    # Placement des bits en zigzag
    bit_index = 0
    upward = True
    col = size - 1
    while col > 0:
        if col == 6:
            col -= 1
        row_range = range(size - 1, -1, -1) if upward else range(size)
        for row in row_range:
            for offset in (0, -1):
                c = col + offset
                if not reserved[row][c] and bit_index < len(bit_stream):
                    base_modules[row][c] = bit_stream[bit_index] == "1"
                    bit_index += 1
        upward = not upward
        col -= 2

    best_matrix = None
    best_score = None
    for mask in range(8):
        candidate = [row[:] for row in base_modules]
        for row in range(size):
            for col_idx in range(size):
                if not reserved[row][col_idx] and _mask_condition(mask, row, col_idx):
                    candidate[row][col_idx] = not candidate[row][col_idx]
        _apply_format_info(candidate, mask)
        score = _penalty_score(candidate)
        if best_score is None or score < best_score:
            best_score = score
            best_matrix = candidate
    return best_matrix or base_modules


def generer_qr_svg(data: str, *, quiet_zone: int = 4, fill: str = "#0f172a") -> str:
    """Retourne un SVG propre, autonome et compatible CSP `img-src 'self'`."""
    matrix = generer_matrice_qr(data)
    size = len(matrix)
    total = size + 2 * quiet_zone
    paths = []
    for r, row in enumerate(matrix):
        for c, cell in enumerate(row):
            if cell:
                paths.append(f"M{c + quiet_zone},{r + quiet_zone}h1v1h-1z")
    path_data = "".join(paths)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {total} {total}" '
        f'width="160" height="160" shape-rendering="crispEdges" role="img" '
        f'aria-label="QR code de vérification">'
        f'<rect width="{total}" height="{total}" fill="#ffffff"/>'
        f'<path d="{path_data}" fill="{fill}"/>'
        f"</svg>"
    )
