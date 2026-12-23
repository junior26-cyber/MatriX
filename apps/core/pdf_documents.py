"""Générateur PDF 1.4 serveur pur Python (sans dépendance externe) — design Industrial Precision.

Supporte :
- Encodage WinAnsiEncoding (accents français)
- Multi-pages pour les factures longues
- QR code vectoriel haute précision pour la vérification d'authenticité HMAC-SHA256
- Formatage XOF (FCFA)
"""

from __future__ import annotations

from apps.core.authenticity import formater_code_controle
from apps.core.qr import generer_matrice_qr
from apps.core.templatetags.matrix_ui import fcfa, quantite_fr

PAGE_WIDTH = 595.28  # A4 portrait (pt)
PAGE_HEIGHT = 841.89
MARGIN_X = 42.0
CONTENT_WIDTH = PAGE_WIDTH - 2 * MARGIN_X

# Palette Industrial Precision (RGB normalisé 0..1)
COL_SLATE = (0.118, 0.161, 0.231)  # #1E293B
COL_INK = (0.059, 0.090, 0.165)  # #0F172A
COL_MUTED = (0.278, 0.333, 0.412)  # #475569
COL_AMBER = (0.851, 0.467, 0.024)  # #D97706
COL_BORDER = (0.886, 0.902, 0.925)  # #E2E6EC
COL_BG = (0.957, 0.961, 0.969)  # #F4F5F7
COL_SURFACE = (1.0, 1.0, 1.0)  # #FFFFFF
COL_SUCCESS = (0.082, 0.502, 0.239)  # #15803D
COL_SUCCESS_BG = (0.863, 0.988, 0.906)  # #DCFCE7
COL_WHITE = (1.0, 1.0, 1.0)


def _winansi_escape(text: str) -> bytes:
    """Encode une chaîne en WinAnsi (cp1252) et échappe les caractères spéciaux PDF."""
    cleaned = (
        str(text or "")
        .replace("\u00a0", " ")
        .replace("\u202f", " ")
        .replace("→", "->")
        .replace("—", "-")
        .replace("–", "-")
        .replace("×", "x")
        .replace("’", "'")
        .replace("“", '"')
        .replace("”", '"')
    )
    raw = cleaned.encode("cp1252", errors="replace")
    out = bytearray()
    for byte in raw:
        if byte in (0x28, 0x29, 0x5C):  # ( ) \
            out.append(0x5C)
        out.append(byte)
    return bytes(out)


class _PageCanvas:
    """Accumulateur léger d'opérateurs PDF pour une page A4."""

    def __init__(self) -> None:
        self.ops: list[bytes] = []

    def _rgb(self, color: tuple[float, float, float]) -> str:
        return f"{color[0]:.3f} {color[1]:.3f} {color[2]:.3f}"

    def rect(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        *,
        fill: tuple[float, float, float] | None = None,
        stroke: tuple[float, float, float] | None = None,
        line_width: float = 0.75,
    ) -> None:
        cmds = [b"q"]
        if stroke is not None:
            cmds.append(f"{line_width:.2f} w {self._rgb(stroke)} RG".encode("ascii"))
        if fill is not None:
            cmds.append(f"{self._rgb(fill)} rg".encode("ascii"))
        op = "B" if (fill is not None and stroke is not None) else ("f" if fill is not None else "S")
        cmds.append(f"{x:.2f} {y:.2f} {w:.2f} {h:.2f} re {op}".encode("ascii"))
        cmds.append(b"Q")
        self.ops.append(b" ".join(cmds))

    def line(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        *,
        color: tuple[float, float, float] = COL_BORDER,
        width: float = 0.75,
    ) -> None:
        self.ops.append(
            f"q {width:.2f} w {self._rgb(color)} RG {x1:.2f} {y1:.2f} m {x2:.2f} {y2:.2f} l S Q".encode(
                "ascii"
            )
        )

    def text(
        self,
        x: float,
        y: float,
        content: str,
        *,
        font: str = "F1",
        size: float = 10.0,
        color: tuple[float, float, float] = COL_INK,
        align: str = "left",
    ) -> None:
        if align == "right":
            # Estimation fiable pour Helvetica / Courier
            approx_char_w = size * (0.60 if font == "F3" else 0.50)
            x -= len(str(content or "")) * approx_char_w
        elif align == "center":
            approx_char_w = size * (0.60 if font == "F3" else 0.50)
            x -= (len(str(content or "")) * approx_char_w) / 2
        escaped = _winansi_escape(content)
        self.ops.append(
            b"q "
            + f"{self._rgb(color)} rg BT /{font} {size:.2f} Tf 1 0 0 1 {x:.2f} {y:.2f} Tm (".encode("ascii")
            + escaped
            + b") Tj ET Q"
        )

    def qr_code(self, x: float, y: float, box_size: float, payload: str) -> None:
        matrix = generer_matrice_qr(payload)
        size = len(matrix)
        quiet = 2
        total_modules = size + 2 * quiet
        cell = box_size / total_modules
        self.rect(x, y, box_size, box_size, fill=COL_WHITE, stroke=COL_BORDER, line_width=0.75)
        path_cmds = [b"q", f"{self._rgb(COL_INK)} rg".encode("ascii")]
        for r, row in enumerate(matrix):
            for c, dark in enumerate(row):
                if dark:
                    rx = x + (c + quiet) * cell
                    ry = y + box_size - (r + quiet + 1) * cell
                    path_cmds.append(f"{rx:.2f} {ry:.2f} {cell + 0.05:.2f} {cell + 0.05:.2f} re".encode("ascii"))
        path_cmds.append(b"f Q")
        self.ops.append(b" ".join(path_cmds))

    def content_bytes(self) -> bytes:
        return b"\n".join(self.ops)


