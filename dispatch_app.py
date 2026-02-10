import streamlit as st
import pandas as pd
from io import BytesIO
import zipfile
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4

# Importation de nos propres modules
from logic import executer_calculs
from pdf_factory import generer_facture_pdf

st.set_page_config(page_title="Dispatch Fiscal Expert V1", layout="wide")
st.title("Dispatch Multi-Filières")


# --- GUIDE D'UTILISATION (TUTO) ---
with st.expander("📖 GUIDE D'UTILISATION ET EXIGENCES (À LIRE AVANT DE COMMENCER)", expanded=False):
    st.markdown("""
    ### 1. 📂 Exigences des Fichiers Excel
    Pour que l'application fonctionne, vos fichiers doivent impérativement contenir ces colonnes :
    
    * **Master List (Planteurs) :** * `NOM_COMPLET`, `ASSOCIATION`, `FOKOTANY`, `CIN`, `NIF`, `STAT`.
    * **Table de Dispatch :**
        * `ASSOCIATION` (doit correspondre exactement à la Master List).
        * `POIDS [NOM_PRODUIT]` (ex: *POIDS VANILLE*) : Quantité totale à répartir.
        * `PU [NOM_PRODUIT]` (ex: *PU VANILLE*) : Prix unitaire.

    ---
    ### 2. ⚙️ Paramétrage de l'Impôt Synthétique (IS)
    Dans la barre latérale gauche, vous devez configurer :
    * **IS Brut (5.0%)** et **Réduction (2.0%)** : Pour les calculs d'audit.
    * **IS Net (3.0%)** : C'est ce taux qui sera utilisé pour les **Registres** et les **Bordereaux**.
    * *Note :* L'application applique automatiquement le **Minimum de Perception de 16 000 Ar** si le calcul est inférieur.

    ---
    ### 3. 📍 Options de Répartition (Transport, Prime, Charge)
    Vous avez deux façons de répartir les montants additionnels :
    
    * **Option A : Dispatch GLOBAL** Le montant saisi est réparti sur **tous les planteurs** de la filière, au prorata de leur poids. Idéal pour des frais logistiques globaux.
    * **Option B : Dispatch LOCAL** Le montant est réparti uniquement sur les membres d'une **association spécifique**. Idéal pour des primes ou frais de collecte locaux.
    * *« Il convient de choisir entre l'option A et l'option B ; elles sont mutuellement exclusives. »*

    ---
    ### 4. 📄 Génération des Documents
    * **Factures :** Génère des factures d'achat/vente avec numérotation automatique par association.
    * **Registres :** Génère le journal des recettes/dépenses avec le quadrillage réglementaire.
    * **Bordereaux IS :** Prépare la déclaration fiscale (Année N-1 pour les revenus).
    """)
    st.info("💡 Conseil : Cliquez sur 'Lancer le Calcul' avant de tenter de générer les PDF.")


col1, col2 = st.columns(2)
with col1:
    master_file = st.file_uploader("📂 1. Master List (Planteurs)", type=["xlsx"])
with col2:
    dispatch_file = st.file_uploader("📂 2. Table de Dispatch", type=["xlsx"])

