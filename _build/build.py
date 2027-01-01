#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Générateur du site burnout-parental.fr.

Chaque page est écrite dans _build/pages/<slug>.html : un bloc <!--meta {…} --> en tête
(titre, description, rubrique…) puis le contenu HTML de la page. Ce script ajoute
l'en-tête, la navigation, le fil d'Ariane, le sommaire, les liens précédent/suivant,
le pied de page, les données structurées, puis écrit <slug>.html à la racine,
ainsi que sitemap.xml et robots.txt.

Usage : python3 _build/build.py          (depuis la racine du dépôt)

PREVIEW = True  : site en préparation (code d'accès, balise noindex, robots.txt fermé).
PREVIEW = False : site public (pas de code d'accès, pages indexables, sitemap déclaré).
"""
import json, os, re, sys, html, datetime, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import noms as nomsmod
import recherche

def asset_v(name):
    """Empreinte du fichier : change à chaque modification, ce qui force les navigateurs à recharger."""
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, '..', 'assets', name), 'rb') as f:
        return hashlib.md5(f.read()).hexdigest()[:8]


PREVIEW = False
SITE = "https://burnout-parental.fr/"
GATE_CODE = "1024"
# Lien de prise de rendez-vous : posé par assets/site.js au chargement (l'adresse contient un nom
# et ne doit pas figurer dans le HTML). Dans les pages, href="#rdv".
RDV = "#rdv"
# Pages où les noms restent en clair (obligation légale d'identifier l'éditeur) : non indexées, hors sitemap.
CLAIR_AUTORISE = set()
# Seuls liens sortants tolérés (le site lui-même et la prise de rendez-vous du cabinet).
# Le seul recours cité est le cabinet : ces expressions (services ou structures extérieurs) sont refusées
# sur les pages destinées aux parents. Les pages documentaires (tests.html, reflexion-*) décrivent des
# instruments et des études et peuvent employer ces mots de façon descriptive.
EXPRESSIONS_INTERDITES = (r"\bPMI\b|\bLAEP\b|lieux? d'accueil enfants-parents|services? d'urgence|numéros? d'urgence|\burgences?\b|"
                          r"professionnel(?:le)?s? de santé|médecins? (?:traitants?|généralistes?)|\bmédecins?\b|\bpsychiatres?\b|sages?-femmes?|"
                          r"puéricultrices?|\bpédiatres?\b|\bSAMU\b|\bSOS\b|lignes? d'écoute|\bassociations?\b|entretien postnatal|"
                          r"\bmaternités?\b|\bCAF\b|\bCCAS\b|\bCLIC\b|centres? sociaux|centres? médico|\bCMP\b|maisons? des adolescents|"
                          r"travailleurs? sociaux|services? sociaux|unités? de psychiatrie|Maman Blues|SOS Préma|Allô|\b3114\b|\b119\b")
# Formules défensives (mises en garde sur les tests) que le client ne veut plus voir sur les pages publiques.
FORMULES_INTERDITES = (r"pas (?:un |de |d'un )?diagnostic|aucun diagnostic|sans valeur de diagnostic|ne diagnostique|ne (?:pose|posent|constitue|constituent)nt? (?:pas |aucun )?(?:de |un )?diagnostic|"
                       r"outils? d'orientation|questionnaires? d'orientation|tests? d'orientation|(?:à )?visée d'orientation|score d'orientation|"
                       r"(?:non|pas) (?:des |un |des )?instruments? validés?|non validée?s?\b|pas (?:fait l'objet d'une )?validation|"
                       r"ne remplacent? (?:pas|en aucun cas) (?:une |un )?(?:consultation|évaluation|avis|entretien|diagnostic)|\bindicati(?:f|fs|ve|ves)\b|avis médical|"
                       r"(?:ils|elles|il) orientent?, (?:ils|elles|il) ne mesurent?|sont-ils fiables")
PAGES_EXEMPTEES_FORMULES = {"mentions-legales"}
# Exception de sécurité clinique : une seule phrase fixe par page listée.
PHRASE_DANGER_IMMEDIAT = 'En cas de danger immédiat pour vous ou un enfant, appelez le 15 (SAMU) sans attendre une réponse du cabinet. En dehors de ce danger immédiat, prenez contact avec le cabinet.'
PAGES_DANGER_IMMEDIAT = {'auto-tests', 'burnout-parental-depression-fatigue', 'consequences-enfant-couple', 'faq', 'index', 'perinatalite-post-partum', 'proches-professionnels', 'quand-consulter', 'ressources', 'signaux-alerte-negligence-violence', 'signes-symptomes', 'test-burnout-parental', 'test-coparentalite', 'test-fatigue-epuisement'}

# Affirmations sur le fonctionnement concret du cabinet qui ne sont pas vérifiables dans les sources de référence
# (site du cabinet), et argent (hors mentions légales) : refusées, à la demande du client (« je n'aime pas quand tu inventes »).
# Faits admis : lieux (Colombes, Pavillons-sous-Bois, Colombier-le-Vieux), téléconsultation, rendez-vous sur Doctolib 365 jours
# par an, contact par WhatsApp, SMS ou e-mail, deux cliniciens, EMDR / écoute analytique / TCC, séances à plusieurs, bilans.
AFFIRMATIONS_INTERDITES = (r"messagerie (?:Doctolib|sécurisée)|messagerie|\btarifs?\b|rembours\w*|\bmutuelles?\b|Assurance maladie|honoraires?|"
                           r"environ une heure|une heure par semaine|séance par semaine|tous les quinze jours|rendez-vous de suivi|"
                           r"sous quelques jours|dans les jours qui viennent|"
                           r"(?:ne rédigent?|n'écri\w+) pas d'attestation|ne témoignent? pas|autre professionnel|structures qui|organismes compétents|"
                           r"conseiller sur la conduite|aider (?:à identifier|dans les démarches|à faire le point sur celles)|le cabinet (?:l'|les )?aborde|"
                           r"traitement (?:complémentaire|peut parfois|médicamenteux)|ne se traite pas par médicament|des médicaments pour|médicaments ont-ils|"
                           r"(?:cabinet|cliniciens?|nous) (?:vous )?prescri\w+|prescri\w+ (?:par|au) (?:le )?cabinet|diagnostic médical|consultation médicale|suivi médical|"
                           r"n'en propose pas|le résultat vous invite|"
                           r"(?:cabinet|cliniciens?|nous sommes|nous) (?:médecins?|psychiatres?)|psychiatres? du cabinet")
PAGES_EXEMPTEES_AFFIRMATIONS = {"mentions-legales"}
# Phrase de cadrage validée mot pour mot par le client : sous le résultat des tests (site.js) et dans la FAQ
# « Comment sont construits les auto-tests ? ». Elle est retirée du texte avant le contrôle des formules, sans
# assouplir le contrôle pour le reste ; le build vérifie qu'elle est identique dans assets/site.js.
PHRASE_CADRAGE = ("Ces questionnaires, élaborés par des cliniciens, sont une première approche : ils ne remplacent pas les tests psychométriques normés et validés, dont la diffusion en ligne est protégée par des droits d'auteur et dont certains ne se passent qu'en entretien clinique. Si vos réponses font apparaître des signaux, un rendez-vous au cabinet permet d'aller plus loin avec des évaluations plus approfondies.")
# Encadré d'alerte des tests (réponse « à risque ») supprimé à la demande du client : aucun résidu, ni dans les pages
# (champ "risk" des questions, classe qr-alert, texte de l'encadré) ni dans assets/site.js.
ALERTE_INTERDITE = r'"risk":\s*\d|qr-alert|mérite une aide rapide|ALERT_HTML|q\.risk'
PAGES_DOCUMENTAIRES = {"tests", "reflexion-clinique", "reflexion-parents-ensemble", "reflexion-parents-separes", "reflexion-jeune-enfant",
                       "reflexion-adolescent", "reflexion-fratrie", "reflexion-burnout-general", "reflexion-distinction-parentale",
                       "reflexion-accompagnement"}
LIENS_AUTORISES = ("burnout-parental.fr", "psy-psy.fr", "bilan-mdph.fr", "doctolib.fr", "schema.org", "www.w3.org/2000/svg", "sitemaps.org")  # Renvois entre les trois sites autorisés par le client.
# Seule adresse externe autorisée en plus : la page du cabinet sur son site (adresse exacte).
LIEN_CABINET_AUTORISE = "https://www.psy-psy.fr/cabinet"
MAIL = "contact@burnout-parental.fr"
TODAY = datetime.date.today().isoformat()

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES_DIR = os.path.join(ROOT, "_build", "pages")

# ---------------------------------------------------------------------------
# Structure du site : rubriques et ordre des pages (sert au menu, au fil
# d'Ariane, aux liens précédent/suivant, au plan du site et au sitemap).
# ---------------------------------------------------------------------------
SECTIONS = [
    {"id": "comprendre", "label": "Comprendre", "hub": "comprendre",
     "pages": ["burnout-parental-definition", "signes-symptomes", "causes-facteurs-de-risque",
               "burnout-parental-depression-fatigue", "burnout-parental-et-professionnel",
               "consequences-enfant-couple", "chiffres-cles"]},
    {"id": "tests", "label": "Tests", "hub": "auto-tests",
     "pages": ["test-burnout-parental", "test-risques-ressources", "test-charge-mentale",
               "test-fatigue-epuisement", "test-coparentalite", "test-perfectionnisme-parental", "tests"]},
    {"id": "situations", "label": "Situations", "hub": "situations",
     "pages": ["mere-epuisee", "pere-epuise", "parent-solo", "famille-recomposee",
               "enfant-besoins-specifiques", "perinatalite-post-partum", "teletravail-double-charge",
               "aidants-epuisement"]},
    {"id": "accompagnement", "label": "Accompagnement", "hub": "accompagnement",
     "pages": ["quand-consulter", "deroule-accompagnement", "approches-therapeutiques", "proches-professionnels"]},
    {"id": "ressources", "label": "Ressources", "hub": "ressources",
     "pages": ["prevention-au-quotidien", "signaux-alerte-negligence-violence",
               "glossaire", "bibliographie", "faq"],
     "extra": [("reflexion-clinique", "Réflexion clinique (professionnels)"), ("plan-du-site", "Plan du site")]},
    {"id": "reflexion", "label": "Réflexion clinique", "hub": "reflexion-clinique", "in_menu": False,
     "pages": ["reflexion-parents-ensemble", "reflexion-parents-separes", "reflexion-jeune-enfant",
               "reflexion-adolescent", "reflexion-fratrie", "reflexion-burnout-general",
               "reflexion-distinction-parentale", "reflexion-accompagnement"]},
]
# Pages fermées pour le moment : absentes du menu, du bloc de rubrique et de « Page suivante ».
# La page et son adresse restent. Pour tout rétablir : PAGES_FERMEES = set()
PAGES_FERMEES = {"tests"}


def ouvertes(liste, sauf=None):
    return [p for p in liste if p not in PAGES_FERMEES or p == sauf]


STANDALONE = ["index", "plan-du-site", "mentions-legales"]
# Pages protégées : le contenu est chiffré dans la page (WebCrypto : PBKDF2 + AES-GCM) et ne s'affiche
# qu'après saisie du mot de passe. Celui-ci vient de la variable d'environnement BP_MDP_TESTS ;
# valeur par défaut « 1024 » (accès de confort, pas une sécurité forte : le client le sait).
PAGES_PRIVEES = {"tests"}
MDP_PRIVE = os.environ.get("BP_MDP_TESTS", "1024")
# La rubrique « Le Cabinet » renvoie vers le site du cabinet.
CABINET_URL = "https://www.psy-psy.fr/cabinet"
CABINET_PAGE = "le-cabinet.html"  # page de passage (nouvel onglet) : le retour arrière ramène sur le site
# Autres sites du cabinet, atteints par le même principe (page de passage, nouvel onglet, retour arrière préservé).
PASSAGES_AUTRES = {
    "joindre-le-cabinet": {"url": "https://www.psy-psy.fr/cabinet#lieux-cliniciens", "titre": "Joindre le cabinet",
             "lead": "Les coordonnées du cabinet s'ouvrent dans un instant. Pour revenir ici, utilisez le bouton « Retour » de votre navigateur.",
             "bouton": "Voir les coordonnées", "texte": "Vous y trouverez comment joindre chaque clinicien."},
    "emdr": {"url": "https://www.psy-psy.fr/emdr", "titre": "L'EMDR au cabinet",
             "lead": "La page du cabinet consacrée à l'EMDR s'ouvre dans un instant. Pour revenir ici, utilisez le bouton « Retour » de votre navigateur.",
             "bouton": "Voir l'EMDR au cabinet", "texte": "Vous y trouverez les indications de l'EMDR et le déroulement des séances."},
    "couple": {"url": "https://www.psy-psy.fr/couple", "titre": "Le travail de couple",
               "lead": "La page du cabinet consacrée au couple s'ouvre dans un instant. Pour revenir ici, utilisez le bouton « Retour » de votre navigateur.",
               "bouton": "Voir le travail de couple", "texte": "Vous y trouverez comment le cabinet accompagne les couples, ensemble ou au moment de se séparer."},
    "bilans": {"url": "https://www.psy-psy.fr/bilans", "titre": "Les bilans du cabinet",
               "lead": "La page du cabinet consacrée aux bilans, psychologique et neuropsychologique, s'ouvre dans un instant. Pour revenir ici, utilisez le bouton « Retour » de votre navigateur.",
               "bouton": "Voir les bilans", "texte": "Vous y trouverez les bilans proposés par le cabinet et la prise de rendez-vous."},
    "pedopsy": {"url": "https://www.psy-psy.fr/pedopsy", "titre": "L'accompagnement de l'enfant",
                "lead": "La page du cabinet consacrée à l'accompagnement de l'enfant s'ouvre dans un instant. Pour revenir ici, utilisez le bouton « Retour » de votre navigateur.",
                "bouton": "Voir l'accompagnement de l'enfant", "texte": "Vous y trouverez comment le cabinet accompagne l'enfant, et la famille avec lui."},
    "burnout-scolaire": {"url": "https://www.psy-psy.fr/burnout-scolaire", "titre": "Le burn-out scolaire",
                         "lead": "Le dossier du cabinet consacré au burn-out scolaire s'ouvre dans un instant. Pour revenir ici, utilisez le bouton « Retour » de votre navigateur.",
                         "bouton": "Voir le dossier burn-out scolaire", "texte": "Vous y trouverez comment reconnaître l'épuisement scolaire d'un enfant, d'un adolescent ou d'un étudiant, et comment le cabinet l'accompagne."},
    "bilan-mdph": {"url": "https://bilan-mdph.fr/", "titre": "Le bilan MDPH",
                   "lead": "Le site bilan-mdph.fr s'ouvre dans un instant. Pour revenir ici, utilisez le bouton « Retour » de votre navigateur.",
                   "bouton": "Voir bilan-mdph.fr", "texte": "Vous y trouverez comment un bilan peut accompagner un dossier MDPH, pour un enfant comme pour un adulte."},
}
URLS_PASSAGES = {LIEN for LIEN in [v["url"] for v in PASSAGES_AUTRES.values()]}
# Anciennes adresses conservées : une petite page de redirection (noindex) vers le site du cabinet.
REDIRECTIONS = {"equipe-cabinet": CABINET_URL, "le-cabinet": CABINET_URL, "lieux-de-consultation": CABINET_URL, "prendre-rendez-vous": CABINET_URL,
                "confidentialite": "mentions-legales.html"}

SVG = {
    "chev": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9l6 6 6-6"/></svg>',
    "arrow": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14M13 6l6 6-6 6"/></svg>',
    "arrowl": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M19 12H5M11 18l-6-6 6-6"/></svg>',
    "leaf": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 21c-4-2.5-7-6-7-10a7 7 0 0 1 14 0c0 4-3 7.5-7 10Z"/><path d="M12 12v-3"/></svg>',
    "cal": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="5" width="18" height="16" rx="3"/><path d="M8 3v4M16 3v4M3 10h18"/></svg>',
    "clock": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 3"/></svg>',
    "pen": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/></svg>',
    "warn": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 9v4M12 17h.01"/><path d="M10.3 3.9 2.6 17.2A2 2 0 0 0 4.3 20h15.4a2 2 0 0 0 1.7-2.8L13.7 3.9a2 2 0 0 0-3.4 0Z"/></svg>',
}

# ---------------------------------------------------------------------------
def read_pages():
    pages = {}
    for fn in sorted(os.listdir(PAGES_DIR)):
        if not fn.endswith(".html"):
            continue
        slug = fn[:-5]
        src = open(os.path.join(PAGES_DIR, fn), encoding="utf-8").read()
        m = re.match(r"\s*<!--meta\s*(\{.*?\})\s*-->\s*", src, re.S)
        if not m:
            sys.exit(f"[build] {fn} : bloc <!--meta … --> manquant")
        try:
            meta = json.loads(m.group(1))
        except json.JSONDecodeError as e:
            sys.exit(f"[build] {fn} : meta JSON invalide ({e})")
        meta["slug"] = slug
        meta["body"] = src[m.end():]
        pages[slug] = meta
    return pages


def section_of(slug):
    for s in SECTIONS:
        if slug == s["hub"] or slug in s["pages"]:
            return s
    return None


def url(slug):
    return "index.html" if slug == "index" else slug + ".html"


def abs_url(slug):
    return SITE if slug == "index" else SITE + slug + ".html"


def e(s):
    return html.escape(s, quote=True)


def strip_tags(s):
    # texte pur : codes HTML (&nbsp;, &amp;…) traduits, espace insécable conservée
    return re.sub(r"[^\S\u00a0]+", " ", html.unescape(re.sub(r"<[^>]+>", "", s))).strip()


def slugify(s):
    s = strip_tags(s).lower()
    s = s.replace("’", "'")
    tr = str.maketrans("àâäéèêëîïôöùûüçœ", "aaaeeeeiioouuuco")
    s = s.translate(tr)
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s[:60] or "section"


# ---------------------------------------------------------------------------
def nav_html(pages, current):
    cur_sec = section_of(current)
    items = []
    for s in SECTIONS:
        if s.get("in_menu") is False:
            continue
        hub = pages[s["hub"]]
        active = " is-active" if cur_sec and cur_sec["id"] == s["id"] else ""
        sub = f'<li class="sub-hub"><a href="{url(s["hub"])}"{" aria-current=\"page\"" if current == s["hub"] else ""}>Tout sur : {e(hub.get("nav_label", hub["title"]))}<small>{e(hub.get("nav_desc", ""))}</small></a></li>'
        for p in ouvertes(s["pages"]):
            pg = pages[p]
            cur = ' aria-current="page"' if p == current else ""
            sub += f'<li><a href="{url(p)}"{cur}>{e(pg.get("nav_label", pg["title"]))}</a></li>'
        for p, lab in s.get("extra", []):
            sub += f'<li><a href="{url(p)}"{" aria-current=\"page\"" if p == current else ""}>{e(lab)}</a></li>'
        items.append(
            f'<li class="nav-item has-sub"><button class="nav-link{active}" type="button" aria-haspopup="true" aria-expanded="false">{e(s["label"])}{SVG["chev"]}</button>'
            f'<ul class="sub-menu">{sub}</ul></li>')
    items.append(f'<li class="nav-item"><a class="nav-link" href="{CABINET_URL}" target="_blank" rel="noopener">Le Cabinet</a></li>')
    return '<nav class="main-nav" aria-label="Navigation principale"><ul class="nav-list">' + "".join(items) + "</ul></nav>"


def mobile_nav_html(pages, current):
    h = ''
    for s in SECTIONS:
        if s.get("in_menu") is False:
            continue
        hub = pages[s["hub"]]
        opened = " open" if section_of(current) and section_of(current)["id"] == s["id"] else ""
        h += f'<details class="mnav-group"{opened}><summary>{e(s["label"])}{SVG["chev"]}</summary><ul>'
        h += f'<li class="hub"><a href="{url(s["hub"])}"{" aria-current=\"page\"" if current == s["hub"] else ""}>{e(hub.get("nav_label", hub["title"]))}</a></li>'
        for p in ouvertes(s["pages"]):
            pg = pages[p]
            cur = ' aria-current="page"' if p == current else ""
            h += f'<li><a href="{url(p)}"{cur}>{e(pg.get("nav_label", pg["title"]))}</a></li>'
        for p, lab in s.get("extra", []):
            h += f'<li><a href="{url(p)}"{" aria-current=\"page\"" if p == current else ""}>{e(lab)}</a></li>'
        h += '</ul></details>'
    h += f'<a class="mnav-single" href="{CABINET_URL}" target="_blank" rel="noopener">Le Cabinet</a>'
    h += '<a class="mnav-single" href="faq.html">Questions fréquentes</a>'
    h += f'<div class="mnav-cta"><a class="btn btn-primary" href="{RDV}">{SVG["cal"]}Prendre rendez-vous</a><a class="btn btn-secondary" href="mailto:{MAIL}">Écrire au cabinet</a></div>'
    return (f'<div class="mobile-nav" id="mobileNav" role="dialog" aria-modal="true" aria-labelledby="mnavTitle">'
            f'<div class="panel-head"><h2 id="mnavTitle">Menu</h2><button class="icon-btn" id="btnCloseMenu" aria-label="Fermer le menu">'
            '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 6l12 12M18 6 6 18"/></svg></button></div>'
            f'<nav class="panel-body" aria-label="Navigation mobile">{h}</nav></div>')


def header_html(pages, current):
    return f'''<a class="skip-link" href="#contenu">Aller au contenu</a>
<div class="progress"><span id="progressBar"></span></div>
<div class="scrim" id="scrim"></div>
<header class="site-header" id="siteHeader">
  <div class="wrap header-inner">
    <a class="logo" href="index.html" aria-label="Burnout parental, accueil">
      <span class="logo-mark"><svg aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48"><defs><linearGradient id="bpg" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="48" y2="48"><stop offset="0" stop-color="#78AC8D"/><stop offset=".55" stop-color="#2D6650"/><stop offset="1" stop-color="#0F3427"/></linearGradient><g id="bph"><rect x="7.4" y="15" width="4.8" height="19" rx="2.4"/><path d="M7.4 30v2.200c0 1.500.6 2.700 1.700 3.700l6.600 5.900V43.600h7V39.600c0-1-.4-1.900-1.200-2.600L12.200 29.200z"/></g></defs><rect width="48" height="48" rx="12" fill="url(#bpg)"/><circle class="logo-head" cx="24" cy="17" r="6.2" fill="#9CC9A8"/><g fill="#F7F0DE"><use href="#bph"/><use href="#bph" transform="translate(48 0) scale(-1 1)"/></g><g fill="none" stroke="url(#bpg)" stroke-width="1.3" stroke-linecap="round"><path d="M12.900 31.200l6.400 5.700"/><path d="M35.100 31.200l-6.400 5.700"/></g></svg></span>
      <span class="logo-text"><span class="logo-name">Burnout parental</span><span class="logo-tagline">Épuisement parental</span></span>
    </a>
    {nav_html(pages, current)}
    <div class="header-actions">
      <button class="icon-btn" id="btnSearch" aria-haspopup="dialog" aria-controls="bpSearchDialog" aria-expanded="false" title="Rechercher" aria-label="Rechercher sur le site">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="10.5" cy="10.5" r="7"/><path d="m16 16 5 5"/></svg>
      </button>
      <button class="icon-btn" id="btnA11y" aria-haspopup="dialog" aria-controls="a11yPanel" aria-expanded="false" title="Affichage et lecture" aria-label="Ouvrir les options d'affichage et de lecture">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7-10-7-10-7Z"/></svg>
      </button>
      <a class="btn btn-primary" href="{RDV}" style="--bh:40px;padding:0 1.1em;font-size:.86rem;gap:0;"><span class="rdv-long">Prendre </span>RDV</a>
      <button class="icon-btn menu-btn" id="btnMenu" aria-haspopup="dialog" aria-controls="mobileNav" aria-expanded="false" aria-label="Ouvrir le menu">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16M4 12h16M4 17h16"/></svg>
      </button>
    </div>
  </div>
</header>
'''


def crumbs(pages, meta):
    slug = meta["slug"]
    trail = [("index", "Accueil")]
    sec = section_of(slug)
    if sec and slug != sec["hub"]:
        trail.append((sec["hub"], pages[sec["hub"]].get("nav_label", pages[sec["hub"]]["title"])))
    parent = meta.get("parent")
    if parent and parent not in [t[0] for t in trail] and parent in pages:
        trail.append((parent, pages[parent].get("nav_label", pages[parent]["title"])))
    trail.append((slug, meta.get("nav_label", meta.get("h1", meta["title"]))))
    items = "".join(
        f'<li><a href="{url(s)}">{e(l)}</a></li>' if s != slug else f'<li><span aria-current="page">{e(l)}</span></li>'
        for s, l in trail)
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": strip_tags(l), "item": abs_url(s)} for i, (s, l) in enumerate(trail)]}
    return f'<nav aria-label="Fil d\'Ariane"><ol class="crumbs">{items}</ol></nav>', ld


def page_tools():
    return f'''<div class="page-tools" data-reveal style="--d:.2s">
        <button class="tool-btn" id="btnAudio" aria-pressed="false"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 5 6 9H2v6h4l5 4V5Z"/><path d="M19 8a6 6 0 0 1 0 8M15.5 10.5a2.5 2.5 0 0 1 0 3"/></svg>Écouter cette page</button>
        <div class="share-wrap">
          <button class="tool-btn" id="btnShare" aria-haspopup="true" aria-expanded="false"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="M8.6 10.6 15.4 6.4M8.6 13.4l6.8 4.2"/></svg>Partager</button>
          <div class="popover" id="sharePopover">
            <button id="btnCopyLink"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10 13a5 5 0 0 0 7 0l3-3a5 5 0 0 0-7-7l-1.5 1.5"/><path d="M14 11a5 5 0 0 0-7 0l-3 3a5 5 0 0 0 7 7l1.5-1.5"/></svg>Copier le lien</button>
            <button id="btnPrint"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9V3h12v6M6 18H4a1 1 0 0 1-1-1v-5a1 1 0 0 1 1-1h16a1 1 0 0 1 1 1v5a1 1 0 0 1-1 1h-2"/><path d="M6 14h12v7H6z"/></svg>Imprimer</button>
          </div>
        </div>
      </div>'''


def add_ids_and_toc(body):
    """Donne un id à chaque <h2> de l'article et construit le sommaire."""
    entries = []
    used = set()

    def rep(m):
        attrs, inner = m.group(1), m.group(2)
        # Titre d'encadré (class="h3", aspect d'un h3) ou titre réservé aux lecteurs d'écran : hors sommaire.
        if re.search(r'class="(?:h3|sr-only)"', attrs):
            return m.group(0)
        idm = re.search(r'\sid="([^"]+)"', attrs)
        if idm:
            hid = idm.group(1)
        else:
            hid = slugify(inner)
            base, n = hid, 2
            while hid in used:
                hid = f"{base}-{n}"; n += 1
            attrs = attrs + f' id="{hid}"'
        used.add(hid)
        entries.append((hid, strip_tags(inner)))
        return f"<h2{attrs}>{inner}</h2>"

    body = re.sub(r"<h2((?:\s[^>]*)?)>(.*?)</h2>", rep, body, flags=re.S)
    return body, entries


TOC_JS = """<script>if(matchMedia('(max-width:999px)').matches)document.querySelector('.toc').removeAttribute('open')</script>"""


def toc_html(entries):
    if len(entries) < 2:
        return ""
    lis = "".join(f'<li><a href="#{h}">{e(t)}</a></li>' for h, t in entries)
    return f'<details class="toc" open><summary>Sommaire{SVG["chev"]}</summary><ol>{lis}</ol></details>' + TOC_JS


def pager_html(pages, slug):
    sec = section_of(slug)
    if not sec:
        return ""
    order = [sec["hub"]] + ouvertes(sec["pages"], slug)
    i = order.index(slug)
    prev = order[i - 1] if i > 0 else None
    nxt = order[i + 1] if i + 1 < len(order) else None
    if not prev and not nxt:
        return ""
    h = '<nav class="pager" aria-label="Pages voisines">'
    if prev:
        h += f'<a class="prev" href="{url(prev)}"><small>{SVG["arrowl"]}Page précédente</small><strong>{e(pages[prev].get("nav_label", pages[prev]["title"]))}</strong></a>'
    if nxt:
        h += f'<a class="next" href="{url(nxt)}"><small>Page suivante{SVG["arrow"]}</small><strong>{e(pages[nxt].get("nav_label", pages[nxt]["title"]))}</strong></a>'
    return h + "</nav>"


def section_nav_html(pages, slug):
    """« Dans cette rubrique » : toutes les pages de la rubrique, la page lue mise en évidence (on ne se perd plus)."""
    sec = section_of(slug)
    if not sec:
        return ""
    order = [sec["hub"]] + ouvertes(sec["pages"], slug)
    if slug not in order:
        return ""
    i = order.index(slug)
    lis = ""
    for n, p in enumerate(order):
        lab = pages[p].get("nav_label", pages[p]["title"]) if p != sec["hub"] else "Vue d'ensemble"
        if p == slug:
            lis += f'<li class="is-here"><span aria-current="page">{e(lab)}</span></li>'
        else:
            lis += f'<li><a href="{url(p)}">{e(lab)}</a></li>'
    return (f'<nav class="rub-nav" aria-label="Pages de la rubrique {e(sec["label"])}"><p class="rub-nav-title">Rubrique {e(sec["label"])}'
            f'<span>page {i + 1} sur {len(order)}</span></p><ol>{lis}</ol></nav>')


def related_html(pages, meta):
    rel = list(meta.get("related") or [])
    # Toujours au moins trois suggestions : on complète avec les pages voisines de la même rubrique.
    sec = section_of(meta["slug"])
    if sec and meta.get("kind") not in ("legal", "prive", "home") and len(rel) < 3:
        order = [sec["hub"]] + sec["pages"]
        if meta["slug"] in order:
            i = order.index(meta["slug"])
            for p in order[i + 1:] + order[:i]:
                if len(rel) >= 3:
                    break
                if p not in rel and p != meta["slug"]:
                    rel.append(p)
    if not rel:
        return ""
    cards = ""
    for r in rel:
        if r not in pages:
            sys.exit(f"[build] {meta['slug']} : page liée inconnue « {r} »")
        p = pages[r]
        sec = section_of(r)
        cards += f'<a href="{url(r)}"><small>{e(sec["label"] if sec else "Site")}</small><strong>{e(p.get("nav_label", p["title"]))}</strong></a>'
    return f'<section class="related" aria-labelledby="rel-title"><h2 id="rel-title">À lire ensuite</h2><div class="related-grid">{cards}</div></section>'


def cta_html(meta):
    if meta.get("kind") in ("legal", "prive"):
        return ""
    return f'''<section class="section" aria-label="Prendre contact">
    <div class="wrap">
      <div class="cta-band" data-reveal>
        <span class="eyebrow">Vous n'avez pas à porter ça seul·e</span>
        <h2 class="h-section">Un premier échange pour poser les choses clairement</h2>
        <p>Il permet de voir si cet accompagnement vous correspond, sans engagement. Au cabinet ou en téléconsultation.</p>
        <div class="actions">
          <a class="btn btn-primary btn-lg" href="{RDV}">{SVG["cal"]}Prendre rendez-vous</a>
          <a class="btn btn-secondary btn-lg" href="mailto:{MAIL}">{MAIL}</a>
        </div>
      </div>
    </div>
  </section>'''


def footer_html(pages, meta):
    """Pied de page identique à celui du site du cabinet : rangée 1 (liens à gauche, aucun ici ; partage à droite),
    rangée 2 (© à gauche, Mentions légales à droite)."""
    return '''<footer class="site-footer">
  <nav class="wrap footer-nav" aria-label="Autres pages"><div class="footer-share" id="footerShare" role="group" aria-label="Partager cette page"><span class="lib">Partager</span></div></nav>
  <div class="wrap footer-row">
    <span><a class="footer-cab" href="https://www.psy-psy.fr/cabinet" target="_blank" rel="noopener">© Cabinet Bouche &amp; Chmura</a></span>
    <span class="footer-right"><a href="mentions-legales.html">Mentions légales</a><i class="ghost" aria-hidden="true"></i><i class="ghost" aria-hidden="true"></i></span>
  </div>
</footer>'''


def fr_date(iso):
    try:
        d = datetime.date.fromisoformat(iso)
    except ValueError:
        return iso
    mois = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
    return f"{'1er' if d.day == 1 else d.day} {mois[d.month - 1]} {d.year}"


def a11y_panel():
    return '''<div class="audio-player" id="audioPlayer">
  <span class="audio-bars"><i></i><i></i><i></i></span>
  <span class="ap-label">Lecture de la page</span>
  <button id="apPlayPause" aria-label="Lecture / pause"><svg id="apIcon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="6 3 20 12 6 21 6 3"/></svg></button>
  <button id="apStop" aria-label="Arrêter la lecture"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="5" width="14" height="14" rx="2"/></svg></button>
</div>
<div class="a11y-panel" id="a11yPanel" role="dialog" aria-modal="true" aria-labelledby="a11yTitle">
  <div class="panel-head">
    <h2 id="a11yTitle">Affichage et lecture</h2>
    <button class="icon-btn" id="btnCloseA11y" aria-label="Fermer"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 6l12 12M18 6 6 18"/></svg></button>
  </div>
  <div class="panel-body">
    <div class="opt-group"><p class="opt-title">Taille du texte</p>
      <div class="seg" id="segFs"><button aria-label="Taille normale" data-fs="0" aria-pressed="true">A</button><button aria-label="Texte agrandi" data-fs="1" aria-pressed="false">A</button><button aria-label="Grand texte" data-fs="2" aria-pressed="false">A</button><button aria-label="Très grand texte" data-fs="3" aria-pressed="false">A</button></div></div>
    <div class="opt-group"><p class="opt-title">Thème</p>
      <div class="seg wrap" id="segTheme">
        <button data-theme="auto" aria-pressed="true"><span class="swatch" style="background:#EEE"></span>Auto</button>
        <button data-theme="light" aria-pressed="false"><span class="swatch" style="background:#F6F4EF"></span>Clair</button>
        <button data-theme="dark" aria-pressed="false"><span class="swatch" style="background:#182722"></span>Sombre</button>
        <button data-theme="sepia" aria-pressed="false"><span class="swatch" style="background:#F2E9D6"></span>Confort</button>
        <button data-theme="contrast" aria-pressed="false"><span class="swatch" style="background:#000"></span>Contraste élevé</button>
      </div></div>
    <div class="opt-group">
      <div class="switch-row"><label for="swSpacing">Espacement de lecture<br><small>Plus d'air entre les lignes et les lettres</small></label><button class="switch" id="swSpacing" role="switch" aria-checked="false"></button></div>
      <div class="switch-row"><label for="swMotion">Réduire les animations<br><small>Supprime les mouvements décoratifs</small></label><button class="switch" id="swMotion" role="switch" aria-checked="false"></button></div>
    </div>
  </div>
</div>
<div class="toast" id="toast" role="status">Lien copié</div>
<button class="to-top" id="toTop" aria-label="Retour en haut"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 19V5M5 12l7-7 7 7"/></svg></button>'''


def gate_html():
    if not PREVIEW:
        return ""
    return '''<div id="gatescreen">
  <div class="box">
    <h2>Aperçu privé</h2>
    <p>Ce site est en cours de préparation. Merci de saisir le code d'accès.</p>
    <label for="gatecode" class="sr-only">Code d'accès</label>
    <input id="gatecode" type="password" inputmode="numeric" placeholder="Code" autocomplete="off">
    <button type="button" id="gatebtn">Continuer</button>
    <div class="err" id="gateerr" aria-live="polite"></div>
  </div>
</div>
'''


def faq_ld(body):
    qa = []
    for m in re.finditer(r'<details[^>]*>\s*<summary>(.*?)</summary>\s*<div class="answer">(.*?)</div>\s*</details>', body, re.S):
        q = strip_tags(re.sub(r'<span class="pm"></span>', "", m.group(1)))
        a = strip_tags(m.group(2))
        if q and a:
            qa.append({"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}})
    if not qa:
        return None
    return {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": qa}


# Données structurées : aucun nom de personne (le nom du cabinet est formé de noms de personnes).
ORG = {"@type": "MedicalBusiness", "@id": SITE + "#cabinet", "name": "Cabinet de psychothérapie, de psychanalyse et de psychologie clinique",
       "url": SITE, "sameAs": [CABINET_URL], "email": MAIL,
       "address": {"@type": "PostalAddress", "addressLocality": "Colombes", "addressCountry": "FR"}, "areaServed": "France", "availableLanguage": "fr",
       "knowsAbout": "Burn-out parental"}


def jsonld(meta, body, crumb_ld):
    out = [] if meta["slug"] == "index" else [crumb_ld]  # l'accueil n'a pas de fil d'Ariane
    kind = meta.get("kind", "article")
    if meta["slug"] == "index":
        out.append({"@context": "https://schema.org", "@type": "WebSite", "@id": SITE + "#site", "name": "Burnout parental", "url": SITE, "inLanguage": "fr-FR",
                    "publisher": {"@id": SITE + "#cabinet"}})
        out.append(dict({"@context": "https://schema.org"}, **ORG))
    elif kind not in ("legal", "prive"):
        page = {"@context": "https://schema.org", "@type": "MedicalWebPage", "name": strip_tags(meta.get("h1", meta["title"])),
                "description": meta["description"], "url": abs_url(meta["slug"]), "inLanguage": "fr-FR",
                "dateModified": meta.get("updated", TODAY), "about": {"@type": "MedicalCondition", "name": "Burn-out parental"},
                "author": {"@type": "Organization", "@id": SITE + "#cabinet", "name": ORG["name"], "url": CABINET_URL}, "isPartOf": {"@id": SITE + "#site"},
                "publisher": {"@id": SITE + "#cabinet"},
                "audience": {"@type": "MedicalAudience", "audienceType": "Clinician" if meta["slug"].startswith("reflexion") else "Patient"}}
        if meta.get("quiz"):
            page["mainEntity"] = {"@type": "Quiz", "name": strip_tags(meta.get("h1", meta["title"])), "educationalUse": "self-assessment"}
        out.append(page)

    f = faq_ld(MASKER.mask_html(body) if meta["slug"] not in CLAIR_AUTORISE else body)  # texte sans les noms
    if f:
        out.append(f)
    return "\n".join('<script type="application/ld+json">' + json.dumps(o, ensure_ascii=False).replace("<", "\\u003c") + "</script>" for o in out)


def head_html(meta, body, crumb_ld):
    title = meta["title"]
    desc = meta["description"]
    canon = meta.get("canonical") or abs_url(meta["slug"])
    robots = '<meta name="robots" content="noindex,nofollow">' if (PREVIEW or meta.get("noindex") or meta["slug"] in CLAIR_AUTORISE or meta["slug"] in PAGES_PRIVEES) else '<meta name="robots" content="index,follow,max-image-preview:large">'
    gate_js = '<script>(function(){try{if(localStorage.getItem(\'bp_gate_ok\')===\'1\'){document.documentElement.classList.add(\'gate-ok\');}}catch(e){}})();</script>' if PREVIEW else ""
    return f'''<!DOCTYPE html>
<html lang="fr" class="ds">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
{gate_js}
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
{robots}
<link rel="canonical" href="{canon}">
<link rel="icon" href="favicon.svg?v=3" type="image/svg+xml"><link rel="icon" href="favicon-48.png?v=3" sizes="48x48" type="image/png"><link rel="apple-touch-icon" href="apple-touch-icon.png?v=3">
<link rel="sitemap" type="application/xml" href="sitemap.xml">
<meta property="og:site_name" content="Burnout parental">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:type" content="{'website' if meta['slug'] == 'index' else 'article'}">
<meta property="og:url" content="{canon}">
<meta property="og:locale" content="fr_FR">
<meta property="og:image" content="{SITE}og-image.png">
<meta property="og:image:alt" content="Burnout parental : le reconnaître et se faire accompagner">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{e(title)}">
<meta name="twitter:description" content="{e(desc)}">
<meta name="twitter:image" content="{SITE}og-image.png">
<meta name="theme-color" content="#12201C">
<script>(function(h){{h.classList.add('js');try{{var g=function(k){{return localStorage.getItem(k)}},t=g('bp-theme'),f=g('bp-fs');if(t&&t!=='auto')h.setAttribute('data-theme',t);if(f)h.setAttribute('data-fs',f);if(g('bp-spacing')==='on')h.setAttribute('data-spacing','on');if(g('bp-motion')==='off')h.setAttribute('data-motion','off');}}catch(e){{}}}})(document.documentElement);</script>
<link rel="preload" href="fonts/cormorant-600.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="fonts/inter-400.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="assets/site.css?v={asset_v('site.css')}">
<link rel="stylesheet" href="assets/recherche.css?v={asset_v('recherche.css')}">
<link rel="stylesheet" href="/reseau/reseau.css">
{jsonld(meta, body, crumb_ld)}
</head>
<body class="{'locked' if PREVIEW else ''}">
{gate_html()}'''


def hero_html(pages, meta, crumb):
    kind = meta.get("kind", "article")
    # durée de lecture : le code des questionnaires (blocs <script>) n'est pas du texte à lire
    lu = re.sub(r"<script\b.*?</script>", " ", meta["body"], flags=re.S)
    minutes = max(1, round(len(strip_tags(lu).split()) / 200))
    metas = f'<span>{SVG["clock"]}Lecture : {minutes} min</span><span>{SVG["pen"]}Rédigé par le cabinet</span><span>{SVG["cal"]}Mis à jour le {e(fr_date(meta.get("updated", TODAY)))}</span>'
    if meta.get("quiz"):
        metas = f'<span>{SVG["clock"]}Environ {meta["quiz"]} min</span><span>{SVG["pen"]}Rédigé par le cabinet</span><span>Vos réponses restent dans votre navigateur</span>'
    lead = f'<p class="lead" data-reveal style="--d:.08s">{meta["lead"]}</p>' if meta.get("lead") else ""
    # page introuvable : ni durée, ni auteur, ni date, ni boutons Écouter et Partager
    outils = "" if meta.get("sobre") else f'''<div class="hero-meta" data-reveal style="--d:.12s">{metas}</div>
      {page_tools()}'''
    return f'''<section class="page-hero">
    <div class="wrap">
      {crumb}
      <span class="eyebrow" data-reveal>{e(meta.get("eyebrow", section_of(meta["slug"])["label"] if section_of(meta["slug"]) else "Burnout parental"))}</span>
      <h1 class="h-display" data-reveal style="--d:.04s">{meta.get("h1", meta["title"])}</h1>
      {lead}
      {outils}
    </div>
  </section>'''


SVG_LOCK = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/></svg>'
DISCLAIMER = ('<div class="quiz-disclaimer">' + SVG_LOCK + '<span><strong>Confidentiel.</strong> Vos réponses restent dans votre navigateur : rien n\'est enregistré ni transmis. Le résultat s\'affiche immédiatement, avec un profil et des pistes concrètes.</span></div>')


def expand(body):
    return (body.replace("{{DISCLAIMER}}", DISCLAIMER).replace("{{RDV}}", RDV).replace("{{MAIL}}", MAIL)
            .replace("{{ARROW}}", SVG["arrow"]).replace("{{WARN}}", SVG["warn"]))


def sitemap_html(pages):
    h = '<div class="grid grid-3">'
    for s in SECTIONS:
        hub = pages[s["hub"]]
        lis = f'<li><a href="{url(s["hub"])}"><strong>{e(hub.get("nav_label", hub["title"]))}</strong></a></li>'
        lis += "".join(f'<li><a href="{url(p)}">{e(pages[p].get("nav_label", pages[p]["title"]) + (" (accès réservé)" if p in PAGES_PRIVEES else ""))}</a></li>' for p in s["pages"])
        h += f'<div class="card" data-reveal><h2 style="font-size:1.2rem;margin:0 0 10px">{e(s["label"])}</h2><ul class="check-list" style="gap:7px">{lis}</ul></div>'
    h += f'<div class="card" data-reveal><h2 style="font-size:1.2rem;margin:0 0 10px">Autres pages</h2><ul class="check-list" style="gap:7px"><li><a href="index.html">Accueil</a></li><li><a href="{CABINET_URL}" target="_blank" rel="noopener">Le Cabinet (site du cabinet)</a></li><li><a href="mentions-legales.html">Mentions légales et politiques</a></li></ul></div>'
    return h + "</div>"


def hors_extraits(out):
    """Google ne reconnaît data-nosnippet que sur div, span et section : le contenu des menus, du fil d'Ariane, du sommaire,
    des pages voisines et du pied de page est placé dans une enveloppe sans effet sur l'affichage (.nosn, display:contents)."""
    ouvre, ferme = '<div class="nosn" data-nosnippet>', '</div>'
    for motif in (r'(<header\b[^>]*class="site-header"[^>]*>)(.*?)(</header>)', r'(<footer\b[^>]*class="site-footer"[^>]*>)(.*?)(</footer>)',
                  r'(<aside\b[^>]*aria-label="Sommaire de la page"[^>]*>)(.*?)(</aside>)', r'(<nav\b[^>]*aria-label="Fil d\'Ariane"[^>]*>)(.*?)(</nav>)',
                  r'(<nav\b[^>]*class="pager"[^>]*>)(.*?)(</nav>)', r'(<nav\b[^>]*class="rub-nav"[^>]*>)(.*?)(</nav>)'):
        out = re.sub(motif, lambda m: m.group(1) + ouvre + m.group(2) + ferme + m.group(3), out, count=1, flags=re.S)
    return re.sub(r'<div class="(mobile-nav|a11y-panel|audio-player)"', r'<div data-nosnippet class="\1"', out)


def render(pages, meta):
    slug = meta["slug"]
    body = expand(meta["body"])
    if slug == "glossaire":
        body = recherche.prepare_glossary(body)
    if slug == "faq":
        body = recherche.prepare_faq(body)
    if "{{SITEMAP}}" in body:
        body = body.replace("{{SITEMAP}}", sitemap_html(pages))
    crumb, crumb_ld = crumbs(pages, meta)
    kind = meta.get("kind", "article")
    head = head_html(meta, body, crumb_ld)
    hdr = header_html(pages, slug)
    if kind == "home":
        main = f'<main id="contenu">\n{body}\n{cta_html(meta)}\n</main>'
    elif kind in ("hub", "legal", "plain", "prive"):
        main = f'''<main id="contenu">
  {hero_html(pages, meta, crumb)}
  {body}
  <section class="section"><div class="wrap">{related_html(pages, meta)}{section_nav_html(pages, slug)}{pager_html(pages, slug)}</div></section>
  {cta_html(meta)}
</main>'''
    else:
        body, entries = add_ids_and_toc(body)
        toc = toc_html(entries) if meta.get("toc", True) else ""
        aside = f'<aside aria-label="Sommaire de la page">{toc}</aside>' if toc else ""
        layout = f'<div class="article-layout">{aside}<div class="article-body prose">{body}</div></div>' if toc else f'<div class="prose">{body}</div>'
        main = f'''<main id="contenu">
  {hero_html(pages, meta, crumb)}
  <section class="section" style="padding-top:0"><div class="wrap">{layout}{related_html(pages, meta)}{section_nav_html(pages, slug)}{pager_html(pages, slug)}</div></section>
  {cta_html(meta)}
</main>'''
    search_dialog = '''<dialog class="bp-search-dialog" id="bpSearchDialog" aria-labelledby="bpSearchTitle">
  <div class="bp-search-head"><div class="bp-search-heading"><h2 id="bpSearchTitle">Rechercher</h2><button class="icon-btn" id="bpSearchClose" aria-label="Fermer la recherche"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 6l12 12M18 6 6 18"/></svg></button></div>
  <label for="bpSearchInput">Posez votre question avec vos mots</label><input id="bpSearchInput" type="search" placeholder="Ex. : je crie sur mes enfants, sommeil, test…" autocomplete="off" spellcheck="false" enterkeyhint="search" aria-controls="bpSearchResults"><p class="bp-search-status" id="bpSearchStatus" role="status" aria-live="polite">Les réponses apparaissent dès les premières lettres, même avec une faute de frappe.</p></div>
  <div class="bp-search-results" id="bpSearchResults"></div>
</dialog>'''
    out = head + "\n" + hdr + main + "\n" + footer_html(pages, meta) + "\n" + mobile_nav_html(pages, slug) + "\n" + a11y_panel() + "\n" + search_dialog + '\n<script src="assets/site.js?v=' + asset_v('site.js') + '" defer onerror="document.documentElement.classList.remove(\'js\')"></script>\n<script src="/reseau/reseau.js" defer></script>\n<script src="assets/recherche-moteur.js?v=' + asset_v('recherche-moteur.js') + '" defer></script>\n<script src="assets/recherche.js?v=' + asset_v('recherche.js') + '" defer></script>\n<script src="/assets/mesure.js" defer></script>\n</body>\n</html>\n'
    if slug not in CLAIR_AUTORISE:
        MASKER.used = {}
        out = MASKER.mask_html(out)
        if MASKER.used:
            css = nomsmod.BASE_CSS + "\n" + MASKER.css_for()
            out = out.replace("</head>", "<style>\n" + css + "\n</style>\n</head>", 1)
    # Preserve the deployed site's exclusion of repeated navigation from search snippets.
    out = re.sub(r'<(header|nav|footer)\b(?![^>]*\bdata-nosnippet)', r'<\1 data-nosnippet', out)
    out = hors_extraits(out)
    return typo_fr(out)


# ---------------------------------------------------------------------------------------------
# Typographie française : espace insécable avant : ; ? ! % et à l'intérieur des guillemets « … »,
# uniquement dans les nœuds de texte (jamais dans les balises, attributs, <script>, <style>,
# JSON-LD, commentaires ni dans le bloc chiffré, qui est un attribut). Les questionnaires
# (<script type="application/json">) sont traités : leurs chaînes contiennent le texte affiché.
# Rien n'est ajouté quand il n'y a pas d'espace (12:30, https:, :-) restent tels quels).
# ---------------------------------------------------------------------------------------------
NBSP = "\u00a0"
_TOKENS = re.compile(r'(<!--.*?-->|<script\b[^>]*>.*?</script>|<style\b[^>]*>.*?</style>|<[^>]+>)', re.S)
_JSON_BLOCK = re.compile(r'^<script type="application/json">', re.S)
_AVANT = re.compile(r'(?:(?<=\S)|^)[ \u202f]+(?=[:;?!%])')
_OUVRANT = re.compile(r'«[ \u202f]+')
_FERMANT = re.compile(r'[ \u202f]+»')


def typo_texte(t):
    t = _AVANT.sub(NBSP, t)
    t = _OUVRANT.sub("«" + NBSP, t)
    t = _FERMANT.sub(NBSP + "»", t)
    return t


def typo_fr(html_out):
    parts = _TOKENS.split(html_out)
    for i, p in enumerate(parts):
        if i % 2 == 0:
            parts[i] = typo_texte(p)
        elif _JSON_BLOCK.match(p):
            inner = _TOKENS.split(p[len('<script type="application/json">'):-len("</script>")])
            parts[i] = '<script type="application/json">' + "".join(typo_texte(x) if j % 2 == 0 else x for j, x in enumerate(inner)) + "</script>"
    return "".join(parts)


_TYPO_FAUTE = re.compile(r'(?:\S|^) [:;?!%]|« | »')


def typo_fautes(html_out):
    """Espaces ordinaires restant avant : ; ? ! % ou dans les guillemets, dans les nœuds de texte."""
    fautes = []
    parts = _TOKENS.split(html_out)
    for i, p in enumerate(parts):
        if i % 2 == 1 and _JSON_BLOCK.match(p):
            p = " ".join(x for j, x in enumerate(_TOKENS.split(p[len('<script type="application/json">'):-len("</script>")])) if j % 2 == 0)
        elif i % 2 == 1:
            continue
        for m in _TYPO_FAUTE.finditer(p):
            fautes.append(p[max(0, m.start() - 25):m.end() + 10].replace("\n", " "))
    return fautes


def render_passage(pages, slug, dest, titre, lead, bouton, texte, description=None):
    """Page de passage : page du site (en-tête, menu, pied de page) qui, une seconde après son ouverture dans un
    nouvel onglet, envoie cet onglet vers l'autre site. Le drapeau en sessionStorage évite toute boucle : au retour
    arrière, la page reste affichée avec ses boutons."""
    cle = "bp_passage_" + slug
    meta = {
        "slug": slug, "title": titre, "description": description or (titre + " : page de passage."),
        "h1": titre, "eyebrow": titre, "nav_label": titre, "lead": lead,
        "kind": "prive", "related": [], "quiz": None, "toc": False, "noindex": True, "canonical": dest,
        "body": f'''<section class="section" style="padding-top:0"><div class="wrap">
  <p class="hero-actions" style="margin:0 0 18px"><a class="btn btn-primary btn-lg" id="passageLien" href="{dest}">{SVG["arrow"]}{bouton}</a><a class="btn btn-secondary btn-lg" href="index.html">Retour à l'accueil</a></p>
  <p>{texte}</p>
</div></section>
<script>(function(){{var nav=performance.getEntriesByType('navigation')[0];if(nav&&nav.type==='back_forward')return;var K='{cle}';try{{if(sessionStorage.getItem(K)==='1')return;sessionStorage.setItem(K,'1');}}catch(e){{return;}}var a=document.getElementById('passageLien');if(!a)return;var timer=setTimeout(function(){{location.assign(a.href);}},2000);window.addEventListener('pagehide',function(){{clearTimeout(timer);}},{{once:true}});}})();</script>''',
    }
    return render(pages, meta)


def render_404(pages):
    lis = "".join(f'<li><a href="{u}">{e(t)}</a></li>' for u, t in (("index.html", "Accueil"), ("test-burnout-parental.html", "Le test de burn-out parental"), ("signes-symptomes.html", "Signes et symptômes"), ("quand-consulter.html", "Quand consulter"), ("plan-du-site.html", "Plan du site")))
    return render(pages, {"slug": "404", "title": "Page introuvable", "description": "Cette adresse ne correspond à aucune page du site.", "h1": "Cette page est introuvable", "eyebrow": "Burnout parental", "nav_label": "Page introuvable", "lead": "L'adresse a peut-être changé. Voici où reprendre votre lecture.", "kind": "prive", "related": [], "quiz": None, "toc": False, "noindex": True, "sobre": True, "body": f'<section class="section" style="padding-top:0"><div class="wrap"><ul class="check-list">{lis}</ul></div></section>'})


def render_cabinet(pages, slug):
    return render_passage(pages, slug, CABINET_URL, "Le cabinet",
                          "Le site du cabinet s'ouvre dans un instant. Pour revenir ici, utilisez le bouton « Retour » de votre navigateur.",
                          "Voir le cabinet", "Vous y trouverez la présentation de l'équipe, les lieux de consultation et la prise de rendez-vous.",
                          "Le cabinet est présenté sur son site dédié.")


def chiffrer(texte, mdp):
    """Chiffre un texte avec PBKDF2-SHA256 (200 000 tours) + AES-256-GCM. Sel et IV sont dérivés de
    l'empreinte du contenu (uniques par contenu, mais stables : le build reste reproductible)."""
    try:
        from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    except ImportError:
        sys.exit("[build] module cryptography manquant : pip install cryptography (en dehors du dépôt)")
    import hashlib, base64
    data = texte.encode("utf-8")
    h = hashlib.sha256(data).digest()
    salt = hashlib.sha256(b"sel" + h).digest()[:16]
    iv = hashlib.sha256(b"iv" + h).digest()[:12]
    key = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=200000).derive(mdp.encode("utf-8"))
    ct = AESGCM(key).encrypt(iv, data, None)
    return base64.b64encode(salt + iv + ct).decode("ascii")


def render_prive(pages, meta):
    """Page publique neutre + contenu complet chiffré dans la page (déchiffré par assets/site.js après mot de passe)."""
    # le contenu chiffré (plus d'un Mo) est un fichier à part, lu seulement quand le visiteur ouvre l'accès réservé
    nom_coffre = "coffre-%s.txt" % meta["slug"]
    # Updating public navigation must not rewrite a private vault or change its access password.
    if not os.path.exists(os.path.join(ROOT, nom_coffre)) or os.environ.get('BP_REBUILD_PRIVATE') == '1':
        complet = render(pages, meta)  # rendu habituel, jamais écrit en clair sur le disque
        left = MASKER.leftovers(complet)
        if left:
            sys.exit(f"[build] {meta['slug']} (contenu protégé) : nom(s) en clair : {', '.join(left)}")
        style = re.search(r"<style>\n\.nm\{.*?</style>", complet, re.S)
        main = re.search(r"<main id=\"contenu\">(.*?)</main>", complet, re.S)
        payload = json.dumps({"css": re.sub(r"</?style>", "", style.group(0)) if style else "", "html": main.group(1)}, ensure_ascii=False)
        blob = chiffrer(payload, MDP_PRIVE)
        with open(os.path.join(ROOT, nom_coffre), "w", encoding="utf-8") as fc:
            fc.write(blob)
    pub = dict(meta)
    pub.update({
        "title": "Panorama des instruments de mesure (accès réservé)",
        "description": "Panorama documentaire réservé. Les six auto-tests publics restent accessibles gratuitement.",
        "h1": "Panorama des instruments de mesure (accès réservé)",
        "eyebrow": "Accès réservé",
        "lead": "Le panorama documentaire des instruments de mesure est actuellement réservé. Les six auto-tests publics restent accessibles gratuitement.",
        "nav_label": "Panorama des instruments (accès réservé)",
        "kind": "prive", "related": [], "quiz": None,
        "body": f'''<section class="section" style="padding-top:0"><div class="wrap-narrow">
  <p><a class="btn btn-primary" href="index.html">Retour à l'accueil</a> <a class="btn btn-secondary" href="auto-tests.html">Les auto-tests</a></p>
  <div class="vault" id="vault" data-vault-src="/{nom_coffre}">
    <button type="button" class="tool-btn vault-btn" id="vaultBtn" aria-expanded="false" aria-controls="vaultForm">Accès réservé</button>
    <form class="vault-form" id="vaultForm" hidden>
      <label for="vaultPwd">Mot de passe</label>
      <input type="password" id="vaultPwd" autocomplete="current-password">
      <button type="submit" class="btn btn-secondary">Ouvrir</button>
      <span class="vault-msg" id="vaultMsg" aria-live="polite"></span>
    </form>
  </div>
</div></section>''',
    })
    return render(pages, pub)


# ---------------------------------------------------------------------------
def check(pages, outputs):
    errors = []
    known = set(outputs.keys()) | {"index.html"}
    for slug, html_out in outputs.items():
        n_h1 = len(re.findall(r"<h1[\s>]", html_out))
        if n_h1 != 1:
            errors.append(f"{slug}: {n_h1} balises h1")
        for href in re.findall(r'href="([^"#?]+)(?:[#?][^"]*)?"', html_out):
            if href.startswith(("http", "mailto:", "tel:", "data:")):
                continue
            if href.endswith(".html") and href not in known:
                errors.append(f"{slug}: lien cassé vers {href}")
            elif not href.endswith(".html") and href != "sitemap.xml" and not href.startswith("/reseau/") and not os.path.exists(os.path.join(ROOT, href.lstrip('/'))):
                errors.append(f"{slug}: fichier manquant {href}")
        for href in re.findall(r'href="#([^"]+)"', html_out):
            if href == "contenu" or href.startswith("rdv"):
                continue
            if f'id="{href}"' not in html_out:
                errors.append(f"{slug}: ancre #{href} introuvable")
        for src in re.findall(r'<img[^>]+>', html_out):
            if 'alt=' not in src:
                errors.append(f"{slug}: image sans attribut alt")
        if slug.replace(".html", "") not in CLAIR_AUTORISE:
            left = MASKER.leftovers(html_out)
            if left:
                errors.append(f"{slug}: nom(s) encore en clair : {', '.join(left)}")
            for u in set(re.findall(r'(?:href|src)="([^"]+)"', html_out)) | set(re.findall(r'https?://[^\s<>"]+', html_out)) | set(re.findall(r'[\w.\-]+@[\w.\-]+\.\w+', html_out)):
                if MASKER.name_in_url(u):
                    errors.append(f"{slug}: adresse contenant un nom : {u}")
            # Aucun lien externe (hors cabinet / prise de rendez-vous) et aucun numéro d'urgence : décision du client.
            for u in set(re.findall(r'(?:href|src)="([^"]+)"', html_out)) | set(re.findall(r'https?://[^\s<>"]+', html_out)):
                if u.startswith(("http://", "https://")) and u != LIEN_CABINET_AUTORISE and not (u in URLS_PASSAGES and slug.replace(".html", "") in PASSAGES_AUTRES) and not any(d in u for d in LIENS_AUTORISES):
                    errors.append(f"{slug}: lien externe interdit : {u}")
            txt = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html_out, flags=re.S)
            txt = re.sub(r"<[^>]+>", " ", txt)
            txt_controle_secours = txt
            if slug.replace(".html", "") in PAGES_DANGER_IMMEDIAT:
                if txt.count(PHRASE_DANGER_IMMEDIAT) != 1:
                    errors.append(f"{slug}: phrase de sécurité absente ou répétée")
                else:
                    txt_controle_secours = txt.replace(PHRASE_DANGER_IMMEDIAT, " ", 1)
            for m in re.finditer(r"\b3114\b|\b3919\b|\b119\b(?!\s*(?:items?|pages?|parents?|participants?|\d|%|-))|\bSAMU\b|Enfance en [Dd]anger|appelez le 15\b|\ble 15 (?:pour|en|sans|ou)\b|\b15, le 3114|urgent-num", txt_controle_secours):
                errors.append(f"{slug}: numéro ou dispositif d'urgence interdit : « {m.group(0)} »")
            if slug.replace(".html", "") not in PAGES_DOCUMENTAIRES:
                for m in re.finditer(EXPRESSIONS_INTERDITES, txt_controle_secours):
                    errors.append(f"{slug}: recours extérieur interdit : « {m.group(0)} »")
            if txt.count(PHRASE_CADRAGE) > 1:
                errors.append(f"{slug}: phrase de cadrage présente {txt.count(PHRASE_CADRAGE)} fois (une seule attendue)")
            if slug.replace(".html", "") not in PAGES_DOCUMENTAIRES | PAGES_EXEMPTEES_FORMULES:
                for m in re.finditer(FORMULES_INTERDITES, txt.replace(PHRASE_CADRAGE, " ")):
                    errors.append(f"{slug}: formule défensive interdite : « {m.group(0)} »")
            if slug.replace(".html", "") not in PAGES_DOCUMENTAIRES | PAGES_EXEMPTEES_AFFIRMATIONS:
                for m in re.finditer(AFFIRMATIONS_INTERDITES, txt, flags=re.I):
                    errors.append(f"{slug}: affirmation non vérifiable sur le cabinet (ou argent) : « {m.group(0)} »")
            for f_ in typo_fautes(html_out):
                errors.append(f"{slug}: espace ordinaire avant une ponctuation (typographie) : « {f_} »")
            est_passage = slug.replace(".html", "") in ({o for o, d in REDIRECTIONS.items() if d == CABINET_URL} | set(PASSAGES_AUTRES))
            for m in re.finditer(r'<a\b[^>]*href="https://www\.psy-psy\.fr[^"]*"[^>]*>', html_out):
                if not est_passage:
                    errors.append(f"{slug}: lien direct vers le site du cabinet (passer par {CABINET_PAGE}) : {m.group(0)}")
            est_passage = est_passage or slug.replace(".html", "") in PASSAGES_AUTRES
            for m in re.finditer(r'<a\b[^>]*href="(?:' + "|".join(re.escape(x) for x in [CABINET_PAGE] + [k + ".html" for k in PASSAGES_AUTRES]) + r')"[^>]*>', html_out):
                if not est_passage and ('target="_blank"' not in m.group(0) or 'rel="noopener"' not in m.group(0)):
                    errors.append(f"{slug}: lien vers le cabinet sans nouvel onglet : {m.group(0)}")
            for m in re.finditer(ALERTE_INTERDITE, html_out):
                errors.append(f"{slug}: résidu de l'encadré d'alerte des tests (supprimé) : « {m.group(0)} »")
            unl = MASKER.unlisted_citations(html_out)
            if unl:
                errors.append(f"{slug}: nom(s) probable(s) non listé(s) dans _build/noms.json : {', '.join(unl)}")
    with open(os.path.join(ROOT, "assets", "site.js"), encoding="utf-8") as f:
        js = f.read()
    for m in re.finditer(ALERTE_INTERDITE, js):
        errors.append(f"assets/site.js: résidu de l'encadré d'alerte des tests (supprimé) : « {m.group(0)} »")
    if js.count(PHRASE_CADRAGE) != 1 or 'var CADRAGE="' + PHRASE_CADRAGE + '"' not in js:
        errors.append("assets/site.js: la phrase de cadrage (CADRAGE) doit être identique à PHRASE_CADRAGE, une seule fois")
    if PHRASE_CADRAGE in DISCLAIMER:
        errors.append("la phrase de cadrage ne doit pas figurer en début de test (DISCLAIMER)")
    titles = {}
    for slug, m in pages.items():
        titles.setdefault(m["title"], []).append(slug)
        if len(m["description"]) > 170:
            errors.append(f"{slug}: meta description trop longue ({len(m['description'])} caractères)")
    for t, s in titles.items():
        if len(s) > 1:
            errors.append(f"titre en double « {t} » : {', '.join(s)}")
    if errors:
        print("\n".join("[build] " + x for x in errors))
        sys.exit(1)


MASKER = None


def main():
    global MASKER
    MASKER = nomsmod.Masker()
    pages = read_pages()
    expected = set(STANDALONE) | {s["hub"] for s in SECTIONS} | {p for s in SECTIONS for p in s["pages"]}
    missing = expected - set(pages)
    if missing:
        sys.exit("[build] pages manquantes dans _build/pages : " + ", ".join(sorted(missing)))
    extra = set(pages) - expected
    if extra:
        sys.exit("[build] pages non déclarées dans SECTIONS/STANDALONE : " + ", ".join(sorted(extra)))
    outputs = {}
    for slug, meta in pages.items():
        outputs[url(slug)] = render_prive(pages, meta) if slug in PAGES_PRIVEES else render(pages, meta)
    for old, dest in REDIRECTIONS.items():
        if dest == CABINET_URL:
            outputs[old + ".html"] = render_cabinet(pages, old)
    for sl, d in PASSAGES_AUTRES.items():
        outputs[sl + ".html"] = render_passage(pages, sl, d["url"], d["titre"], d["lead"], d["bouton"], d["texte"])
    outputs['404.html'] = render_404(pages)
    passage = {old + ".html" for old, dest in REDIRECTIONS.items() if dest == CABINET_URL} | {sl + ".html" for sl in PASSAGES_AUTRES}
    passage_cabinet = {old + ".html" for old, dest in REDIRECTIONS.items() if dest == CABINET_URL}
    for fn in list(outputs):
        if fn not in passage_cabinet:
            outputs[fn] = outputs[fn].replace('href="' + CABINET_URL + '"', 'href="' + CABINET_PAGE + '"')
        # The shared bridge starts from the exact page being read, not an intermediate page.
        destinations = {old + '.html': dest for old, dest in REDIRECTIONS.items() if dest == CABINET_URL}
        destinations.update({sl + '.html': data['url'] for sl, data in PASSAGES_AUTRES.items()})
        for old, dest in destinations.items():
            outputs[fn] = outputs[fn].replace('href="' + old + '"', 'href="' + old + '" data-reseau-url="' + dest + '"')
    check(pages, outputs)
    # servie à n'importe quelle profondeur : toutes les adresses partent de la racine
    outputs['404.html'] = re.sub(r'(href|src)="(?!https?:|/|#|mailto:|tel:|data:)', r'\1="/', outputs['404.html']).replace('href="/index.html"', 'href="/"')
    catalogue = recherche.write_catalogue(ROOT, pages, outputs, PAGES_PRIVEES)
    actualiser_reseau = os.path.join(ROOT, 'reseau', 'actualiser.py')
    if os.path.isfile(actualiser_reseau) and os.path.isfile(os.path.join(ROOT, 'reseau', 'site.json')):
        import runpy
        runpy.run_path(actualiser_reseau)['actualiser'](ROOT)
    for fn, content in outputs.items():
        with open(os.path.join(ROOT, fn), "w", encoding="utf-8") as f:
            f.write(content)
    for old, dest in REDIRECTIONS.items():
        if dest == CABINET_URL:
            continue  # déjà écrite ci-dessus (page du site, nouvel onglet)
        canon = dest if dest.startswith("http") else SITE + dest
        with open(os.path.join(ROOT, old + ".html"), "w", encoding="utf-8") as f:
            f.write(typo_fr(f'<!DOCTYPE html>\n<html lang="fr"><head><meta charset="UTF-8"><title>Redirection</title><meta name="robots" content="noindex">'
                            f'<link rel="canonical" href="{canon}"><link rel="icon" href="favicon.svg?v=3" type="image/svg+xml"><link rel="icon" href="favicon-48.png?v=3" sizes="48x48" type="image/png"><link rel="apple-touch-icon" href="apple-touch-icon.png?v=3"><meta http-equiv="refresh" content="0;url={dest}"></head>'
                            f'<body><p>Cette page a été déplacée : <a href="{dest}" rel="noopener">{dest}</a>.</p></body></html>\n'))
    # sitemap
    order = ["index"] + [x for s in SECTIONS for x in [s["hub"]] + s["pages"]] + ["plan-du-site"]
    urls = []
    for slug in order:
        if slug in CLAIR_AUTORISE or slug in PAGES_PRIVEES:
            continue
        m = pages[slug]
        prio = "1.0" if slug == "index" else ("0.8" if slug in {s["hub"] for s in SECTIONS} else ("0.5" if slug.startswith("reflexion") or slug in ("mentions-legales", "plan-du-site") else "0.7"))
        urls.append(f"  <url><loc>{abs_url(slug)}</loc><lastmod>{m.get('updated', TODAY)}</lastmod><changefreq>monthly</changefreq><priority>{prio}</priority></url>")
    with open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(urls) + "\n</urlset>\n")
    with open(os.path.join(ROOT, "robots.txt"), "w", encoding="utf-8") as f:
        if PREVIEW:
            f.write("# Site en préparation : exploration interdite. Au lancement, mettre PREVIEW = False\n# dans _build/build.py et relancer le script : ce fichier sera réécrit automatiquement.\nUser-agent: *\nDisallow: /\n")
        else:
            f.write(f"User-agent: *\nAllow: /\nDisallow: /_build/\nDisallow: /mesure.php\n\nSitemap: {SITE}sitemap.xml\n")
    print(f"[build] {len(outputs)} pages générées, {len(catalogue)} entrées de recherche publique, sitemap.xml et robots.txt écrits (PREVIEW={PREVIEW}). "
          f"{len(MASKER.index)} noms masqués ; en clair uniquement sur : {', '.join(sorted(CLAIR_AUTORISE)) or 'aucune page'}.")


if __name__ == "__main__":
    main()