def _assemble_pdf(pages: list[_PageCanvas]) -> bytes:
    """Assemble un document PDF 1.4 complet avec table xref et polices standard."""
    objects: list[bytes] = []

    def add_obj(body: bytes) -> int:
        objects.append(body)
        return len(objects)

    # Polices Type1 standard (WinAnsiEncoding pour les accents français)
    font_regular = add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    font_bold = add_obj(
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"
    )
    font_mono = add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier /Encoding /WinAnsiEncoding >>")

    pages_id = len(objects) + 1
    add_obj(b"PLACEHOLDER_PAGES")

    page_ids: list[int] = []
    for page in pages:
        stream = page.content_bytes()
        content_id = add_obj(
            f"<< /Length {len(stream)} >>\nstream\n".encode("ascii") + stream + b"\nendstream"
        )
        page_id = add_obj(
            (
                f"<< /Type /Page /Parent {pages_id} 0 R "
                f"/MediaBox [0 0 {PAGE_WIDTH:.2f} {PAGE_HEIGHT:.2f}] "
                f"/Resources << /Font << /F1 {font_regular} 0 R /F2 {font_bold} 0 R /F3 {font_mono} 0 R >> >> "
                f"/Contents {content_id} 0 R >>"
            ).encode("ascii")
        )
        page_ids.append(page_id)

    kids = " ".join(f"{pid} 0 R" for pid in page_ids)
    objects[pages_id - 1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode("ascii")
    catalog_id = add_obj(f"<< /Type /Catalog /Pages {pages_id} 0 R >>".encode("ascii"))

    buf = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for idx, body in enumerate(objects, start=1):
        offsets.append(len(buf))
        buf.extend(f"{idx} 0 obj\n".encode("ascii"))
        buf.extend(body)
        buf.extend(b"\nendobj\n")

    xref_pos = len(buf)
    buf.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    buf.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.extend(f"{off:010d} 00000 n \n".encode("ascii"))

    buf.extend(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root {catalog_id} 0 R >>\n"
            f"startxref\n{xref_pos}\n%%EOF\n"
        ).encode("ascii")
    )
    return bytes(buf)


