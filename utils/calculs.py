# utils/calculs.py

TVA = 0.18

# -----------------------------
# 1. CALCUL CONSOMMATION (kWh)
# -----------------------------
def calcul_kwh(puissance_w, nombre, heures, minutes):
    """
    puissance_w : int ou float (Watts)
    nombre : int (nombre d'appareils)
    heures : int
    minutes : int
    """
    temps_total_heures = heures + (minutes / 60)
    consommation_jour = (puissance_w * nombre * temps_total_heures) / 1000
    consommation_mois = consommation_jour * 30
    return round(consommation_mois, 2)


# ------------------------------------
# 2. TARIFICATION DOMESTIQUE (BT1)
# ------------------------------------
def facture_domestique(qte_kwh, D=0, E=0, F=0):
    """
    qte_kwh : consommation mensuelle
    D : prime fixe
    E : taxes électricité
    F : fonds électricité rurale
    """

    # Tranche sociale
    if qte_kwh <= 20:
        A = 86 * qte_kwh
        montant = A + E + F
        return {
            "kwh": qte_kwh,
            "montant": round(montant, 2),
            "tva": 0,
            "total": round(montant, 2),
            "type": "Tranche sociale"
        }

    # Tranche 1
    elif qte_kwh <= 250:
        B = 125 * qte_kwh
        M = B + D + E + F
        H = (B + D) * TVA
        return {
            "kwh": qte_kwh,
            "montant": round(M, 2),
            "tva": round(H, 2),
            "total": round(M + H, 2),
            "type": "Tranche 1"
        }

    # Tranche 2
    else:
        C = (125 * 250) + ((qte_kwh - 250) * 148)
        M = C + D + E + F
        H = (C + D) * TVA
        return {
            "kwh": qte_kwh,
            "montant": round(M, 2),
            "tva": round(H, 2),
            "total": round(M + H, 2),
            "type": "Tranche 2"
        }


# ------------------------------------
# 3. TARIFICATION PROFESSIONNELLE (BT2)
# ------------------------------------
def facture_professionnelle(qte_kwh, D=0, E=0, F=0):
    P = 125 * qte_kwh
    M = P + D + E + F
    H = (P + D) * TVA
    return {
        "kwh": qte_kwh,
        "montant": round(M, 2),
        "tva": round(H, 2),
        "total": round(M + H, 2),
        "type": "BT2 - Professionnel"
    }