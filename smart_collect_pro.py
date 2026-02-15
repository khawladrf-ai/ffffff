# smart_collect_pro.py (version finale)
import streamlit as st
import pandas as pd
import numpy as np
from datetime import datetime
import plotly.graph_objects as go
import requests
from io import BytesIO

# ==================== CONFIGURATION ====================
st.set_page_config(
    page_title="SMART COLLECT PRO - Waste Collection Optimization",
    page_icon="🗑️",
    layout="wide"
)

# Style CSS (garde tout ton CSS existant)
st.markdown("""
<style>
    .home-title {
        font-size: 4rem;
        font-weight: 800;
        color: #2ecc71;
        text-align: center;
        margin-top: 3rem;
        margin-bottom: 0.5rem;
        text-shadow: 2px 2px 4px rgba(0,0,0,0.1);
    }
    .slogan {
        font-size: 1.8rem;
        color: #34495e;
        text-align: center;
        margin-bottom: 3rem;
        font-style: italic;
    }
    .slogan-highlight {
        color: #e74c3c;
        font-weight: 600;
    }
    .home-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        padding: 2rem;
        border-radius: 15px;
        text-align: center;
        box-shadow: 0 10px 30px rgba(0,0,0,0.2);
        margin: 2rem 0;
    }
    .feature-card {
        background: #f8f9fa;
        padding: 2rem;
        border-radius: 10px;
        text-align: center;
        border: 1px solid #e9ecef;
        transition: transform 0.3s;
        height: 100%;
    }
    .feature-card:hover {
        transform: translateY(-5px);
        box-shadow: 0 5px 20px rgba(0,0,0,0.1);
    }
    .explore-btn {
        background: linear-gradient(135deg, #2ecc71 0%, #27ae60 100%);
        color: white;
        padding: 1rem 3rem;
        font-size: 1.5rem;
        font-weight: 600;
        border: none;
        border-radius: 50px;
        cursor: pointer;
        text-decoration: none;
        display: inline-block;
        margin: 2rem 0;
        box-shadow: 0 5px 15px rgba(46, 204, 113, 0.4);
        transition: all 0.3s;
    }
    .explore-btn:hover {
        transform: scale(1.05);
        box-shadow: 0 8px 25px rgba(46, 204, 113, 0.6);
    }
    .footer {
        text-align: center;
        color: #7f8c8d;
        padding: 2rem;
        margin-top: 3rem;
    }
    
    .main-title { font-size: 2.5rem; color: #2ecc71; text-align: center; }
    .zone-card { background: #f8f9fa; border-radius: 10px; padding: 1.5rem; margin-bottom: 1rem; }
    .heure-pic { font-size: 1.5rem; font-weight: bold; color: #e74c3c; }
</style>
""", unsafe_allow_html=True)

# ==================== FONCTION DE TÉLÉCHARGEMENT ====================
@st.cache_data
def download_csv_from_drive():
    """
    Télécharge le CSV depuis Google Drive
    """
    # TON ID GOOGLE DRIVE
    FILE_ID = "1GiWHuYCmsPTo89_OQW_z1R0poNZ_vkNS"
    
    # URL de téléchargement direct
    DRIVE_URL = f"https://drive.google.com/uc?export=download&id={FILE_ID}"
    
    try:
        with st.spinner("📥 Téléchargement des données depuis Google Drive..."):
            # Téléchargement du fichier
            response = requests.get(DRIVE_URL)
            response.raise_for_status()
            
            # Lecture directe en mémoire
            df = pd.read_csv(BytesIO(response.content))
            
            st.success(f"✅ Téléchargement terminé! {len(df):,} observations chargées")
            return df
            
    except Exception as e:
        st.error(f"❌ Erreur de téléchargement: {e}")
        st.error("Vérifie que ton fichier est bien partagé publiquement sur Google Drive")
        return None