def _draw_header(page: _PageCanvas, *, doc_type_label: str, doc_number: str, status_label: str) -> None:
    page.rect(0, PAGE_HEIGHT - 96, PAGE_WIDTH, 96, fill=COL_SLATE)
    page.rect(0, PAGE_HEIGHT - 100, PAGE_WIDTH, 4, fill=COL_AMBER)

    # Marque M
    page.rect(MARGIN_X, PAGE_HEIGHT - 68, 36, 36, fill=COL_AMBER)
    page.text(MARGIN_X + 18, PAGE_HEIGHT - 56, "M", font="F2", size=20, color=COL_WHITE, align="center")

    page.text(MARGIN_X + 48, PAGE_HEIGHT - 48, "MatriX", font="F2", size=22, color=COL_WHITE)
    page.text(
        MARGIN_X + 48,
        PAGE_HEIGHT - 64,
        "NEGOCE DE MATERIAUX DE CONSTRUCTION  |  XOF (FCFA)",
        font="F1",
        size=8.5,
        color=(0.796, 0.835, 0.882),
    )

    # Cartouche document à droite
    page.text(
        PAGE_WIDTH - MARGIN_X,
        PAGE_HEIGHT - 42,
        doc_type_label.upper(),
        font="F2",
        size=9,
        color=(0.984, 0.749, 0.141),
        align="right",
    )
    page.text(
        PAGE_WIDTH - MARGIN_X,
        PAGE_HEIGHT - 60,
        doc_number,
        font="F3",
        size=13,
        color=COL_WHITE,
        align="right",
    )
    page.text(
        PAGE_WIDTH - MARGIN_X,
        PAGE_HEIGHT - 75,
        f"Statut : {status_label}",
        font="F1",
        size=8.5,
        color=(0.886, 0.902, 0.925),
        align="right",
    )


def _draw_authenticity_footer(
    page: _PageCanvas,
    *,
    verification_url: str,
    signature: str,
    page_num: int,
    total_pages: int,
) -> None:
    box_y = 44.0
    box_h = 98.0
    page.rect(MARGIN_X, box_y, CONTENT_WIDTH, box_h, fill=COL_BG, stroke=COL_BORDER, line_width=0.75)
    page.rect(MARGIN_X, box_y, 3.5, box_h, fill=COL_AMBER)

    qr_size = 82.0
    qr_x = PAGE_WIDTH - MARGIN_X - qr_size - 8
    qr_y = box_y + 8
    page.qr_code(qr_x, qr_y, qr_size, verification_url)

    text_x = MARGIN_X + 14
    page.text(
        text_x,
        box_y + 78,
        "CERTIFICAT D'AUTHENTICITE MATRIX (ANTI-FRAUDE)",
        font="F2",
        size=8.5,
        color=COL_SLATE,
    )
    page.text(
        text_x,
        box_y + 62,
        "Scannez le QR code ci-contre pour verifier l'integrite et le statut officiel",
        font="F1",
        size=8.5,
        color=COL_MUTED,
    )
    page.text(
        text_x,
        box_y + 50,
        "de ce document directement depuis le serveur MatriX.",
        font="F1",
        size=8.5,
        color=COL_MUTED,
    )
    page.text(
        text_x,
        box_y + 30,
        f"Code de controle HMAC : {formater_code_controle(signature)}",
        font="F3",
        size=8.5,
        color=COL_INK,
    )
    display_url = verification_url if len(verification_url) <= 68 else f"{verification_url[:65]}..."
    page.text(text_x, box_y + 16, display_url, font="F1", size=7.2, color=COL_MUTED)

    # Pied de page
    page.text(
        MARGIN_X,
        24,
        "Document genere par MatriX  |  Les montants sont exprimes en Francs CFA (XOF).",
        font="F1",
        size=7.5,
        color=COL_MUTED,
    )
    page.text(
        PAGE_WIDTH - MARGIN_X,
        24,
        f"Page {page_num} / {total_pages}",
        font="F2",
        size=7.5,
        color=COL_MUTED,
        align="right",
    )


