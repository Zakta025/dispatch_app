import pandas as pd
import numpy as np
import math

def executer_calculs(df_master, df_dispatch, produits, col_assoc_master, col_assoc_disp, config_filiere, config_local, t_is_brut, t_is_red, t_is_net):
    final_df = df_master.copy()
    final_df['ASSOC_TEMP'] = final_df[col_assoc_master].astype(str).str.strip().str.upper()
    poids_totaux_filiere = {p: df_dispatch[f"POIDS {p}"].sum() for p in produits}

    for p in produits:
        c_pu, c_qte, c_ca = f"PU {p}", f"QTE {p}", f"CA {p}"
        c_tr, c_pr, c_ch = f"TRANSPORT {p}", f"PRIME {p}", f"CHARGE {p}"
        
        for c in [c_pu, c_qte, c_ca, c_tr, c_pr, c_ch]: 
            final_df[c] = 0.0

        for _, row_d in df_dispatch.iterrows():
            assoc_d = str(row_d[col_assoc_disp]).strip().upper()
            poids_assoc = pd.to_numeric(row_d[f"POIDS {p}"], errors='coerce') or 0
            pu_p = pd.to_numeric(row_d[f"PU {p}"], errors='coerce') or 0
            
            mask = final_df['ASSOC_TEMP'] == assoc_d
            n = mask.sum()
            
            if n > 0 and poids_assoc > 0:
                # Distribution normale (Logique originale)
                w = np.random.normal(1.0, 0.1, n)
                w = np.clip(w, 0.8, 1.2)
                poids_i = (w / w.sum()) * poids_assoc
                
                final_df.loc[mask, c_pu] = pu_p
                final_df.loc[mask, c_qte] = poids_i.round(3)
                final_df.loc[mask, c_ca] = (poids_i * pu_p).round(2)
                
                cfg_f = config_filiere[p]
                cfg_l = config_local.get((assoc_d, p), {"transport": 0, "prime": 0, "charge": 0})
                
                ratio_f = (poids_i / poids_totaux_filiere[p]) if poids_totaux_filiere[p] > 0 else 0
                ratio_l = (poids_i / poids_assoc)
                
                final_df.loc[mask, c_tr] = (ratio_f * cfg_f["transport"] + ratio_l * cfg_l["transport"]).round(2)
                final_df.loc[mask, c_pr] = (ratio_f * cfg_f["prime"] + ratio_l * cfg_l["prime"]).round(2)
                final_df.loc[mask, c_ch] = (ratio_f * cfg_f["charge"] + ratio_l * cfg_l["charge"]).round(2)

    final_df.drop(columns=['ASSOC_TEMP'], inplace=True)
    
    # --- CALCULS FINANCIERS FINAUX ---
    cols_finances = [c for c in final_df.columns if any(x in c for x in ["CA ", "TRANSPORT ", "PRIME ", "CHARGE "])]
    final_df["CA TOTAL BRUT"] = final_df[cols_finances].sum(axis=1)
    final_df["CA ARRONDIE MILLIER"] = final_df["CA TOTAL BRUT"].apply(lambda x: math.floor(x / 1000) * 1000)
    
    # Calcul IS Brut et Réduction
    final_df[f"IS {t_is_brut}%"] = (final_df["CA ARRONDIE MILLIER"] * (t_is_brut/100)).round(2)
    final_df[f"RED. (-{t_is_red}%)"] = (final_df["CA ARRONDIE MILLIER"] * -(t_is_red/100)).round(2)
    
    # Calcul IS NET avec Minimum de Perception (16 000 Ar)
    # Si CA <= 533 333,33 alors 16 000, sinon CA * 3%
    def calculer_is_net(ca):
        is_calcule = ca * (t_is_net / 100)
        return max(16000.0, round(is_calcule, 2))

    final_df[f"IS NET ({t_is_net}%)"] = final_df["CA ARRONDIE MILLIER"].apply(calculer_is_net)
    
    # Net à payer arrondi à la centaine supérieure
    final_df["NET A PAYER"] = final_df["CA TOTAL BRUT"].apply(lambda x: math.ceil(x / 100) * 100)
    
    return final_df