# ==================== MODÈLE ====================
class ModeleIncrementsHoraires:
    def __init__(self, df):
        self.df = df
        self.increments_par_zone = {}
        self.statistiques = {}
        self.df['phenomenonTime'] = pd.to_datetime(self.df['phenomenonTime'])
        self.analyser_increments()
    
    def classifier_jour(self, date):
        """Classifie le type de jour"""
        date_str = date.strftime("%Y-%m-%d")
        
        # Jours fériés
        jours_feries = [
            '2024-01-01', '2024-01-11', '2024-05-01', '2024-07-30',
            '2024-08-14', '2024-08-20', '2024-08-21', '2024-11-06', '2024-11-18'
        ]
        
        if date_str in jours_feries:
            return 'vacances'
        
        if date.weekday() == 5:
            return 'samedi'
        elif date.weekday() == 6:
            return 'dimanche'
        else:
            return 'semaine'
    
    def analyser_increments(self):
        """Analyse les incréments horaires réels"""
        
        self.df['type_jour'] = self.df['phenomenonTime'].apply(
            lambda x: self.classifier_jour(x)
        )
        
        for zone in self.df['zone_type'].unique():
            zone_df = self.df[self.df['zone_type'] == zone].copy()
            
            self.statistiques[zone] = {
                'nb_poubelles': int(zone_df['id_poubelle'].nunique())
            }
            
            # Calcul des incréments
            zone_df = zone_df.sort_values(['id_poubelle', 'phenomenonTime'])
            zone_df['increment'] = zone_df.groupby('id_poubelle')['result'].diff()
            zone_df = zone_df[zone_df['increment'] > 0].copy()
            zone_df['heure'] = zone_df['phenomenonTime'].dt.hour
            
            increments_zone = {}
            
            for type_jour in ['semaine', 'samedi', 'dimanche', 'vacances']:
                type_df = zone_df[zone_df['type_jour'] == type_jour]
                
                if len(type_df) > 0:
                    inc_par_heure = type_df.groupby('heure')['increment'].mean()
                    
                    for h in range(24):
                        if h not in inc_par_heure.index:
                            inc_par_heure.loc[h] = 0
                    
                    inc_par_heure = inc_par_heure.sort_index()
                    
                    heure_pic = inc_par_heure.idxmax()
                    taux_journalier = inc_par_heure.sum()
                    
                    # FRÉQUENCE
                    if type_jour == 'samedi' or type_jour == 'dimanche':
                        if taux_journalier >= 40:
                            frequence = "Collection"
                        else:
                            frequence = "No collection"
                    else:
                        if taux_journalier >= 80:
                            frequence = "Daily"
                        elif taux_journalier >= 40:
                            frequence = "Every 2 days"
                        elif taux_journalier >= 27:
                            frequence = "Every 3 days"
                        else:
                            frequence = "Weekly"
                    
                    increments_zone[type_jour] = {
                        'profil': inc_par_heure.tolist(),
                        'heure_pic': int(heure_pic),
                        'taux_journalier': float(taux_journalier),
                        'frequence': frequence
                    }
                else:
                    increments_zone[type_jour] = None
            
            self.increments_par_zone[zone] = increments_zone
    
    def get_planification(self):
        """Retourne la planification complète"""
        resultats = {}
        
        for zone in self.increments_par_zone.keys():
            resultats[zone] = {
                'statistiques': self.statistiques[zone],
                'planification': {}
            }
            
            for type_jour in ['semaine', 'samedi', 'dimanche', 'vacances']:
                if type_jour in self.increments_par_zone[zone]:
                    modele = self.increments_par_zone[zone][type_jour]
                    if modele:
                        resultats[zone]['planification'][type_jour] = {
                            'frequence': modele['frequence'],
                            'heure_optimale': modele['heure_pic'],
                            'taux_journalier': round(modele['taux_journalier'], 1),
                            'profil': [round(x, 2) for x in modele['profil']]
                        }
        
        return resultats

# ==================== PAGES ====================
def home_page():
    """Home page"""
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        st.markdown('<h1 class="home-title">🗑️ SMART COLLECT PRO</h1>', unsafe_allow_html=True)
        st.markdown("""
        <p class="slogan">
            <span class="slogan-highlight">right place</span> • 
            <span class="slogan-highlight">right time</span> • 
            <span class="slogan-highlight">right every time</span>
        </p>
        """, unsafe_allow_html=True)
    
    # Statistics preview
    if 'modele' in st.session_state and st.session_state.modele is not None:
        modele = st.session_state.modele
        st.subheader("📊 System Overview")
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Total Bins", modele.df['id_poubelle'].nunique())
        with col2:
            st.metric("Zones Covered", len(modele.df['zone_type'].unique()))
        with col3:
            st.metric("Data Points", f"{len(modele.df):,}")
    
    # Explore button
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        if st.button("🚀 Explore Predictions", key="explore_btn", use_container_width=True):
            st.session_state.page = "predictions"
            st.rerun()
    
    # Footer
    st.markdown("""
    <div class="footer">
        <p>© 2026 SMART COLLECT PRO - Transforming Waste Management Through Technology</p>
    </div>
    """, unsafe_allow_html=True)