if master_file and dispatch_file:
    try:
        df_master = pd.read_excel(master_file)
        df_dispatch = pd.read_excel(dispatch_file)
        df_master.columns = [str(c).strip() for c in df_master.columns]
        df_dispatch.columns = [str(c).strip() for c in df_dispatch.columns]

        # Nettoyage colonnes fixes
        for c_fix in ['STAT', 'NIF', 'ASSOCIATION']:
            if c_fix in df_master.columns:
                df_master[c_fix] = df_master[c_fix].astype(str).replace('nan', '-')

        col_assoc_master = next((c for c in df_master.columns if c.upper() == 'ASSOCIATION'), None)
        col_assoc_disp = next((c for c in df_dispatch.columns if c.upper() == 'ASSOCIATION'), None)
        produits = [c.replace("POIDS ", "").strip() for c in df_dispatch.columns if c.upper().startswith("POIDS ")]

        # --- BARRE LATÉRALE : PARAMÈTRES ---
        st.sidebar.header("⚖️ Paramètres IS (%)")
        t_is_brut = st.sidebar.number_input("Taux IS Brut (%)", value=5.0)
        t_is_red = st.sidebar.number_input("Taux Réduction IS (%)", value=2.0)
        t_is_net = st.sidebar.number_input("Taux IS Net (%)", value=3.0)

        st.sidebar.header("📍 Option A : Dispatch GLOBAL")
        config_filiere = {}
        for p in produits:
            with st.sidebar.expander(f"Filière {p}"):
                f_trans = st.number_input(f"Transport Global {p}", min_value=0.0, key=f"f_t_{p}")
                f_prime = st.number_input(f"Prime Globale {p}", min_value=0.0, key=f"f_p_{p}")
                f_charge = st.number_input(f"Charge Globale {p}", min_value=0.0, key=f"f_c_{p}")
                config_filiere[p] = {"transport": f_trans, "prime": f_prime, "charge": f_charge}

        st.sidebar.header("📍 Option B : Dispatch LOCAL")
        config_local = {}
        for _, row_disp in df_dispatch.iterrows():
            assoc_brute = str(row_disp[col_assoc_disp])
            assoc_clean = assoc_brute.strip().upper()
            with st.sidebar.expander(f"Assoc: {assoc_brute}"):
                for p in produits:
                    if (pd.to_numeric(row_disp[f"POIDS {p}"], errors='coerce') or 0) > 0:
                        st.write(f"**{p}**")
                        l_trans = st.number_input(f"Transp. {p}", min_value=0.0, key=f"l_t_{assoc_clean}_{p}")
                        l_prime = st.number_input(f"Prime {p}", min_value=0.0, key=f"l_p_{assoc_clean}_{p}")
                        l_charge = st.number_input(f"Charge {p}", min_value=0.0, key=f"l_c_{assoc_clean}_{p}")
                        config_local[(assoc_clean, p)] = {"transport": l_trans, "prime": l_prime, "charge": l_charge}

        # --- BOUTON DE CALCUL ---
        if st.button("🚀 LANCER LE CALCUL"):
            final_df = executer_calculs(df_master, df_dispatch, produits, col_assoc_master, col_assoc_disp, config_filiere, config_local, t_is_brut, t_is_red, t_is_net)
            st.session_state['data_ready'] = final_df

        # --- AFFICHAGE ET EXPORT ---
        if 'data_ready' in st.session_state:
            st.success("✅ Calcul terminé !")
            st.dataframe(st.session_state['data_ready'])

            output = BytesIO()
            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                st.session_state['data_ready'].to_excel(writer, index=False)
            st.download_button("📥 Télécharger l'Audit complet (Excel)", data=output.getvalue(), file_name="Dispatch.xlsx")

            st.divider()
            st.header("📄 Générateur de Factures")
            with st.expander("⚙️ Configuration & Options", expanded=True):
                c1, c2, c3 = st.columns(3)
                with c1:
                    nom_s = st.text_input("Société émettrice", value="FLORIBIS")
                    adr_s = st.text_input("Adresse", value="Lot : IVF 4 Fitroafana Talatamaty")
                with c2:
                    nif_s = st.text_input("NIF Société", value="2000 114 602")
                    stat_s = st.text_input("STAT Société", value="46101 11 2000 0 10132")
                with c3:
                    date_v = st.text_input("Date Facture", value="31-12-25")
                    mode_v = st.radio("Opération", ["Achat", "Vente"])
                type_export = st.selectbox("Format d'export", ["Un seul fichier PDF", "Fichiers séparés (ZIP)"])

            if st.button("📦 GÉNÉRER LES FACTURES"):
                infos = {'nom': nom_s, 'adresse': adr_s, 'nif': nif_s, 'stat': stat_s}
                df_calc = st.session_state['data_ready'].copy()
                
                # --- CORRECTION ICI : .str.upper() au lieu de .upper() ---
                df_calc[col_assoc_master] = df_calc[col_assoc_master].astype(str).str.strip().str.upper()
                
                # Filtrer les CA > 0 et trier
                df_calc = df_calc[df_calc['CA TOTAL BRUT'] > 0].sort_values(by=[col_assoc_master, 'NOM_COMPLET'])

                # Dictionnaire pour le compteur i++ par association
                compteurs_par_assoc = {}

                if type_export == "Fichiers séparés (ZIP)":
                    zip_buffer = BytesIO()
                    compteur_noms_fichiers = {}
                    with zipfile.ZipFile(zip_buffer, "w") as zf:
                        for idx, row in df_calc.iterrows():
                            assoc_actuelle = row[col_assoc_master]
                            num_ordre = compteurs_par_assoc.get(assoc_actuelle, 0) + 1
                            compteurs_par_assoc[assoc_actuelle] = num_ordre

                            pdf_buf = BytesIO()
                            c_pdf = canvas.Canvas(pdf_buf, pagesize=A4)
                            generer_facture_pdf(c_pdf, row, produits, infos, date_v, mode_v, num_ordre, nouvelle_page=False)
                            c_pdf.save()
                            
                            nom_base = f"{assoc_actuelle} - {row['NOM_COMPLET']}".replace("/", "_")
                            count = compteur_noms_fichiers.get(nom_base, 0) + 1
                            compteur_noms_fichiers[nom_base] = count
                            nom_f = f"{nom_base}.pdf" if count == 1 else f"{nom_base}_{count}.pdf"
                            zf.writestr(nom_f, pdf_buf.getvalue())
                    st.download_button("📥 Télécharger le ZIP", zip_buffer.getvalue(), "Factures.zip")
                    st.success(f"✅ Factures généré pour {nom_s}")
                
                else:
                    pdf_final = BytesIO()
                    c_pdf = canvas.Canvas(pdf_final, pagesize=A4)
                    for i, (idx, row) in enumerate(df_calc.iterrows()):
                        assoc_actuelle = row[col_assoc_master]
                        num_ordre = compteurs_par_assoc.get(assoc_actuelle, 0) + 1
                        compteurs_par_assoc[assoc_actuelle] = num_ordre
                        
                        generer_facture_pdf(c_pdf, row, produits, infos, date_v, mode_v, num_ordre, nouvelle_page=(i > 0))
                    c_pdf.save()
                    # Nom dynamique : Facture - Société - Date.pdf
                    nom_doc_unique = f"Facture - {nom_s} - {date_v}.pdf"
                    st.download_button("📥 Télécharger le PDF Unique", pdf_final.getvalue(), nom_doc_unique)
                    st.success(f"✅ Factures généré pour {nom_s}")
    except Exception as e:
        st.error(f"Erreur : {e}")



