import streamlit as st
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from num2words import num2words

def formater_ar(montant):
    return f"{montant:,.2f}".replace(",", " ").replace(".", ",").replace(" ,", ",") + " Ar"

# Ajout du paramètre num_ordre pour la numérotation séquentielle par association
def generer_facture_pdf(c, row, produits, info_societe, date_fact, mode_doc, num_ordre, nouvelle_page=True):
    width, height = A4
    if nouvelle_page:
        c.showPage()
    
    # Titre "Facture"
    c.setFont("Helvetica-Bold", 35)
    c.setFillColorRGB(0.2, 0.4, 0.5)
    c.drawRightString(width - 50, height - 60, "Facture")
    
    # En-tête Gauche
    c.setFillColor(colors.black)
    c.setFont("Helvetica-Bold", 12)
    c.drawString(50, height - 120, str(row.get('NOM_COMPLET', '')).upper())
    c.setFont("Helvetica", 10)
    c.drawString(50, height - 135, f"DISTRICT : {row.get('DISTRICT', '-')}")
    c.drawString(50, height - 150, f"COMMUNE : {row.get('COMMUNE', '-')}")
    c.drawString(50, height - 165, f"FOKOTANY : {row.get('FOKOTANY', '-')}")
    c.drawString(50, height - 180, f"NIF : {row.get('NIF', '-')}")
    c.drawString(50, height - 195, f"STAT : {row.get('STAT', '-')}")

    # En-tête Gauche
    annee_suffixe = date_fact.split('-')[-1][-2:] 
    # On récupère l'association en majuscule pour éviter les vides
    assoc = str(row.get('ASSOCIATION', '')).strip().upper()
    # Format : FA - 1 FMB / 25
    num_fact = f"FA - {num_ordre} {assoc} / {annee_suffixe}"
    
    c.drawRightString(width - 50, height - 135, f"Date : {date_fact}")
    c.drawRightString(width - 50, height - 165, f"N° de facture :")
    c.drawRightString(width - 50, height - 180, num_fact)

    # Infos Société
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, height - 235, info_societe['nom'])
    c.setFont("Helvetica", 9)
    c.drawString(50, height - 250, info_societe['adresse'])
    c.drawString(50, height - 265, f"NIF : {info_societe['nif']} | STAT : {info_societe['stat']}")

    # Tableau
    y = height - 310
    c.setStrokeColorRGB(0.2, 0.4, 0.5)
    c.line(50, y, 550, y)
    c.setFont("Helvetica-Bold", 10)
    c.drawString(55, y - 15, "Description")
    c.drawRightString(300, y - 15, "Quantité")
    c.drawRightString(420, y - 15, "Prix Unitaire")
    c.drawRightString(545, y - 15, "Total")
    c.line(50, y - 20, 550, y - 20)
    
    y -= 35
    c.setFont("Helvetica", 10)
    for p in produits:
        qte = row.get(f"QTE {p}", 0)
        if qte > 0:
            c.drawString(55, y, f"{mode_doc} {p.lower()}")
            c.drawRightString(300, y, f"{qte:,.2f}".replace(",", " ").replace(".", ",") + " Kg")
            c.drawRightString(420, y, formater_ar(row.get(f'PU {p}', 0)))
            c.drawRightString(545, y, formater_ar(row.get(f'CA {p}', 0)))
            y -= 15
            for sup in ["TRANSPORT", "PRIME", "CHARGE"]:
                val_sup = row.get(f"{sup} {p}", 0)
                if val_sup > 0:
                    c.drawString(55, y, f"{sup.capitalize()} {p.lower()}")
                    c.drawRightString(545, y, formater_ar(val_sup))
                    y -= 15

    # Pied de Facture
    y -= 25
    c.setFont("Helvetica-Bold", 11)
    net_val = row['NET A PAYER']
    c.drawRightString(545, y, f"Total arrondi en centaine d'Ariary : {formater_ar(net_val)}")
    
    y -= 45
    try:
        lettres = num2words(int(net_val), lang='fr').capitalize()
        c.setFont("Helvetica", 10)
        c.drawString(50, y, f"Arrêtée la facture à la somme de : {lettres} Ariary")
    except: pass
    c.drawString(50, y - 20, "Mode de paiement : au comptant")



def draw_table_header(c, y, headers, col_widths):
    x = 50
    c.setFont("Helvetica-Bold", 9)
    for i, header in enumerate(headers):
        # Pour les libellés longs avec retours à la ligne
        text_object = c.beginText(x + 5, y - 12)
        for line in header.split('\n'):
            text_object.textLine(line)
        c.drawText(text_object)
        x += col_widths[i]

# --- REGISTRE ---