def predictions_page():
    """Predictions page"""
    
    # Back button
    col1, col2, col3 = st.columns([1, 10, 1])
    with col1:
        if st.button("← Back to Home"):
            st.session_state.page = "home"
            st.rerun()
    
    st.markdown('<h1 class="main-title">📊 SMART COLLECT PRO - Predictions</h1>', 
                unsafe_allow_html=True)
    
    modele = st.session_state.modele
    
    # Sidebar
    with st.sidebar:
        st.image("https://img.icons8.com/color/96/000000/trash--v1.png", width=80)
        st.title("🚛 Parameters")
        
        type_jour = st.selectbox(
            "📅 Select day type",
            options=['semaine', 'samedi', 'dimanche', 'vacances'],
            format_func=lambda x: {
                'semaine': '📆 Week (Mon-Fri)',
                'samedi': '🎉 Saturday',
                'dimanche': '🎉 Sunday',
                'vacances': '🏖️ Holidays'
            }[x]
        )
        
        heure = st.slider("⏰ Simulation hour", 0, 23, 12)
    
    # Récupération des données
    planif = modele.get_planification()
    
    # Affichage des zones
    st.subheader(f"📊 Predictions for {type_jour.capitalize()} at {heure:02d}:00")
    
    cols = st.columns(len(planif))
    
    for idx, (zone, data) in enumerate(planif.items()):
        with cols[idx]:
            if type_jour in data['planification']:
                plan = data['planification'][type_jour]
            else:
                plan = None
            
            if plan:
                nb_poubelles = data['statistiques']['nb_poubelles']
                niveau = sum(plan['profil'][:heure+1])
                
                if niveau >= 80:
                    statut = "🔴 Critical"
                    couleur = "#e74c3c"
                elif niveau >= 50:
                    statut = "🟡 Moderate"
                    couleur = "#f39c12"
                else:
                    statut = "🟢 Normal"
                    couleur = "#27ae60"
                
                st.markdown(f"""
                <div class="zone-card">
                    <h3>{zone.replace('_', ' ')}</h3>
                    <p><strong>🗑️ Bins:</strong> {nb_poubelles}</p>
                    <p><strong>⚡ Optimal time:</strong> 
                       <span class="heure-pic">{plan['heure_optimale']:02d}:00</span></p>
                    <p><strong>📊 Daily rate:</strong> {plan['taux_journalier']}%</p>
                    <p><strong>🔄 Frequency:</strong> {plan['frequence']}</p>
                    <hr>
                    <p style="text-align:center; font-size:1.5rem; font-weight:bold;">
                        Level at {heure:02d}:00 : {niveau:.1f}%
                    </p>
                    <div style="background:#ecf0f1; border-radius:5px; height:15px;">
                        <div style="background:{couleur}; width:{min(niveau,100)}%; 
                             height:15px; border-radius:5px;"></div>
                    </div>
                    <p style="color:{couleur}; font-weight:bold; text-align:center;">
                        {statut}
                    </p>
                </div>
                """, unsafe_allow_html=True)
    
    # Graphique et tableau (identiques à avant)
    st.subheader("📈 Hourly fill rate")
    fig = go.Figure()
    for zone, data in planif.items():
        if type_jour in data['planification']:
            plan = data['planification'][type_jour]
            if plan:
                fig.add_trace(go.Bar(
                    x=list(range(24)),
                    y=plan['profil'],
                    name=zone.replace('_', ' '),
                    marker_color=['#e74c3c' if x == plan['heure_optimale'] else '#3498db' 
                                 for x in range(24)]
                ))
    fig.update_layout(
        title=f"Hourly increments - {type_jour.capitalize()}",
        xaxis_title="Hour",
        yaxis_title="Increment (%/h)",
        barmode='group',
        height=400
    )
    st.plotly_chart(fig, use_container_width=True)
    
    # Tableau
    st.subheader("📋 Recommended schedule")
    tableau = []
    for zone, data in planif.items():
        for t_type, plan in data['planification'].items():
            if t_type == 'semaine':
                periode = 'Week'
            elif t_type == 'samedi':
                periode = 'Saturday'
            elif t_type == 'dimanche':
                periode = 'Sunday'
            else:
                periode = 'Holidays'
            
            tableau.append({
                'Zone': zone.replace('_', ' '),
                'Period': periode,
                'Frequency': plan['frequence'],
                'Optimal time': f"{plan['heure_optimale']:02d}:00",
                'Daily rate': f"{plan['taux_journalier']}%"
            })
    st.dataframe(pd.DataFrame(tableau), use_container_width=True, hide_index=True)

# ==================== MAIN ====================

# Téléchargement des données UNIQUEMENT depuis Drive
if 'df' not in st.session_state:
    df = download_csv_from_drive()
    if df is not None:
        st.session_state.df = df

# Initialisation du modèle
if 'df' in st.session_state and 'modele' not in st.session_state:
    with st.spinner("🔄 Initializing SMART COLLECT PRO..."):
        st.session_state.modele = ModeleIncrementsHoraires(st.session_state.df)

# Gestion des pages
if 'page' not in st.session_state:
    st.session_state.page = "home"

# Vérification
if 'modele' not in st.session_state:
    st.error("❌ Impossible de charger les données. Vérifie que ton fichier est partagé publiquement sur Google Drive")
    st.stop()

# Affichage
if st.session_state.page == "home":
    home_page()
else:
    predictions_page()