def generer_pdf_facture(facture, *, verification_url: str, signature: str) -> bytes:
    """Génère le PDF officiel d'une facture, d'un devis ou d'un pro forma."""
    lignes = list(facture.lignes.all())
    doc_label = facture.get_type_document_display()
    doc_number = facture.numero or "BROUILLON"
    status_label = facture.get_statut_display()

    pages: list[_PageCanvas] = []
    page = _PageCanvas()
    pages.append(page)
    _draw_header(page, doc_type_label=doc_label, doc_number=doc_number, status_label=status_label)

    y = PAGE_HEIGHT - 126
    # Cartouche Client & Informations
    page.rect(MARGIN_X, y - 62, CONTENT_WIDTH * 0.56, 62, fill=COL_BG, stroke=COL_BORDER)
    page.text(MARGIN_X + 12, y - 18, "CLIENT", font="F2", size=8, color=COL_AMBER)
    page.text(MARGIN_X + 12, y - 34, facture.client.nom[:48], font="F2", size=11, color=COL_INK)
    page.text(
        MARGIN_X + 12,
        y - 49,
        f"Type : {facture.client.get_type_client_display()}  |  Tel : {facture.client.telephone or '-'}",
        font="F1",
        size=8.5,
        color=COL_MUTED,
    )

    info_x = MARGIN_X + CONTENT_WIDTH * 0.60
    info_w = CONTENT_WIDTH * 0.40
    page.rect(info_x, y - 62, info_w, 62, fill=COL_SURFACE, stroke=COL_BORDER)
    page.text(info_x + 12, y - 18, "INFORMATIONS", font="F2", size=8, color=COL_AMBER)
    page.text(
        info_x + 12,
        y - 34,
        f"Emis le : {facture.date_creation.strftime('%d/%m/%Y')}",
        font="F1",
        size=9,
        color=COL_INK,
    )
    vendeur = facture.createur.nom_complet or facture.createur.identifiant
    page.text(info_x + 12, y - 49, f"Commercial : {vendeur[:26]}", font="F1", size=8.5, color=COL_MUTED)

    y -= 88

    # En-tête tableau des lignes
    def draw_table_header(target: _PageCanvas, top_y: float) -> float:
        target.rect(MARGIN_X, top_y - 24, CONTENT_WIDTH, 24, fill=COL_SLATE)
        target.text(MARGIN_X + 10, top_y - 16, "DESIGNATION", font="F2", size=8, color=COL_WHITE)
        target.text(MARGIN_X + 300, top_y - 16, "QUANTITE", font="F2", size=8, color=COL_WHITE, align="right")
        target.text(
            MARGIN_X + 402, top_y - 16, "PRIX UNIT.", font="F2", size=8, color=COL_WHITE, align="right"
        )
        target.text(
            PAGE_WIDTH - MARGIN_X - 10,
            top_y - 16,
            "TOTAL",
            font="F2",
            size=8,
            color=COL_WHITE,
            align="right",
        )
        return top_y - 24

    y = draw_table_header(page, y)

    row_height = 24.0
    min_y_for_rows = 238.0
    if not lignes:
        page.rect(MARGIN_X, y - row_height, CONTENT_WIDTH, row_height, fill=COL_SURFACE, stroke=COL_BORDER)
        page.text(MARGIN_X + 10, y - 16, "Aucune ligne dans ce document.", font="F1", size=9, color=COL_MUTED)
        y -= row_height
    else:
        for idx, ligne in enumerate(lignes):
            if y - row_height < min_y_for_rows:
                page = _PageCanvas()
                pages.append(page)
                _draw_header(page, doc_type_label=doc_label, doc_number=doc_number, status_label=status_label)
                y = draw_table_header(page, PAGE_HEIGHT - 126)
            bg = COL_SURFACE if idx % 2 == 0 else COL_BG
            page.rect(MARGIN_X, y - row_height, CONTENT_WIDTH, row_height, fill=bg, stroke=COL_BORDER, line_width=0.4)
            page.text(MARGIN_X + 10, y - 15, ligne.designation[:44], font="F1", size=9, color=COL_INK)
            page.text(
                MARGIN_X + 300,
                y - 15,
                f"{quantite_fr(ligne.quantite)} {ligne.unite}",
                font="F1",
                size=8.8,
                color=COL_INK,
                align="right",
            )
            page.text(
                MARGIN_X + 402,
                y - 15,
                fcfa(ligne.prix_unitaire),
                font="F1",
                size=8.8,
                color=COL_MUTED,
                align="right",
            )
            page.text(
                PAGE_WIDTH - MARGIN_X - 10,
                y - 15,
                fcfa(ligne.total_ligne),
                font="F2",
                size=9,
                color=COL_INK,
                align="right",
            )
            y -= row_height

    # Bloc totaux sur la dernière page
    y -= 20
    totals_w = 245.0
    totals_x = PAGE_WIDTH - MARGIN_X - totals_w
    box_h = 84.0 if facture.montant_restant_du else 64.0
    if y - box_h < 156:
        page = _PageCanvas()
        pages.append(page)
        _draw_header(page, doc_type_label=doc_label, doc_number=doc_number, status_label=status_label)
        y = PAGE_HEIGHT - 130

    page.rect(totals_x, y - box_h, totals_w, box_h, fill=COL_SURFACE, stroke=COL_BORDER, line_width=0.8)
    page.text(totals_x + 12, y - 18, "Total brut", font="F1", size=9, color=COL_MUTED)
    page.text(totals_x + totals_w - 12, y - 18, fcfa(facture.total_brut), font="F1", size=9, color=COL_INK, align="right")

    page.text(totals_x + 12, y - 34, "Remise", font="F1", size=9, color=COL_MUTED)
    page.text(
        totals_x + totals_w - 12,
        y - 34,
        f"- {fcfa(facture.montant_remise)}",
        font="F1",
        size=9,
        color=COL_MUTED,
        align="right",
    )

    page.line(totals_x + 10, y - 42, totals_x + totals_w - 10, y - 42, color=COL_BORDER)
    page.text(totals_x + 12, y - 56, "TOTAL NET A PAYER", font="F2", size=9.5, color=COL_SLATE)
    page.text(
        totals_x + totals_w - 12,
        y - 56,
        fcfa(facture.total_net),
        font="F2",
        size=11,
        color=COL_AMBER,
        align="right",
    )
    if facture.montant_restant_du:
        page.text(totals_x + 12, y - 74, "Restant du", font="F2", size=8.5, color=COL_MUTED)
        page.text(
            totals_x + totals_w - 12,
            y - 74,
            fcfa(facture.montant_restant_du),
            font="F2",
            size=9,
            color=COL_INK,
            align="right",
        )

    total_pages = len(pages)
    for idx, p in enumerate(pages, start=1):
        _draw_authenticity_footer(
            p,
            verification_url=verification_url,
            signature=signature,
            page_num=idx,
            total_pages=total_pages,
        )
    return _assemble_pdf(pages)


