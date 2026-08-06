# i18n.py
# UFULU SUIT v1.0 - Sistema de traducción multi-idioma
# =====================================================
# Soporte: Español, Inglés, Francés + dialectos africanos
# - Swahili (África Oriental)
# - Yoruba (Nigeria/Benín)
# - Zulú (Sudáfrica)
# - Igbo (Nigeria)
# - Hausa (África Occidental)
# =====================================================

import os
import json

# Diccionario maestro de traducciones
TRADUCCIONES = {
    # ===== INTERFAZ PRINCIPAL =====
    "app_name": {
        "es": "UFULU SUIT",
        "en": "UFULU SUIT",
        "fr": "UFULU SUIT",
        "sw": "UFULU SUIT",
        "yo": "UFULU SUIT",
        "zu": "UFULU SUIT",
        "ig": "UFULU SUIT",
        "ha": "UFULU SUIT",
    },
    "app_subtitle": {
        "es": "Libertad Sonora",
        "en": "Sound Freedom",
        "fr": "Liberté Sonore",
        "sw": "Uhuru wa Sauti",
        "yo": "Ominira Ohun",
        "zu": "Inkululeko Yomsindo",
        "ig": "Nnwere Onwe \u1ee4da",
        "ha": "'Yancin Sauti",
    },
    "version": {
        "es": "v1.1",
        "en": "v1.1",
        "fr": "v1.1",
        "sw": "v1.1",
        "yo": "v1.1",
        "zu": "v1.1",
        "ig": "v1.1",
        "ha": "v1.1",
    },
    "tagline_african": {
        "es": "Cada maleta es un mundo, y esta es la llave.",
        "en": "Every crate is a world, and this is the key.",
        "fr": "Chaque malette est un monde, et voici la clé.",
        "sw": "Kila sanda ni ulimwengu, na huu ndio ufunguo.",
        "yo": "Gbogbo ap\u00f3 ni ay\u00e9, \u00e0ti eyi ni k\u1ecd\u0301k\u1ecd\u0301r\u1ecd\u0300.",
        "zu": "Yonke ikheshi ingumhlaba, futhi lokhu ukhiye.",
        "ig": "Igbo egwu \u1ecd b\u1ee5 \u1ee5wa, nke a b\u1ee5 igodo.",
        "ha": "Kowane akwati duniya ce, kuma wannan shine mabu\u0257in.",
    },
    # PESTAÑAS
    "tab_explorar": {
        "es": "Laboratorio",
        "en": "Laboratory",
        "fr": "Laboratoire",
        "sw": "Maabara",
        "yo": "Y\u00e0\u00e0 f\u00e1d\u00ed",
        "zu": "Ilabhorethri",
        "ig": "\u1ee4l\u1ecd nyocha",
        "ha": "Dakin gwaje-gwaje",
    },
    
    
    
    
    "tab_taller": {
        "es": "Atelier",
        "en": "Workshop",
        "fr": "Atelier",
        "sw": "Karakana",
        "yo": "Ile-i\u1e63\u1eb9",
        "zu": "Iworkshop",
        "ig": "\u1ee4l\u1ecd \u1ecdr\u1ee5",
        "ha": "Bitar",
    
    },
    "tab_maleta": {
        "es": "Maleta",
        "en": "Crate",
        "fr": "Malette",
        "sw": "Sanda",
        "yo": "Ap\u00f3",
        "zu": "Ikeshi",
        "ig": "Igbo egwu",
        "ha": "Akwati",
    },
    "tab_curaduria": {
        "es": "Curadur\u00eda",
        "en": "Curation",
        "fr": "Curation",
        "sw": "Uratibu",
        "yo": "\u00cc\u1e63\u00e0k\u00f3so",
        "zu": "Ukuhlela",
        "ig": "Nh\u1ecdzi",
        "ha": "Gudanarwa",
    },
    "tab_config": {
        "es": "Sala de Máquinas",
        "en": "Engine Room",
        "fr": "Salle des Machines",
        "sw": "Chumba cha Mashine",
        "yo": "Y\u00e0r\u00f9 \u1eb8\u0301ng\u00ecn\u00ec",
        "zu": "Igumbi Lemishini",
        "ig": "Ime \u00edgwe",
        "ha": "Dakin Injuna",
    },
    # ===== SPLASH =====
    "splash_welcome": {
        "es": "BIENVENIDO A UFULU SUIT",
        "en": "WELCOME TO UFULU SUIT",
        "fr": "BIENVENUE DANS UFULU SUIT",
        "sw": "KARIBU KWA UFULU SUIT",
        "yo": "K\u00c1\u00c0B\u1ecc\u0300 S\u00cd UFULU SUIT",
        "zu": "WAMKELEKI KU-UFULU SUIT",
        "ig": "NNOO NA UFULU SUIT",
        "ha": "BARKA DA ZUWA UFULU SUIT",
    },
    "splash_select_crate": {
        "es": "SELECCIONA TU MALETA",
        "en": "SELECT YOUR CRATE",
        "fr": "S\u00c9LECTIONNE TA MALETTE",
        "sw": "CHAGUA SANDA YAKO",
        "yo": "YAN APO RE",
        "zu": "KHEKHA IKESI YAKHO",
        "ig": "H\u1eccR\u1ecc IGBO EGWU G\u1eca",
        "ha": "ZA\u0181I AKWATIN KA",
    },
    "splash_browse": {
        "es": "EXPLORAR",
        "en": "BROWSE",
        "fr": "PARCOURIR",
        "sw": "VINJARI",
        "yo": "\u1e62\u00c0W\u00c1R\u00cd",
        "zu": "PHOLA",
        "ig": "CH\u1ecc\u1ecc",
        "ha": "BINCIKE",
    },
    "splash_launch": {
        "es": "LANZAR SUIT",
        "en": "LAUNCH SUIT",
        "fr": "LANCER LA SUITE",
        "sw": "ZINDUSHA SUIT",
        "yo": "\u1e62E IF\u1eccR\u1eccWERI",
        "zu": "QALA I-SUIT",
        "ig": "MALITE SUIT",
        "ha": "\u016AADDAMA SUIT",
    },
    # ===== TALLER =====
    "workshop_amg_title": {
        "es": "A.M.G. (ASIGNACI\u00d3N MANUAL DE G\u00c9NERO)",
        "en": "A.M.G. (MANUAL GENRE ASSIGNMENT)",
        "fr": "A.M.G. (ASSIGNATION MANUELLE DU GENRE)",
        "sw": "A.M.G. (UGOAJI WA AINA YA MUZIKI KWA MIKONO)",
        "yo": "A.M.G. (\u00ccY\u00c0N ORIN L\u1ecc\u0301W\u1ecc\u0301)",
        "zu": "A.M.G. (UKWABELWA KOHLOBO LOMCULO NGENKOMBA)",
        "ig": "A.M.G. (\u1ecaH\u1eccR\u1ecc \u1ee4D\u1eca EGWU N'AKA)",
        "ha": "A.M.G. (KE\u0181E NA'AR JINSIN KI\u0181A DA HANNU)",
    },
    "workshop_open_amg": {
        "es": "ABRIR ASIGNACI\u00d3N MANUAL",
        "en": "OPEN MANUAL ASSIGNMENT",
        "fr": "OUVRIR L'ASSIGNATION MANUELLE",
        "sw": "FUNGUA UGOAJI WA MIKONO",
        "yo": "\u1e62\u00cd \u00ccY\u00c0N L\u1ecc\u0301W\u1ecc\u0301",
        "zu": "VULA UKWABELWA NGESANDLA",
        "ig": "MEGHE NH\u1eccN\u1ecc N'AKA",
        "ha": "BU\u01b4E KE\u0181AWA DA HANNU",
    },
    # ===== MALETA =====
    "crate_search_placeholder": {
        "es": "BUSCAR POR NOMBRE, BPM, FUNCI\u00d3N O ESTILO...",
        "en": "SEARCH BY NAME, BPM, FUNCTION OR STYLE...",
        "fr": "RECHERCHER PAR NOM, BPM, FONCTION OU STYLE...",
        "sw": "TAFUTA KWA JINA, BPM, KAZI AU MTINDO...",
        "yo": "\u1e62\u00c0W\u00c1R\u00cd P\u1eb8\u0301L\u00da OR\u00daK\u1ecc, BPM, I\u1e62\u1eb8\u0301 T\u00c0B\u00cd ARA...",
        "zu": "CINGA NGEGAMA, BPM, UMSEBENZI NOMA ISITAYELA...",
        "ig": "CH\u1ecc\u1ecc SITE N'aha, BPM, \u1eccr\u1ee5 ma \u1ecd b\u1ee5 \u1ee4d\u1ecb...",
        "ha": "NEMA BINCIKE DA SUNA, BPM, AIKI KO SALO...",
    },
    # ===== CONFIG =====
    "config_theme": {
        "es": "TEMA VISUAL",
        "en": "VISUAL THEME",
        "fr": "TH\u00c8ME VISUEL",
        "sw": "MANDHARIO YA MWONEKO",
        "yo": "\u00c0W\u00d2R\u00c1N \u00ccF\u00c0R\u00c0",
        "zu": "ITHEMU YOKUBONA",
        "ig": "\u1ee4D\u1eca ANYA",
        "ha": "JIGO NA GANI",
    },
    "config_theme_label": {
        "es": "Est\u00e9tica de la consola:",
        "en": "Console aesthetics:",
        "fr": "Esth\u00e9tique de la console:",
        "sw": "Urembo wa koni:",
        "yo": "\u1eb8w\u00e0 k\u1ecd\u0300\u0144s\u00f3\u00f2l\u00f9:",
        "zu": "Ubuhle bekhonsoli:",
        "ig": "\u1eccd\u1ecbd\u1ecb k\u1ecdn\u1ecd\u1ecd\u0300l\u1ee5:",
        "ha": "Kayatar na'ura:",
    },
    # ===== MENU =====
    "menu_taller": {
        "es": "&TALLER",
        "en": "&WORKSHOP",
        "fr": "&ATELIER",
        "sw": "&KARAKANA",
        "yo": "&ILE-I\u1e62\u1eb8",
        "zu": "&IWORKSHOP",
        "ig": "&\u1ee4L\u1ecc \u1eccR\u1ee4",
        "ha": "&BITAR",
    },
    "menu_maleta": {
        "es": "&MALETA",
        "en": "&CRATE",
        "fr": "&MALETTE",
        "sw": "&SANDA",
        "yo": "&APO",
        "zu": "&IKHESHI",
        "ig": "&IGBO EGWU",
        "ha": "&AKWATI",
    },
    "menu_curaduria": {
        "es": "&CURADUR\u00cdA",
        "en": "&CURATION",
        "fr": "&CURATION",
        "sw": "&URATIBU",
        "yo": "&\u00cc\u1e62\u00c0K\u00d3SO",
        "zu": "&UKUHLELA",
        "ig": "&NH\u1eccZI",
        "ha": "&GUDANARWA",
    },
    "menu_export": {
        "es": "&EXPORTAR",
        "en": "&EXPORT",
        "fr": "&EXPORTER",
        "sw": "&PEPERUSHA",
        "yo": "&GBE J\u00c0DE",
        "zu": "&THUMELA",
        "ig": "&MBUP\u1ee4",
        "ha": "&FITA",
    },
    "menu_help": {
        "es": "&AYUDA",
        "en": "&HELP",
        "fr": "&AIDE",
        "sw": "&USAIDIZI",
        "yo": "&IR\u00c0NW\u00c9",
        "zu": "&USIZO",
        "ig": "&ENYEMAKA",
        "ha": "&TAIMAKO",
    },
    "menu_autosegment": {
        "es": "Auto-segmentar (Intro/Build/Drop/Break/Outro)",
        "en": "Auto-segment (Intro/Build/Drop/Break/Outro)",
        "fr": "Auto-segmenter (Intro/Build/Drop/Break/Outro)",
        "sw": "Sehemu moja kwa moja (Intro/Build/Drop/Break/Outro)",
        "yo": "P\u00ednp\u00edn al\u00e1\u00eck\u00e9gb\u1eb9\u0301 (Intro/Build/Drop/Break/Outro)",
        "zu": "Hlukanisa ngokuzenzakalela (Intro/Build/Drop/Break/Outro)",
        "ig": "Nkewa akpaaka (Intro/Build/Drop/Break/Outro)",
        "ha": "Rabu kai tsaye (Intro/Build/Drop/Break/Outro)",
    },
    "menu_suggest_next": {
        "es": "Sugerir siguiente tema",
        "en": "Suggest next track",
        "fr": "Sugg\u00e9rer le morceau suivant",
        "sw": "Pendekeza wimbo unaofuata",
        "yo": "D\u00e0b\u00e0\u00e1 orin t\u00ed \u00f3 t\u1eb9\u0300le",
        "zu": "Phakamisa ingoma elandelayo",
        "ig": "T\u1ee5\u1ecd aro egwu na-esote",
        "ha": "Ba da shawarar wa\u0257a na gaba",
    },
    "menu_analyze_style": {
        "es": "Analizar estilo del tema actual",
        "en": "Analyze style of current track",
        "fr": "Analyser le style du morceau actuel",
        "sw": "Chambua mtindo wa wimbo wa sasa",
        "yo": "T\u00faw\u00f2 ara orin t\u00ed \u00f3 w\u00e0 l\u00f3w\u1ed9\u0301",
        "zu": "Hlaziya isitayela sengoma yamanje",
        "ig": "Nyocha \u1ee5d\u1ecb egwu ugbu a",
        "ha": "Nazarin salon wa\u0257ar na yanzu",
    },
    "menu_salud": {
        "es": "Salud de la maleta",
        "en": "Crate health",
        "fr": "Sant\u00e9 de la malette",
        "sw": "Afya ya sanda",
        "yo": "Il\u00e9ra ap\u00f3",
        "zu": "Impilo yekheshi",
        "ig": "Ah\u1ee5\u1ecdk\u1ecf igbo egwu",
        "ha": "Lafiyar akwati",
    },
    "menu_stats": {
        "es": "Estad\u00edsticas (dashboard)",
        "en": "Statistics (dashboard)",
        "fr": "Statistiques (tableau de bord)",
        "sw": "Takwimu (dashibodi)",
        "yo": "\u00ccs\u00ecr\u00f2 (d\u00e1\u1e63ub\u1ecd\u1ecd\u0300d\u00ec)",
        "zu": "Izibalo (ideshibhodi)",
        "ig": "\u1eccn\u1ee5\u1ecdg\u1ee5 (dashboard)",
        "ha": "\u0198ididdiga (dashboard)",
    },
    "menu_verify": {
        "es": "Verificar consistencia BD",
        "en": "Verify DB consistency",
        "fr": "V\u00e9rifier la coh\u00e9rence BD",
        "sw": "Thibitisha uthabiti wa DB",
        "yo": "J\u1eb9\u0301\u0301ri\u00ed \u00ecb\u00e1ramu DB",
        "zu": "Qinisekisa ukuvumelana kwe-DB",
        "ig": "Nyocha nkwek\u1ecdr\u1ecbta DB",
        "ha": "Tabbatar da daidaiton DB",
    },
    "menu_generate": {
        "es": "Generar plan de vuelo",
        "en": "Generate flight plan",
        "fr": "G\u00e9n\u00e9rer le plan de vol",
        "sw": "Zalisha mpango wa safari",
        "yo": "\u1e62e \u00e8t\u00f2 \u00ecr\u00edn",
        "zu": "Khiqiza uhlelo lwendiza",
        "ig": "Mep\u1ee5ta at\u1ee5mat\u1ee5 \u1ee5gbaf\u1ecb",
        "ha": "\u0198irƙira shirin jirgin",
    },
    "menu_templates": {
        "es": "Plantillas de sesi\u00f3n\u2026",
        "en": "Session templates\u2026",
        "fr": "Mod\u00e8les de session\u2026",
        "sw": "Violezo vya kipindi\u2026",
        "yo": "\u00c0w\u1ecdn \u00e0p\u00f3\u1e63e \u00ecgb\u00e0\u2026",
        "zu": "Izifanekiso zeseshini\u2026",
        "ig": "Nd\u1ecb at\u1ee5mat\u1ee5 oge\u2026",
        "ha": "Samfurin zaman\u2026",
    },
    "menu_history": {
        "es": "Hist\u00f3rico + rating\u2026",
        "en": "History + rating\u2026",
        "fr": "Historique + \u00e9valuation\u2026",
        "sw": "Historia + ukadiriaji\u2026",
        "yo": "\u00c0k\u00f3\u1e63\u00edt\u00e1n + \u00e0m\u00e0\u1e63\u00ed\u00f3\u2026",
        "zu": "Umlando + isilinganiso\u2026",
        "ig": "Ak\u1ee5k\u1ecd + \u1ecdk\u1ecd\u0300l\u1ecd\u0300\u2026",
        "ha": "Tarihi + kimanta\u2026",
    },
    "menu_m3u8": {
        "es": "Playlist M3U8",
        "en": "Playlist M3U8",
        "fr": "Playlist M3U8",
        "sw": "Orodha ya nyimbo M3U8",
        "yo": "Akoj\u1ecd orin M3U8",
        "zu": "Uhlu lwengoma M3U8",
        "ig": "Ndep\u1ee5ta egwu M3U8",
        "ha": "Jerin wa\u0257o\u0257i M3U8",
    },
    "menu_nml": {
        "es": "Traktor NML (con HotCues)",
        "en": "Traktor NML (with HotCues)",
        "fr": "Traktor NML (avec HotCues)",
        "sw": "Traktor NML (pamoja na HotCues)",
        "yo": "Traktor NML (p\u1eb9\u0301l\u00fa HotCues)",
        "zu": "Traktor NML (nge-HotCues)",
        "ig": "Traktor NML (na HotCues)",
        "ha": "Traktor NML (tare da HotCues)",
    },
    "menu_xml": {
        "es": "Rekordbox XML",
        "en": "Rekordbox XML",
        "fr": "Rekordbox XML",
        "sw": "Rekordbox XML",
        "yo": "Rekordbox XML",
        "zu": "Rekordbox XML",
        "ig": "Rekordbox XML",
        "ha": "Rekordbox XML",
    },
    "menu_txt": {
        "es": "Tracklist TXT",
        "en": "Tracklist TXT",
        "fr": "Tracklist TXT",
        "sw": "Orodha ya nyimbo TXT",
        "yo": "Akoj\u1ecd orin TXT",
        "zu": "Uhlu lwengoma TXT",
        "ig": "Ndep\u1ee5ta egwu TXT",
        "ha": "Jerin wa\u0257o\u0257i TXT",
    },
    "menu_pdf": {
        "es": "Informe PDF de sesi\u00f3n",
        "en": "Session PDF report",
        "fr": "Rapport PDF de session",
        "sw": "Ripoti ya PDF ya kipindi",
        "yo": "\u00ccr\u00f2y\u00edn PDF \u00ecgb\u00e0",
        "zu": "Umbiko we-PDF weseshini",
        "ig": "Ak\u1ee5k\u1ecd PDF nke oge",
        "ha": "Rahoton PDF na zaman",
    },
    "menu_csv": {
        "es": "Inventario CSV",
        "en": "CSV Inventory",
        "fr": "Inventaire CSV",
        "sw": "Hesabu ya CSV",
        "yo": "Ak\u1ecd\u0301p\u1ecd\u0300 CSV",
        "zu": "Ithalente ye-CSV",
        "ig": "Ndep\u1ee5ta ngwa CSV",
        "ha": "Kayan aikin CSV",
    },
    "menu_about": {
        "es": "Acerca de Ufulu",
        "en": "About Ufulu",
        "fr": "\u00c0 propos d'Ufulu",
        "sw": "Kuhusu Ufulu",
        "yo": "N\u00cdPA UFULU",
        "zu": "MAYELANA NE-UFULU",
        "ig": "G\u1ee4AS\u1eca UFULU",
        "ha": "GAME DA UFULU",
    },
    # ===== MENSAJES =====
    "about_title": {
        "es": "UFULU SUIT \u00b7 v1.0",
        "en": "UFULU SUIT \u00b7 v1.0",
        "fr": "UFULU SUIT \u00b7 v1.0",
        "sw": "UFULU SUIT \u00b7 v1.0",
        "yo": "UFULU SUIT \u00b7 v1.0",
        "zu": "UFULU SUIT \u00b7 v1.0",
        "ig": "UFULU SUIT \u00b7 v1.0",
        "ha": "UFULU SUIT \u00b7 v1.0",
    },
    "about_text": {
        "es": (
            "UFULU SUIT  \u00b7  v1.0\n\n"
            "Consola forense de procesado anal\u00f3gico para DJs.\n"
            "An\u00e1lisis BPM/Energ\u00eda/Key + curadur\u00eda narrativa\n"
            "para m\u00fasica electr\u00f3nica africana.\n\n"
            "Exportadores: Traktor / Rekordbox / PDF / M3U8\n\n"
            "Atajos: Ctrl+1/2/3 cambian de pesta\u00f1a.\n"
            "Ctrl+T auto-segmentar  \u00b7  Ctrl+N sugerir\n"
            "Ctrl+H salud  \u00b7  Ctrl+E stats  \u00b7  Ctrl+G plan\n"
        ),
        "en": (
            "UFULU SUIT  \u00b7  v1.0\n\n"
            "Forensic analog processing console for DJs.\n"
            "BPM/Energy/Key analysis + narrative curation\n"
            "for African electronic music.\n\n"
            "Exporters: Traktor / Rekordbox / PDF / M3U8\n\n"
            "Shortcuts: Ctrl+1/2/3 switch tabs.\n"
            "Ctrl+T auto-segment  \u00b7  Ctrl+N suggest\n"
            "Ctrl+H health  \u00b7  Ctrl+E stats  \u00b7  Ctrl+G plan\n"
        ),
        "fr": (
            "UFULU SUIT  \u00b7  v1.0\n\n"
            "Console forensique de traitement analogique pour DJs.\n"
            "Analyse BPM/\u00c9nergie/Key + curation narrative\n"
            "pour la musique \u00e9lectronique africaine.\n\n"
            "Exportateurs: Traktor / Rekordbox / PDF / M3U8\n\n"
            "Raccourcis: Ctrl+1/2/3 changent d'onglet.\n"
            "Ctrl+T auto-segmenter  \u00b7  Ctrl+N sugg\u00e9rer\n"
            "Ctrl+H sant\u00e9  \u00b7  Ctrl+E stats  \u00b7  Ctrl+G plan\n"
        ),
        "sw": (
            "UFULU SUIT  \u00b7  v1.0\n\n"
            "Kifaa cha uchunguzi wa analogi kwa DJs.\n"
            "Uchambuzi wa BPM/Nguvu/Key + uratibu wa simulizi\n"
            "kwa muziki wa kielektroniki wa Kiafrika.\n\n"
            "Vipeperushi: Traktor / Rekordbox / PDF / M3U8\n\n"
            "Mkato: Ctrl+1/2/3 badilisha tabo.\n"
            "Ctrl+T sehemu moja kwa moja  \u00b7  Ctrl+N pendekeza\n"
            "Ctrl+H afya  \u00b7  Ctrl+E takwimu  \u00b7  Ctrl+G mpango\n"
        ),
        "yo": (
            "UFULU SUIT  \u00b7  v1.0\n\n"
            "K\u1ecd\u0300\u0144s\u00f3\u00f2l\u00f9 \u00ecw\u00e0d\u00ed\u00ed af\u1ecd\u0301w\u1ecd\u0301\u1e63e f\u00fan \u00e0w\u1ecdn DJ.\n"
            "\u00cct\u00faw\u00f2 BPM/Agb\u00e1ra/Key + \u00ec\u1e63\u00e0k\u00f3so \u00ect\u00e0n\n"
            "f\u00fan orin \u1eb9l\u1eb9\u0301ktr\u00f3n\u00eck\u00ec \u00c1f\u00edr\u00edk\u00e0.\n\n"
            "Aw\u1ecdn oluta: Traktor / Rekordbox / PDF / M3U8\n\n"
            "\u1ecc\u0300n\u00e0 k\u00fak\u00far\u00fa: Ctrl+1/2/3 y\u00ed taabu.\n"
            "Ctrl+T p\u00ednp\u00edn al\u00e1\u00eck\u00e9gb\u1eb9\u0301  \u00b7  Ctrl+N d\u00e0b\u00e0\u00e1\n"
            "Ctrl+H \u00eclera  \u00b7  Ctrl+E \u00ecs\u00ecr\u00f2  \u00b7  Ctrl+G \u00e8t\u00f2\n"
        ),
        "zu": (
            "UFULU SUIT  \u00b7  v1.0\n\n"
            "Ikhonsoli yokuhlola i-analogi yama-DJ.\n"
            "Ukuhlaziya i-BPM/Amandla/Key + ukuhlela okulandisayo\n"
            "komculo we-elekthronikhi wase-Afrika.\n\n"
            "Abathumeli: Traktor / Rekordbox / PDF / M3U8\n\n"
            "Izinqamuli: Ctrl+1/2/3 shintsha amathebhu.\n"
            "Ctrl+T ukwehlukanisa ngokuzenzakalela  \u00b7  Ctrl+N phakamisa\n"
            "Ctrl+H impilo  \u00b7  Ctrl+E izibalo  \u00b7  Ctrl+G uhlelo\n"
        ),
        "ig": (
            "UFULU SUIT  \u00b7  v1.0\n\n"
            "K\u1ecdn\u1ecd\u1ecd\u0300l\u1ee5\u0300 nyocha analog maka DJs.\n"
            "Nyocha BPM/Ike/Key + nh\u1ecdzi ak\u1ee5k\u1ecd\n"
            "maka egwu eletr\u1ecdn\u1ecbk\u1ecb Afrika.\n\n"
            "Nd\u1ecb mbupu: Traktor / Rekordbox / PDF / M3U8\n\n"
            "\u1ee4z\u1ecd mkpirisi: Ctrl+1/2/3 gbanwee tab.\n"
            "Ctrl+T nkewa akpaaka  \u00b7  Ctrl+N t\u1ee5\u1ecd aro\n"
            "Ctrl+H ah\u1ee5ike  \u00b7  Ctrl+E \u1ecdn\u1ee5\u1ecdg\u1ee5  \u00b7  Ctrl+G at\u1ee5mat\u1ee5\n"
        ),
        "ha": (
            "UFULU SUIT  \u00b7  v1.0\n\n"
            "Na'urar bincike mai kama analog don DJs.\n"
            "Nazarin BPM/Makamashi/Key + gudanar da labari\n"
            "don ki\u0257an lantarki na Afirka.\n\n"
            "Masu fitarwa: Traktor / Rekordbox / PDF / M3U8\n\n"
            "Gajerun hanyoyi: Ctrl+1/2/3 canza shafuka.\n"
            "Ctrl+T raba kai tsaye  \u00b7  Ctrl+N ba da shawara\n"
            "Ctrl+H lafiya  \u00b7  Ctrl+E \u0199ididdiga  \u00b7  Ctrl+G shiri\n"
        ),
    },
    # ===== AMG =====
    "amg_window_title": {
        "es": "ASIGNACI\u00d3N MANUAL DE G\u00c9NERO (AMG)",
        "en": "MANUAL GENRE ASSIGNMENT (AMG)",
        "fr": "ASSIGNATION MANUELLE DU GENRE (AMG)",
        "sw": "UGOAJI WA AINA YA MUZIKI KWA MIKONO (AMG)",
        "yo": "\u00ccY\u00c0N ORIN L\u1ecc\u0301W\u1ecc\u0301 (AMG)",
        "zu": "UKWABELWA KOHLOBO LOMCULO NGESANDLA (AMG)",
        "ig": "\u1ecaH\u1eccR\u1ecc \u1ee4D\u1eca EGWU N'AKA (AMG)",
        "ha": "KE\u0181E NA'AR JINSIN KI\u0181A DA HANNU (AMG)",
    },
    "amg_track_label": {
        "es": "TEMA:",
        "en": "TRACK:",
        "fr": "MORCEAU:",
        "sw": "WIMBO:",
        "yo": "ORIN:",
        "zu": "INGOMA:",
        "ig": "EGWU:",
        "ha": "WA\u0181A:",
    },
    "amg_all_done": {
        "es": "\u00a1TODOS LOS TEMAS REVISADOS!",
        "en": "ALL TRACKS REVIEWED!",
        "fr": "TOUS LES MORCEAUX REVIS\u00c9S!",
        "sw": "NYIMBO ZOTE ZIMEKAGULIWA!",
        "yo": "GBOGBO ORIN NI A TI \u1e62\u00c0Y\u1eb8W\u00d2!",
        "zu": "ZONKE IZINGOMA ZIBUYEDEZIWE!",
        "ig": "EGWU NILE ENY\u1eccCHALA!",
        "ha": "AN BIYA DUKAN WA\u0181O\u0180I!",
    },
    "amg_skip": {
        "es": "SALTAR (REVISAR)",
        "en": "SKIP (REVIEW)",
        "fr": "PASSER (R\u00c9VISER)",
        "sw": "RUKA (KAGUA)",
        "yo": "FO (\u1e62\u00c0Y\u1eb8W\u00d2)",
        "zu": "YEQA (BUYEKEZA)",
        "ig": "W\u1ee4F\u1ee4 (NY\u1eccCHAA)",
        "ha": "TSALLA (BITTA)",
    },
    "amg_inject": {
        "es": "INYECTAR G\u00c9NERO",
        "en": "INJECT GENRE",
        "fr": "INJECTER LE GENRE",
        "sw": "WEKA AINA YA MUZIKI",
        "yo": "FUN ORIN",
        "zu": "FAFASA UHLOBO",
        "ig": "GBANYE \u1ee4D\u1eca EGWU",
        "ha": "SAKA JINSIN KI\u0181A",
    },
    "amg_close": {
        "es": "CERRAR",
        "en": "CLOSE",
        "fr": "FERMER",
        "sw": "FUNGA",
        "yo": "PA",
        "zu": "VALA",
        "ig": "MECHI",
        "ha": "RUFE",
    },
    "amg_finish": {
        "es": "FINALIZAR",
        "en": "FINISH",
        "fr": "TERMINER",
        "sw": "MALIZA",
        "yo": "PAR\u00cd",
        "zu": "QEDA",
        "ig": "ME\u1ee4CHA",
        "ha": "\u016aRE",
    },
}


