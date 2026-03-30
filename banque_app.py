import streamlit as st
import sqlite3
import hashlib
import random
import pandas as pd
from datetime import datetime

# --- CONFIGURATION ET STYLE CSS ---
st.set_page_config(page_title="Cedric Bank Pro v5", page_icon="", layout="wide")

st.markdown("""
    <style>
    .stApp { background-color: #0d1117; color: #c9d1d9; }
    .metric-card {
        background-color: #161b22;
        padding: 25px;
        border-radius: 12px;
        border: 1px solid #30363d;
        text-align: center;
    }
    .stButton>button {
        border-radius: 8px;
        font-weight: bold;
        text-transform: uppercase;
        letter-spacing: 1px;
    }
    .stTextInput>div>div>input { background-color: #0d1117; color: white; border: 1px solid #30363d; }
    h1, h2, h3 { color: #58a6ff !important; }
    </style>
    """, unsafe_allow_html=True)

# --- BASE DE DONNÉES ---
def init_db():
    conn = sqlite3.connect('banque_pro.db')
    c = conn.cursor()
    # Table Utilisateurs enrichie
    c.execute('''CREATE TABLE IF NOT EXISTS users 
                 (username TEXT PRIMARY KEY, password TEXT, phone TEXT, iban TEXT, 
                  question TEXT, reponse TEXT, solde_courant REAL, solde_epargne REAL, tentatives INTEGER DEFAULT 0)''')
    # Table Transactions
    c.execute('''CREATE TABLE IF NOT EXISTS transactions 
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, compte TEXT, 
                  type TEXT, montant REAL, detail TEXT, date TEXT)''')
    # Table Notifications
    c.execute('''CREATE TABLE IF NOT EXISTS notifications 
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, texte TEXT, date TEXT)''')
    conn.commit()
    conn.close()

def hash_data(data): return hashlib.sha256(data.encode()).hexdigest()

def salutation(nom):
    heure = datetime.now().hour
    msg = " Bonjour" if heure < 12 else " Bon après-midi" if heure < 18 else " Bonsoir"
    return f"{msg}, {nom.capitalize()}"

def ajouter_action(username, compte, type_op, montant, detail):
    conn = sqlite3.connect('banque_pro.db'); c = conn.cursor()
    col = "solde_courant" if compte == "Courant" else "solde_epargne"
    c.execute(f"UPDATE users SET {col} = {col} + ? WHERE username = ?", (montant, username))
    c.execute("INSERT INTO transactions (username, compte, type, montant, detail, date) VALUES (?,?,?,?,?,?)",
              (username, compte, type_op, montant, detail, datetime.now().strftime("%d/%m/%Y %H:%M")))
    c.execute("INSERT INTO notifications (username, texte, date) VALUES (?, ?, ?)",
              (username, f"{type_op}: {abs(montant):,.2f}€", datetime.now().strftime("%H:%M")))
    conn.commit(); conn.close()

# --- INITIALISATION ---
init_db()
if "session" not in st.session_state:
    st.session_state.session = {"connecte": False, "user": None, "otp": None}

# --- ÉCRAN DE CONNEXION ---
if not st.session_state.session["connecte"]:
    _, col_mid, _ = st.columns([1, 1.5, 1])
    with col_mid:
        st.markdown("<h1 style='text-align: center;'>🏦 CEDRIC BANK PRO</h1>", unsafe_allow_html=True)
        t_log, t_reg = st.tabs(["🔐 CONNEXION", "📱 OUVERTURE DE COMPTE"])

        with t_log:
            u_in = st.text_input("Identifiant", key="l_u").lower().strip()
            p_in = st.text_input("Mot de passe", type="password", key="l_p")
            if st.button("Accéder à l'espace sécurisé", use_container_width=True):
                conn = sqlite3.connect('banque_pro.db'); c = conn.cursor()
                c.execute("SELECT password, tentatives FROM users WHERE username=?", (u_in,))
                res = c.fetchone()
                if res and res[1] < 3 and res[0] == hash_data(p_in):
                    st.session_state.session["connecte"], st.session_state.session["user"] = True, u_in
                    st.rerun()
                else: st.error("Identifiants incorrects ou compte verrouillé.")
                conn.close()

            with st.expander("🔑 Mot de passe oublié ?"):
                f_u = st.text_input("Entrez votre identifiant")
                if f_u:
                    conn = sqlite3.connect('banque_pro.db'); c = conn.cursor()
                    c.execute("SELECT question, reponse FROM users WHERE username=?", (f_u,))
                    row = c.fetchone()
                    if row:
                        st.write(f"Question : **{row[0]}**")
                        f_re = st.text_input("Votre réponse", type="password")
                        f_np = st.text_input("Nouveau mot de passe", type="password")
                        if st.button("Réinitialiser l'accès"):
                            if hash_data(f_re.lower().strip()) == row[1]:
                                c.execute("UPDATE users SET password=?, tentatives=0 WHERE username=?", (hash_data(f_np), f_u))
                                conn.commit(); st.success("Mot de passe mis à jour !")
                            else: st.error("Réponse erronée.")
                    conn.close()

        with t_reg:
            r_u = st.text_input("Identifiant")
            r_p = st.text_input("Mot de passe ", type="password")
            r_tel = st.text_input("Numéro de téléphone (obligatoire pour 2FA)")
            r_q = st.text_input("Question de sécurité")
            r_re = st.text_input("Réponse")
            if st.button("Valider l'inscription", use_container_width=True):
                if r_u and r_p and r_tel:
                    iban = f"FR76 {random.randint(1000,9999)} {random.randint(1000,9999)} {random.randint(1000,9999)} {random.randint(1000,9999)}"
                    try:
                        conn = sqlite3.connect('banque_pro.db'); c = conn.cursor()
                        c.execute("INSERT INTO users VALUES (?,?,?,?,?,?,?,?,0)", 
                                  (r_u.lower(), hash_data(r_p), r_tel, iban, r_q, hash_data(r_re.lower().strip()), 100.0, 0.0))
                        conn.commit(); st.success(f"Compte actif ! IBAN : {iban}")
                    except: st.error("Identifiant déjà utilisé.")
                    finally: conn.close()
                else: st.warning("Veuillez remplir tous les champs, y compris le téléphone.")