def generer_registre_pdf(c, row, produits, date_v, t_is_net, mode_doc, nouvelle_page=True):
    width, height = A4
    if nouvelle_page:
        c.showPage()
    
    # --- EN-TÊTE ---
    c.setFont("Helvetica", 10)
    c.drawString(50, height - 50, f"Nom :  {str(row.get('NOM_COMPLET', '')).upper()} ")
    c.drawString(50, height - 75, f"ASSOCIATION :  {str(row.get('ASSOCIATION', '')).upper()} ")
    c.drawString(50, height - 100, f"ADRESSE :  {str(row.get('FOKOTANY', '')).upper()} ")
    
    c.setFont("Helvetica", 10)
    c.drawRightString(550, height - 50, f"NIF :  {row.get('NIF', '-')} ")
    c.drawRightString(550, height - 75, f"STAT :  {row.get('STAT', '-')} ")
    c.drawRightString(550, height - 100, f"CIN :  {row.get('CIN', '-')} ")

    # --- LOGIQUE DE CALCUL DES VALEURS RÉELLES ---
    solde_cumule = 0
    piece_no = 1
    annee_facture_str = date_v.split('-')[-1]
    try:
        val_annee = int(annee_facture_str)
        annee_fiscale = val_annee - 1  # Calcul de l'année précédente
    except:
        annee_fiscale = annee_facture_str # Sécurité si la date n'est pas un nombre
    is_net_val = row.get(f"IS NET ({t_is_net}%)", 0)
    solde_final = solde_cumule - is_net_val
    c.setFont("Helvetica", 9)
    
    # --- TABLEAU 1 : GRILLE ---
    y_start = height - 140
    col_x = [45, 115, 165, 315, 405, 495, 565] 
    h_row = 25
    
    # Headers
    c.setLineWidth(1)
    c.line(45, y_start, 565, y_start)
    c.line(45, y_start - h_row, 565, y_start - h_row)
    headers = ["Date", "N° Pièces", "Libellés", "Recettes", "Dépenses", "Solde"]
    for i, txt in enumerate(headers):
        c.drawCentredString((col_x[i] + col_x[i+1]) / 2, y_start - 17, txt)

    curr_y = y_start - h_row

    # Fonction interne pour ajuster le texte à la cellule (Anti-débordement)
    def draw_fit_text(canvas, text, x_min, x_max, y, font_name="Helvetica", base_size=9, align="center"):
        available_width = (x_max - x_min) - 4
        current_size = base_size
        while canvas.stringWidth(text, font_name, current_size) > available_width and current_size > 6:
            current_size -= 0.5
        canvas.setFont(font_name, current_size)
        if align == "center":
            canvas.drawCentredString((x_min + x_max) / 2, y, text)
        else:
            canvas.drawString(x_min + 3, y, text)

    # 1. Lignes de ventes (Valeurs Réelles)
    for p in produits:
        ca_p = row.get(f"CA {p}", 0)
        if ca_p > 0:
            solde_cumule += ca_p
            c.setFont("Helvetica", 9)
            c.drawCentredString((col_x[0]+col_x[1])/2, curr_y - 17, date_v)
            c.drawCentredString((col_x[1]+col_x[2])/2, curr_y - 17, f"{piece_no:02d}")
            libelle_dynamique = f"{mode_doc} de {p.lower()}"
            c.drawString(col_x[2] + 5, curr_y - 17, libelle_dynamique)
            # Recettes réelle
            draw_fit_text(c, formater_ar(ca_p), col_x[3], col_x[4], curr_y - 17)
            # Solde réel
            draw_fit_text(c, formater_ar(solde_cumule), col_x[5], col_x[6], curr_y - 17)
            
            c.line(45, curr_y - h_row, 565, curr_y - h_row)
            curr_y -= h_row
            piece_no += 1

    # 2. Ligne IS (Dépense Réelle)
    solde_final = solde_cumule - is_net_val
    c.setFont("Helvetica", 9)
    c.drawCentredString((col_x[0]+col_x[1])/2, curr_y - 17, f"31/03/{annee_facture_str}")
    c.drawCentredString((col_x[1]+col_x[2])/2, curr_y - 17, f"{piece_no:02d}")
    c.drawString(col_x[2] + 5, curr_y - 17, f"IS 20{annee_fiscale} ")
    # Valeur IS NET dans Dépenses
    draw_fit_text(c, formater_ar(is_net_val), col_x[4], col_x[5], curr_y - 17, font_name="Helvetica")
    # Solde Final
    draw_fit_text(c, formater_ar(solde_final), col_x[5], col_x[6], curr_y - 17, font_name="Helvetica")
    
    c.line(45, curr_y - h_row, 565, curr_y - h_row)
    curr_y -= h_row

    # Remplissage de lignes vides
    for _ in range(14):
        c.line(45, curr_y - h_row, 565, curr_y - h_row)
        curr_y -= h_row

    # Lignes verticales
    for x in col_x:
        c.line(x, y_start, x, curr_y)

    # --- TABLEAU 2 : RÉCAPITULATIF (Valeurs Réelles) ---
    y_recap = curr_y - 40
    recap_x = [45, 175, 305, 435, 565]
    c.rect(45, y_recap - 40, 520, 60)
    c.line(45, y_recap - 15, 565, y_recap - 15)
    for x in recap_x[1:-1]:
        c.line(x, y_recap + 20, x, y_recap - 40)

    # Headers Recap
    recap_h = ["Solde précédent", "Recettes", "Dépenses", "Nouveau Solde"]
    for i, h in enumerate(recap_h):
        c.setFont("Helvetica-Bold", 9)
        c.drawCentredString((recap_x[i] + recap_x[i+1]) / 2, y_recap + 2, h)

    # Data Recap avec Valeurs Réelles
    c.setFont("Helvetica", 10)
    c.drawCentredString((recap_x[0] + recap_x[1]) / 2, y_recap - 30, "0")
    draw_fit_text(c, formater_ar(row.get("CA TOTAL BRUT", 0)), recap_x[1], recap_x[2], y_recap - 30, font_name="Helvetica-Bold")
    draw_fit_text(c, formater_ar(is_net_val), recap_x[2], recap_x[3], y_recap - 30, font_name="Helvetica-Bold")
    draw_fit_text(c, formater_ar(solde_final), recap_x[3], recap_x[4], y_recap - 30, font_name="Helvetica-Bold")