class I18n:
    """
    Gestor de internacionalizaci\u00f3n para UFULU SUIT.
    """

    IDIOMAS_DISPONIBLES = {
        "es": "Espa\u00f1ol",
        "en": "English",
        "fr": "Fran\u00e7ais",
        "sw": "Kiswahili",
        "yo": "Yor\u00f9b\u00e1",
        "zu": "isiZulu",
        "ig": "Igbo",
        "ha": "Hausa",
    }

    def __init__(self, idioma: str = "es"):
        if idioma not in self.IDIOMAS_DISPONIBLES:
            idioma = "es"
        self._idioma = idioma

    @property
    def lang(self) -> str:
        return self._idioma

    def set_lang(self, idioma: str):
        if idioma in self.IDIOMAS_DISPONIBLES:
            self._idioma = idioma

    def t(self, clave: str) -> str:
        """Traduce una clave al idioma actual."""
        d = TRADUCCIONES.get(clave, {})
        return d.get(self._idioma, d.get("es", f"[{clave}]"))

    def __call__(self, clave: str) -> str:
        """Sintaxis: i18n('clave')"""
        return self.t(clave)


# Instancia global
_i18n = None

def get_i18n() -> I18n:
    """Devuelve la instancia global de I18n."""
    global _i18n
    if _i18n is None:
        _i18n = I18n()
    return _i18n

def set_idioma(idioma: str):
    """Cambia el idioma global."""
    get_i18n().set_lang(idioma)

def _(clave: str) -> str:
    """Funci\u00f3n global de traducci\u00f3n (atajo)."""
    return get_i18n().t(clave)