st.divider()
st.header("📒 Générateur de Registre")
if st.button("📓 GÉNÉRER LE REGISTRE UNIQUE (PDF)"):
    if 'data_ready' not in st.session_state:
        st.error("Veuillez d'abord lancer le calcul.")
    else:
        try:
            societe_nom = nom_s if nom_s else "SOCIETE"
            
            df_calc = st.session_state['data_ready'].copy()
            # Tri par association et nom
            df_calc = df_calc[df_calc['CA TOTAL BRUT'] > 0].sort_values(by=[col_assoc_master, 'NOM_COMPLET'])
            
            pdf_unique = BytesIO()
            c_pdf = canvas.Canvas(pdf_unique, pagesize=A4)
            
            from pdf_factory import generer_registre_pdf 
            
            for i, (idx, row) in enumerate(df_calc.iterrows()):
                generer_registre_pdf(c_pdf, row, produits, date_v, t_is_net, mode_v, nouvelle_page=(i > 0))
            
            c_pdf.save()
            
            # --- NOM DYNAMIQUE CORRIGÉ ---
            nom_fichier_final = f"Registre - {societe_nom} - {date_v}.pdf"       
            st.download_button("📥 Télécharger le Registre", pdf_unique.getvalue(), nom_fichier_final)
            st.success(f"✅ Registre généré pour {societe_nom}")
            
        except Exception as e:
            st.error(f"Erreur technique : {e}")