def generer_pdf_recu(paiement, *, verification_url: str, signature: str) -> bytes:
    """Génère le PDF officiel d'un reçu de paiement."""
    page = _PageCanvas()
    _draw_header(
        page,
        doc_type_label="Reçu de paiement",
        doc_number=paiement.numero_recu,
        status_label="Paiement enregistré",
    )

    y = PAGE_HEIGHT - 134
    # Bandeau montant encaissé
    page.rect(MARGIN_X, y - 68, CONTENT_WIDTH, 68, fill=COL_SUCCESS_BG, stroke=COL_SUCCESS, line_width=0.9)
    page.text(MARGIN_X + 16, y - 24, "MONTANT ENCAISSE", font="F2", size=8.5, color=COL_SUCCESS)
    page.text(MARGIN_X + 16, y - 48, fcfa(paiement.montant), font="F2", size=22, color=COL_INK)
    page.text(
        PAGE_WIDTH - MARGIN_X - 16,
        y - 38,
        paiement.get_moyen_display().upper(),
        font="F2",
        size=10,
        color=COL_SUCCESS,
        align="right",
    )

    y -= 96
    details = [
        ("Numero de recu", paiement.numero_recu),
        ("Date et heure", paiement.date_heure.strftime("%d/%m/%Y a %H:%M")),
        ("Facture associee", paiement.facture.numero or "-"),
        ("Client", paiement.facture.client.nom),
        ("Moyen de paiement", paiement.get_moyen_display()),
        ("Reference transaction", paiement.reference_transaction or "-"),
        ("Caissier", paiement.caissier.nom_complet or paiement.caissier.identifiant),
    ]
    row_h = 34.0
    for idx, (label, value) in enumerate(details):
        bg = COL_SURFACE if idx % 2 == 0 else COL_BG
        page.rect(MARGIN_X, y - row_h, CONTENT_WIDTH, row_h, fill=bg, stroke=COL_BORDER, line_width=0.5)
        page.text(MARGIN_X + 14, y - 21, label.upper(), font="F2", size=8, color=COL_MUTED)
        page.text(MARGIN_X + 190, y - 21, str(value)[:54], font="F1", size=10, color=COL_INK)
        y -= row_h

    y -= 28
    page.text(
        MARGIN_X,
        y,
        "Ce recu confirme l'encaissement associe a la facture indiquee. Conservez-le comme justificatif officiel.",
        font="F1",
        size=9,
        color=COL_MUTED,
    )

    _draw_authenticity_footer(
        page,
        verification_url=verification_url,
        signature=signature,
        page_num=1,
        total_pages=1,
    )
    return _assemble_pdf([page])