# --- ESPACE CLIENT ---
else:
    u = st.session_state.session["user"]
    conn = sqlite3.connect('banque_pro.db'); c = conn.cursor()
    c.execute("SELECT * FROM users WHERE username=?", (u,)); user_data = c.fetchone()
    c.execute("SELECT texte, date FROM notifications WHERE username=? ORDER BY id DESC LIMIT 5", (u,)); notifs = c.fetchall()
    conn.close()

    # Sidebar
    with st.sidebar:
        st.markdown(f"###  ESPACE CLIENT\n**{u.upper()}**")
        st.caption(f"📞 {user_data[2]}")
        menu = st.radio("Navigation", ["🏠 Accueil", "💸 Virements", "📊 Historique"])
        st.divider()
        if st.button("Se déconnecter"):
            st.session_state.session = {"connecte": False, "user": None}
            st.rerun()

    # Header
    h1, h2 = st.columns([5, 1])
    h1.subheader(salutation(u))
    with h2:
        with st.popover(f"🔔 ({len(notifs)})"):
            st.write("### Alertes")
            for n in notifs: st.caption(f"**{n[1]}** : {n[0]}")

    if menu == "🏠 Accueil":
        c1, c2 = st.columns(2)
        with c1: st.markdown(f"<div class='metric-card'><h4>COURANT</h4><h2>{user_data[6]:,.2f} €</h2></div>", unsafe_allow_html=True)
        with c2: st.markdown(f"<div class='metric-card'><h4>ÉPARGNE</h4><h2>{user_data[7]:,.2f} €</h2></div>", unsafe_allow_html=True)
        
        st.divider()
        with st.expander("⚡ Opération Rapide"):
            cpte = st.selectbox("Compte", ["Courant", "Épargne"])
            act = st.radio("Type", ["Dépôt", "Retrait"], horizontal=True)
            mnt = st.number_input("Montant (€)", min_value=1.0)
            if st.button("Exécuter l'opération"):
                solde = user_data[6] if cpte == "Courant" else user_data[7]
                if act == "Retrait" and solde < mnt: st.error("Solde insuffisant.")
                else:
                    ajouter_action(u, cpte, act, (mnt if act == "Dépôt" else -mnt), "Guichet")
                    st.rerun()

    elif menu == "💸 Virements":
        st.title("Virements Sécurisés")
        v_tab1, v_tab2 = st.tabs(["🔄 Interne", "🌍 Externe (SEPA/SWIFT)"])

        with v_tab1:
            mv1 = st.number_input("Montant", min_value=1.0, key="mv1")
            dir_v = st.selectbox("Direction", ["Courant -> Épargne", "Épargne -> Courant"])
            if st.button("Transférer"):
                src, dst = ("Courant", "Épargne") if "Courant" in dir_v else ("Épargne", "Courant")
                if (user_data[6] if src == "Courant" else user_data[7]) >= mv1:
                    ajouter_action(u, src, "Virement Interne", -mv1, f"Vers {dst}")
                    ajouter_action(u, dst, "Virement Interne", mv1, f"Depuis {src}")
                    st.rerun()
                else: st.error("Solde insuffisant.")

        with v_tab2:
            with st.form("virement_externe"):
                st.subheader("Bénéficiaire")
                nom_dest = st.text_input("Nom / Raison Sociale")
                iban_dest = st.text_input("IBAN (International)")
                bic_dest = st.text_input("BIC / SWIFT")
                mv2 = st.number_input("Montant (€)", min_value=1.0)
                if st.form_submit_button("Initier le virement"):
                    if user_data[6] < mv2: st.error("Solde insuffisant.")
                    else:
                        st.session_state.session["otp"] = random.randint(1000, 9999)
                        st.session_state.pending_v = {"mnt": mv2, "iban": iban_dest, "nom": nom_dest}
                        st.session_state.show_2fa = True

            if st.session_state.get("show_2fa", False):
                st.warning(f"🔐 2FA : Un code de sécurité a été envoyé au {user_data[2]}")
                st.write(f"(Simulateur SMS : Votre code est **{st.session_state.session['otp']}**)")
                code_in = st.text_input("Entrez le code à 4 chiffres")
                if st.button("Confirmer le transfert définitif"):
                    if code_in == str(st.session_state.session["otp"]):
                        ajouter_action(u, "Courant", "Virement Externe", -st.session_state.pending_v["mnt"], 
                                       f"Vers {st.session_state.pending_v['nom']} ({st.session_state.pending_v['iban']})")
                        st.success("Virement validé et transmis au réseau interbancaire.")
                        st.session_state.show_2fa = False
                        st.rerun()
                    else: st.error("Code 2FA invalide.")

    elif menu == "📊 Historique":
        conn = sqlite3.connect('banque_pro.db')
        df = pd.read_sql_query("SELECT date, type, compte, montant, detail FROM transactions WHERE username=? ORDER BY id DESC", conn, params=(u,))
        conn.close()
        st.dataframe(df, use_container_width=True, hide_index=True)