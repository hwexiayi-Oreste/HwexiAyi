from flask import Flask, render_template, request, session, redirect, url_for, flash, jsonify
import json
import sqlite3
from datetime import datetime
from functools import wraps
import hashlib
import os
from authlib.integrations.flask_client import OAuth

# Charger les variables d'environnement depuis .env
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "cle_secrete_hwexiayi")
app.config['SESSION_TYPE'] = 'filesystem'
app.config['PERMANENT_SESSION_LIFETIME'] = 3600

# =========================
# CONFIGURATION GOOGLE OAUTH
# =========================
oauth = OAuth(app)

google = oauth.register(
    name='google',
    client_id=os.environ.get("GOOGLE_CLIENT_ID"),
    client_secret=os.environ.get("GOOGLE_CLIENT_SECRET"),
    server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
    client_kwargs={'scope': 'openid email profile'}
)

# =========================
# CONFIGURATION ADMIN
# =========================
ADMIN_ID = "Kol@19910"
ADMIN_PASSWORD = "B@ï_kpèvi59"

# =========================
# BASE DE DONNÉES
# =========================
def init_db():
    conn = sqlite3.connect('hwexiayi.db')
    c = conn.cursor()
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS utilisateurs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nom TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            telephone TEXT,
            adresse TEXT,
            date_inscription TEXT DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS urgences (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            utilisateur_id INTEGER,
            type_probleme TEXT NOT NULL,
            description TEXT,
            adresse TEXT NOT NULL,
            telephone_contact TEXT,
            technicien_id INTEGER,
            statut TEXT DEFAULT 'en_attente',
            date_signalement TEXT DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS techniciens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nom TEXT NOT NULL,
            telephone TEXT,
            specialite TEXT,
            zone TEXT,
            disponible INTEGER DEFAULT 1
        )
    ''')
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS rapports_diagnostic (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            utilisateur_id INTEGER,
            date TEXT NOT NULL,
            probleme TEXT NOT NULL,
            statut TEXT NOT NULL,
            remarque TEXT,
            date_enregistrement TEXT DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    conn.commit()
    conn.close()


init_db()


def get_db():
    conn = sqlite3.connect('hwexiayi.db')
    conn.row_factory = sqlite3.Row
    return conn


# =========================
# ACCUEIL
# =========================
@app.route("/")
def index():
    return render_template("index.html")


# =========================
# GOOGLE OAUTH — CONNEXION
# =========================
@app.route("/auth/google")
def auth_google():
    redirect_uri = url_for('auth_callback', _external=True)
    return google.authorize_redirect(redirect_uri)


@app.route("/auth/callback")
def auth_callback():
    token = google.authorize_access_token()
    user_info = token.get('userinfo')

    if not user_info:
        return redirect(url_for('login'))

    email = user_info.get('email')
    nom = user_info.get('name', email)

    conn = get_db()
    user = conn.execute(
        "SELECT * FROM utilisateurs WHERE email=?",
        (email,)
    ).fetchone()

    if not user:
        # Créer le compte automatiquement
        conn.execute(
            "INSERT INTO utilisateurs (nom, email, password) VALUES (?, ?, ?)",
            (nom, email, hashlib.sha256("google_oauth".encode()).hexdigest())
        )
        conn.commit()
        user = conn.execute(
            "SELECT * FROM utilisateurs WHERE email=?",
            (email,)
        ).fetchone()

    conn.close()

    session["user_id"] = user["id"]
    session["user_nom"] = user["nom"]
    session["user_email"] = user["email"]

    next_page = session.pop('next_page', '/')
    return redirect(next_page)


# =========================
# API LOGIN (AJAX/JSON)
# =========================
@app.route("/api/login", methods=["POST"])
def api_login():
    data = request.get_json()
    email = data.get("email")
    password = data.get("password")
    password_hash = hashlib.sha256(password.encode()).hexdigest()

    conn = get_db()
    user = conn.execute(
        "SELECT * FROM utilisateurs WHERE email=? AND password=?",
        (email, password_hash)
    ).fetchone()
    conn.close()

    if user:
        session["user_id"] = user["id"]
        session["user_nom"] = user["nom"]
        session["user_email"] = user["email"]
        return jsonify({
            "ok": True,
            "user": {
                "id": user["id"],
                "nom": user["nom"],
                "email": user["email"]
            }
        })
    else:
        return jsonify({"ok": False, "error": "Email ou mot de passe incorrect"})


# =========================
# API REGISTER (AJAX/JSON)
# =========================
@app.route("/api/register", methods=["POST"])
def api_register():
    data = request.get_json()

    nom = data.get("nom")
    prenom = data.get("prenom")
    nom_complet = data.get("nom_complet") or f"{nom} {prenom}"
    email = data.get("email")
    telephone = data.get("telephone")
    password = data.get("password")

    if not all([nom, prenom, email, password]):
        return jsonify({"ok": False, "error": "Tous les champs sont requis"})

    password_hash = hashlib.sha256(password.encode()).hexdigest()

    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO utilisateurs (nom, email, telephone, password) VALUES (?, ?, ?, ?)",
            (nom_complet, email, telephone, password_hash)
        )
        conn.commit()
        conn.close()
        return jsonify({"ok": True, "message": "Compte créé avec succès"})
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({"ok": False, "error": "Email déjà utilisé"})
    except Exception as e:
        conn.close()
        return jsonify({"ok": False, "error": str(e)})


# =========================
# LOGIN UTILISATEUR (Page HTML)
# =========================
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")
        password_hash = hashlib.sha256(password.encode()).hexdigest()

        conn = get_db()
        user = conn.execute(
            "SELECT * FROM utilisateurs WHERE email=? AND password=?",
            (email, password_hash)
        ).fetchone()
        conn.close()

        if user:
            session["user_id"] = user["id"]
            session["user_nom"] = user["nom"]
            session["user_email"] = user["email"]
            next_page = request.args.get('next', '/')
            return redirect(next_page)
        else:
            return render_template("login.html", error="Identifiants incorrects")

    # Sauvegarder la page de destination pour Google OAuth
    next_page = request.args.get('next', '/')
    session['next_page'] = next_page
    return render_template("login.html")


# =========================
# INSCRIPTION (Page HTML)
# =========================
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        nom = request.form.get("username")
        email = request.form.get("email")
        password = request.form.get("password")
        confirm_password = request.form.get("confirm_password")

        if password != confirm_password:
            return render_template("register.html", error="Les mots de passe ne correspondent pas")

        password_hash = hashlib.sha256(password.encode()).hexdigest()

        conn = get_db()
        try:
            conn.execute(
                "INSERT INTO utilisateurs (nom, email, password) VALUES (?, ?, ?)",
                (nom, email, password_hash)
            )
            conn.commit()
        except sqlite3.IntegrityError:
            return render_template("register.html", error="Email déjà utilisé")
        finally:
            conn.close()

        return redirect(url_for('login'))

    return render_template("register.html")


# =========================
# TYPE D'UTILISATION ← PROTÉGÉ
# =========================
@app.route("/type")
def type_utilisation():
    if not session.get("user_id"):
        return redirect(url_for('login', next='/type'))
    return render_template("type_utilisation.html")


@app.route("/set-type", methods=["POST"])
def set_type():
    data = request.get_json()
    type_client = data.get("type", "BT1")
    session["type_client"] = type_client
    return {"ok": True}


# =========================
# STOCKER D, E, F
# =========================
@app.route("/set-def", methods=["POST"])
def set_def():
    data = request.get_json()
    session["d"] = data.get("d", 0)
    session["e"] = data.get("e", 0)
    session["f"] = data.get("f", 0)
    return {"ok": True}


# =========================
# CHOIX DES APPAREILS ← PROTÉGÉ
# =========================
@app.route("/appareils")
def appareils():
    if not session.get("user_id"):
        return redirect(url_for('login', next='/appareils'))
    return render_template("consommation_appareils.html")


# =========================
# RÉCEPTION + CALCUL CONSOMMATION
# =========================
@app.route("/consommation", methods=["POST"])
def consommation():
    data = request.get_json()

    print("=" * 60)
    print("DEBUG /consommation - Données reçues:", data)
    print("=" * 60)

    appareils = data.get("appareils", [])
    total = 0
    details = []

    for i, a in enumerate(appareils):
        try:
            conso = float(a.get("c", 0))
            total += conso
            details.append({
                "appareil": a.get("nom"),
                "puissance": a.get("p"),
                "nombre": a.get("n"),
                "heures": a.get("h"),
                "minutes": a.get("m"),
                "conso": round(conso, 2)
            })
        except Exception as e:
            print(f"  ERREUR sur appareil {i}: {e}")

    session["appareils"] = details
    session["total"] = float(total)

    return {"ok": True, "total": round(total, 2)}


# =========================
# RÉSULTAT ← PROTÉGÉ
# =========================
@app.route("/resultat")
def resultat():
    if not session.get("user_id"):
        return redirect(url_for('login', next='/resultat'))
    appareils = session.get("appareils", [])
    total = session.get("total", 0)
    try:
        total = float(total)
    except:
        total = 0.0
    return render_template("resultat.html", appareils=appareils, total=total)


# =========================
# FACTURE SBEE ESTIMÉE ← PROTÉGÉ
# =========================
@app.route("/facture")
def facture_sbee():
    if not session.get("user_id"):
        return redirect(url_for('login', next='/facture'))
    
    total_journalier = float(session.get("total", 0))
    Q = round(total_journalier * 30, 2)
    type_client = session.get("type_client", "BT1")
    d = float(session.get("d", 0))
    e = float(session.get("e", 0))
    f = float(session.get("f", 0))

    cout_energie = 0
    tva = 0

    if type_client == "BT1":
        if Q <= 20:
            cout_energie = Q * 86
            tva = 0
        elif Q <= 250:
            cout_energie = Q * 125
            tva = (cout_energie + d) * 0.18
        else:
            cout_energie = (250 * 125) + ((Q - 250) * 148)
            tva = (cout_energie + d) * 0.18
    else:
        cout_energie = Q * 125
        tva = (cout_energie + d) * 0.18

    tva_d = d * 0.18
    tva_totale = tva + tva_d
    net = cout_energie + d + e + f + tva_totale

    facture = {
        "energie": round(cout_energie, 2),
        "tva": round(tva_totale, 2),
        "net": round(net, 2),
        "d": round(d, 2),
        "e": round(e, 2),
        "f": round(f, 2)
    }

    return render_template("facture_sbee.html", Q=Q, type_client=type_client, facture=facture)


# =========================
# OPTIMISATION ← PROTÉGÉ
# =========================
@app.route("/optimisation")
def optimisation():
    if not session.get("user_id"):
        return redirect(url_for('login', next='/optimisation'))
    
    total_journalier = float(session.get("total", 0))
    if total_journalier <= 0:
        return redirect("/appareils")
    
    Q = round(total_journalier * 30, 2)
    return render_template("optimisation.html", Q=Q, total=total_journalier)


# =========================
# DIMENSIONNEMENT SOLAIRE ← PROTÉGÉ
# =========================
@app.route("/solaire")
def solaire():
    if not session.get("user_id"):
        return redirect(url_for('login', next='/solaire'))

    total_journalier = session.get("total", 0)

    if not total_journalier or float(total_journalier) <= 0:
        return render_template(
            "solaire.html",
            erreur="Aucune consommation disponible.",
            conso_jour=0,
            panneaux=0,
            puissance_totale=0,
            batterie_min=0,
            batterie_max=0,
            onduleur=0
        )

    total_journalier = float(total_journalier)
    heures_solaires = 5
    rendement_systeme = 0.7
    puissance_solaire = total_journalier / (heures_solaires * rendement_systeme)
    puissance_solaire = round(puissance_solaire + 0.2, 2)
    puissance_panneau = 0.55
    nb_panneaux = int((puissance_solaire / puissance_panneau) + 0.999)
    puissance_totale = round(nb_panneaux * puissance_panneau, 2)
    capacite_batterie = round(total_journalier, 2)
    batterie_min = capacite_batterie
    batterie_max = round(capacite_batterie * 1.3, 2)
    onduleur_kva = round(puissance_totale * 1.3, 1)

    return render_template(
        "solaire.html",
        erreur=None,
        conso_jour=round(total_journalier, 2),
        panneaux=nb_panneaux,
        puissance_totale=puissance_totale,
        batterie_min=batterie_min,
        batterie_max=batterie_max,
        onduleur=onduleur_kva
    )


# =========================
# URGENCE ← PROTÉGÉ
# =========================
@app.route("/urgence", methods=["GET", "POST"])
def urgence():
    if not session.get("user_id"):
        return redirect(url_for('login', next='/urgence'))

    if request.method == "POST":
        type_p = request.form.get("type_probleme")
        desc = request.form.get("description")
        adr = request.form.get("adresse")
        tel = request.form.get("telephone")

        conn = get_db()
        conn.execute('''
            INSERT INTO urgences (utilisateur_id, type_probleme, description, adresse, telephone_contact)
            VALUES (?, ?, ?, ?, ?)
        ''', (session["user_id"], type_p, desc, adr, tel))
        conn.commit()
        conn.close()
        return render_template("index.html", success="Urgence signalée avec succès")

    return render_template("urgence.html")


# =========================
# DIAGNOSTIC ← PROTÉGÉ
# =========================
@app.route("/diagnostic")
def diagnostic():
    if not session.get("user_id"):
        return redirect(url_for('login', next='/diagnostic'))
    return render_template("diagnostic.html")


# =========================
# API RAPPORT DIAGNOSTIC
# =========================
@app.route("/api/rapport", methods=["POST"])
def api_rapport():
    data = request.get_json()
    if not data:
        return jsonify({"ok": False, "error": "Données manquantes"}), 400

    date = data.get("date", datetime.now().strftime("%d/%m/%Y %H:%M"))
    probleme = data.get("probleme", "Non précisé")
    statut = data.get("statut", "inconnu")
    remarque = data.get("remarque", "")
    utilisateur_id = session.get("user_id")

    conn = get_db()
    conn.execute('''
        INSERT INTO rapports_diagnostic (utilisateur_id, date, probleme, statut, remarque)
        VALUES (?, ?, ?, ?, ?)
    ''', (utilisateur_id, date, probleme, statut, remarque))
    conn.commit()
    conn.close()

    return jsonify({"ok": True, "message": "Rapport enregistré"})


# =========================
# LOGOUT
# =========================
@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for('index'))


# =========================
# ADMINISTRATION
# =========================
def require_admin(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get("admin_logged_in"):
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated_function


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        if request.form.get("admin_id") == ADMIN_ID and request.form.get("password") == ADMIN_PASSWORD:
            session["admin_logged_in"] = True
            return redirect(url_for('admin'))
        return render_template("admin_login.html", error="Accès refusé")
    return render_template("admin_login.html")


@app.route("/admin")
@require_admin
def admin():
    conn = get_db()
    
    stats = {
        'nb_utilisateurs': conn.execute("SELECT COUNT(*) FROM utilisateurs").fetchone()[0],
        'nb_urgences': conn.execute("SELECT COUNT(*) FROM urgences").fetchone()[0],
        'nb_urgences_en_attente': conn.execute("SELECT COUNT(*) FROM urgences WHERE statut='en_attente'").fetchone()[0],
        'nb_techniciens': conn.execute("SELECT COUNT(*) FROM techniciens").fetchone()[0],
        'nb_techniciens_dispo': conn.execute("SELECT COUNT(*) FROM techniciens WHERE disponible=1").fetchone()[0],
        'nb_rapports': conn.execute("SELECT COUNT(*) FROM rapports_diagnostic").fetchone()[0],
        'nb_rapports_resolus': conn.execute("SELECT COUNT(*) FROM rapports_diagnostic WHERE statut='resolu'").fetchone()[0],
        'nb_rapports_tech': conn.execute("SELECT COUNT(*) FROM rapports_diagnostic WHERE statut='non_resolu_technicien'").fetchone()[0]
    }
    
    utilisateurs = conn.execute("SELECT * FROM utilisateurs ORDER BY date_inscription DESC").fetchall()
    
    urgences = conn.execute('''
        SELECT u.*, t.nom as technicien_nom
        FROM urgences u
        LEFT JOIN techniciens t ON u.technicien_id = t.id
        ORDER BY date_signalement DESC
    ''').fetchall()
    
    techniciens = conn.execute("SELECT * FROM techniciens").fetchall()
    
    rapports_diagnostic = conn.execute('''
        SELECT r.*, u.nom as utilisateur_nom, u.email as utilisateur_email
        FROM rapports_diagnostic r
        LEFT JOIN utilisateurs u ON r.utilisateur_id = u.id
        ORDER BY r.date_enregistrement DESC
    ''').fetchall()
    
    conn.close()

    return render_template(
        "admin.html",
        stats=stats,
        utilisateurs=utilisateurs,
        urgences=urgences,
        techniciens=techniciens,
        rapports_diagnostic=rapports_diagnostic
    )


# =========================
# GESTION ADMIN - UTILISATEURS
# =========================
@app.route("/admin/utilisateur/ajouter", methods=["POST"])
@require_admin
def ajouter_utilisateur():
    nom = request.form.get("nom")
    email = request.form.get("email")
    telephone = request.form.get("telephone")
    
    conn = get_db()
    try:
        conn.execute('''
            INSERT INTO utilisateurs (nom, email, telephone, password)
            VALUES (?, ?, ?, ?)
        ''', (nom, email, telephone, hashlib.sha256("temp123".encode()).hexdigest()))
        conn.commit()
    except sqlite3.IntegrityError:
        return "Email déjà utilisé", 400
    finally:
        conn.close()
    
    return redirect(url_for('admin'))


@app.route("/admin/utilisateur/supprimer/<int:id>")
@require_admin
def supprimer_utilisateur(id):
    conn = get_db()
    conn.execute("DELETE FROM utilisateurs WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    return redirect(url_for('admin'))


# =========================
# GESTION ADMIN - URGENCES
# =========================
@app.route("/admin/urgence/ajouter", methods=["POST"])
@require_admin
def ajouter_urgence():
    type_probleme = request.form.get("type_probleme")
    description = request.form.get("description")
    adresse = request.form.get("adresse")
    telephone_contact = request.form.get("telephone_contact")
    
    conn = get_db()
    conn.execute('''
        INSERT INTO urgences (type_probleme, description, adresse, telephone_contact)
        VALUES (?, ?, ?, ?)
    ''', (type_probleme, description, adresse, telephone_contact))
    conn.commit()
    conn.close()
    
    return redirect(url_for('admin'))


@app.route("/admin/urgence/statut/<int:id>", methods=["POST"])
@require_admin
def changer_statut_urgence(id):
    statut = request.form.get("statut")
    technicien_id = request.form.get("technicien_id") or None
    
    conn = get_db()
    conn.execute('''
        UPDATE urgences SET statut = ?, technicien_id = ? WHERE id = ?
    ''', (statut, technicien_id, id))
    conn.commit()
    conn.close()
    
    return redirect(url_for('admin'))


@app.route("/admin/urgence/supprimer/<int:id>")
@require_admin
def supprimer_urgence(id):
    conn = get_db()
    conn.execute("DELETE FROM urgences WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    return redirect(url_for('admin'))


# =========================
# GESTION ADMIN - TECHNICIENS
# =========================
@app.route("/admin/technicien/ajouter", methods=["POST"])
@require_admin
def ajouter_technicien():
    nom = request.form.get("nom")
    telephone = request.form.get("telephone")
    specialite = request.form.get("specialite")
    zone = request.form.get("zone")
    
    conn = get_db()
    conn.execute('''
        INSERT INTO techniciens (nom, telephone, specialite, zone)
        VALUES (?, ?, ?, ?)
    ''', (nom, telephone, specialite, zone))
    conn.commit()
    conn.close()
    
    return redirect(url_for('admin'))


@app.route("/admin/technicien/modifier/<int:id>", methods=["POST"])
@require_admin
def modifier_technicien(id):
    nom = request.form.get("nom")
    telephone = request.form.get("telephone")
    specialite = request.form.get("specialite")
    zone = request.form.get("zone")
    disponible = 1 if request.form.get("disponible") else 0
    
    conn = get_db()
    conn.execute('''
        UPDATE techniciens SET nom = ?, telephone = ?, specialite = ?, zone = ?, disponible = ?
        WHERE id = ?
    ''', (nom, telephone, specialite, zone, disponible, id))
    conn.commit()
    conn.close()
    
    return redirect(url_for('admin'))


@app.route("/admin/technicien/supprimer/<int:id>")
@require_admin
def supprimer_technicien(id):
    conn = get_db()
    conn.execute("DELETE FROM techniciens WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    return redirect(url_for('admin'))


if __name__ == "__main__":
    app.run(debug=True)