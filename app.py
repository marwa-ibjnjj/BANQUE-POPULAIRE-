from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3
from datetime import datetime, timedelta
import secrets
import os

app = Flask(__name__)
app.secret_key = 'votre_cle_secrete_bancaire_2024'

# Chemin de la base de données SQLite
DATABASE = 'banque_rdv.db'

# ========== CRÉATION DE LA BASE DE DONNÉES ==========
def init_db():
    """Initialise la base de données SQLite"""
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # Table rendez_vous
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS rendez_vous (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nom TEXT NOT NULL,
            prenom TEXT NOT NULL,
            email TEXT NOT NULL,
            telephone TEXT NOT NULL,
            date_rdv DATE NOT NULL,
            heure_rdv TEXT NOT NULL,
            motif TEXT NOT NULL,
            statut TEXT DEFAULT 'en_attente',
            reference TEXT UNIQUE NOT NULL,
            date_creation TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            date_modification TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Table administrateur
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS administrateur (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            nom TEXT,
            prenom TEXT,
            email TEXT,
            date_creation TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Table notifications
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email_client TEXT NOT NULL,
            message TEXT NOT NULL,
            date_notification TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            lu INTEGER DEFAULT 0
        )
    ''')
    
    # Créer un admin par défaut si pas existant
    cursor.execute("SELECT COUNT(*) FROM administrateur WHERE username = ?", ('admin',))
    if cursor.fetchone()[0] == 0:
        cursor.execute('''
            INSERT INTO administrateur (username, password, nom, prenom, email)
            VALUES (?, ?, ?, ?, ?)
        ''', ('admin', 'admin123', 'Administrateur', 'Système', 'admin@bp.ma'))
    
    conn.commit()
    conn.close()
    print("✅ Base de données initialisée avec succès !")

# ========== CONNEXION BASE DE DONNÉES ==========
def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

# ========== FONCTION POUR CONVERTIR ROW EN DICT AVEC DATES ==========
def row_to_dict_with_dates(row):
    """Convertit un sqlite3.Row en dictionnaire avec conversion des dates"""
    if row is None:
        return None
    
    data = dict(row)
    
    # Convertir date_rdv si elle existe
    if 'date_rdv' in data and data['date_rdv']:
        try:
            data['date_rdv'] = datetime.strptime(data['date_rdv'], '%Y-%m-%d')
        except:
            pass  # Garder la valeur string si la conversion échoue
    
    # Convertir date_creation si elle existe
    if 'date_creation' in data and data['date_creation']:
        try:
            data['date_creation'] = datetime.strptime(data['date_creation'], '%Y-%m-%d %H:%M:%S')
        except:
            pass
    
    # Convertir date_modification si elle existe
    if 'date_modification' in data and data['date_modification']:
        try:
            data['date_modification'] = datetime.strptime(data['date_modification'], '%Y-%m-%d %H:%M:%S')
        except:
            pass
    
    return data

# ========== FONCTION POUR GÉNÉRER UNE RÉFÉRENCE UNIQUE ==========
def generer_reference():
    """Génère une référence unique pour le rendez-vous"""
    date_str = datetime.now().strftime('%Y%m%d')
    code_aleatoire = secrets.token_hex(3).upper()
    return f"RDV{date_str}{code_aleatoire}"

# ========== FONCTION DE NOTIFICATION ==========
def creer_notification(email_client, nom_client, prenom_client, date_rdv, heure_rdv, statut, reference):
    """Crée une notification dans la base de données"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Définir le message selon le statut
    if statut == 'en_attente':
        message = f"🔔 Demande de rendez-vous enregistrée. Référence: {reference}. Vous serez notifié de la confirmation."
    elif statut == 'confirme':
        message = f"✅ Rendez-vous CONFIRMÉ pour le {date_rdv} à {heure_rdv}. Référence: {reference}"
    elif statut == 'refuse':
        message = f"❌ Rendez-vous REFUSÉ. Référence: {reference}. Veuillez contacter l'agence."
    elif statut == 'reporte':
        message = f"📅 Rendez-vous REPORTÉ. Référence: {reference}. Nous vous contacterons pour une nouvelle date."
    
    try:
        cursor.execute('''
            INSERT INTO notifications (email_client, message)
            VALUES (?, ?)
        ''', (email_client, message))
        conn.commit()
        print(f"✅ Notification créée pour {email_client}")
    except Exception as e:
        print(f"❌ Erreur notification : {str(e)}")
    finally:
        conn.close()

# ========== PAGE D'ACCUEIL ==========
@app.route('/')
def index():
    return render_template('index.html')

# ========== PAGE CLIENT - PRISE ET CONSULTATION DE RENDEZ-VOUS ==========
@app.route('/rendez-vous', methods=['GET', 'POST'])
def rendez_vous():
    rdv = None
    
    if request.method == 'POST':
        action = request.form.get('action')
        
        # ACTION 1 : PRENDRE RENDEZ-VOUS
        if action == 'prendre':
            nom = request.form['nom']
            prenom = request.form['prenom']
            email = request.form['email']
            telephone = request.form['telephone']
            date_rdv = request.form['date']
            heure_rdv = request.form['heure']
            motif = request.form['motif']
            
            # Générer une référence unique
            reference = generer_reference()
            
            conn = get_db_connection()
            cursor = conn.cursor()
            
            try:
                cursor.execute('''
                    INSERT INTO rendez_vous 
                    (nom, prenom, email, telephone, date_rdv, heure_rdv, motif, statut, reference)
                    VALUES (?, ?, ?, ?, ?, ?, ?, 'en_attente', ?)
                ''', (nom, prenom, email, telephone, date_rdv, heure_rdv, motif, reference))
                
                conn.commit()
                
                # Créer la notification
                creer_notification(email, nom, prenom, date_rdv, heure_rdv, 'en_attente', reference)
                
                flash(f'✅ Rendez-vous enregistré avec succès ! Référence : {reference}. Conservez ce code pour consulter votre rendez-vous.', 'success')
                
            except Exception as e:
                conn.rollback()
                flash(f'❌ Erreur : {str(e)}', 'danger')
            finally:
                conn.close()
        
        # ACTION 2 : CONSULTER RENDEZ-VOUS
        elif action == 'consulter':
            reference = request.form['reference']
            email = request.form['email_recherche']
            
            conn = get_db_connection()
            cursor = conn.cursor()
            
            cursor.execute('SELECT * FROM rendez_vous WHERE reference = ? AND email = ?', 
                          (reference, email))
            rdv_row = cursor.fetchone()
            
            # Convertir en dict avec dates
            rdv = row_to_dict_with_dates(rdv_row)
            
            conn.close()
            
            if not rdv:
                flash('❌ Aucun rendez-vous trouvé avec cette référence et cet email', 'danger')
    
    # Calculer la date minimum (aujourd'hui)
    min_date = datetime.now().strftime('%Y-%m-%d')
    return render_template('rendezvous.html', min_date=min_date, rdv=rdv)

# ========== PAGE DE CONNEXION ADMIN ==========
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM administrateur WHERE username = ? AND password = ?', 
                      (username, password))
        admin = cursor.fetchone()
        
        conn.close()
        
        if admin:
            session['admin_logged_in'] = True
            session['admin_username'] = username
            flash('✅ Connexion réussie !', 'success')
            return redirect(url_for('admin'))
        else:
            flash('❌ Identifiants incorrects', 'danger')
    
    return render_template('login.html')

# ========== PAGE ADMIN ==========
@app.route('/admin')
def admin():
    if not session.get('admin_logged_in'):
        flash('⚠️ Veuillez vous connecter d\'abord', 'warning')
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Statistiques
    cursor.execute('SELECT COUNT(*) as total FROM rendez_vous')
    total = cursor.fetchone()['total']
    
    cursor.execute('SELECT COUNT(*) as total FROM rendez_vous WHERE statut = "en_attente"')
    en_attente = cursor.fetchone()['total']
    
    cursor.execute('SELECT COUNT(*) as total FROM rendez_vous WHERE statut = "confirme"')
    confirmes = cursor.fetchone()['total']
    
    # Tous les rendez-vous
    cursor.execute('SELECT * FROM rendez_vous ORDER BY date_rdv DESC, heure_rdv DESC')
    rendez_vous_rows = cursor.fetchall()
    
    conn.close()
    
    # Convertir tous les rendez-vous avec dates
    rendez_vous = [row_to_dict_with_dates(row) for row in rendez_vous_rows]
    
    return render_template('agence.html', 
                         rendez_vous=rendez_vous,
                         total=total,
                         en_attente=en_attente,
                         confirmes=confirmes)

# ========== MODIFIER LE STATUT D'UN RENDEZ-VOUS ==========
@app.route('/modifier_statut/<int:id>', methods=['POST'])
def modifier_statut(id):
    if not session.get('admin_logged_in'):
        return redirect(url_for('login'))
    
    nouveau_statut = request.form['statut']
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # Récupérer les informations du rendez-vous
        cursor.execute('SELECT * FROM rendez_vous WHERE id = ?', (id,))
        rdv = cursor.fetchone()
        
        if rdv:
            # Mettre à jour le statut
            cursor.execute('''
                UPDATE rendez_vous 
                SET statut = ?, date_modification = CURRENT_TIMESTAMP
                WHERE id = ?
            ''', (nouveau_statut, id))
            
            conn.commit()
            
            # Créer une notification
            creer_notification(
                rdv['email'], 
                rdv['nom'], 
                rdv['prenom'], 
                rdv['date_rdv'], 
                rdv['heure_rdv'], 
                nouveau_statut,
                rdv['reference']
            )
            
            flash(f'✅ Statut modifié ! Le client {rdv["prenom"]} {rdv["nom"]} a été notifié.', 'success')
        
    except Exception as e:
        conn.rollback()
        flash(f'❌ Erreur : {str(e)}', 'danger')
    finally:
        conn.close()
    
    return redirect(url_for('admin'))

# ========== SUPPRIMER UN RENDEZ-VOUS ==========
@app.route('/supprimer/<int:id>')
def supprimer(id):
    if not session.get('admin_logged_in'):
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        cursor.execute('DELETE FROM rendez_vous WHERE id = ?', (id,))
        conn.commit()
        flash('✅ Rendez-vous supprimé avec succès !', 'success')
    except Exception as e:
        conn.rollback()
        flash(f'❌ Erreur : {str(e)}', 'danger')
    finally:
        conn.close()
    
    return redirect(url_for('admin'))

# ========== DÉCONNEXION ==========
@app.route('/logout')
def logout():
    session.clear()
    flash('👋 Déconnexion réussie', 'info')
    return redirect(url_for('index'))

# ========== LANCEMENT DE L'APPLICATION ==========
if __name__ == '__main__':
    # Créer la base de données au démarrage
    init_db()
    app.run(debug=True)