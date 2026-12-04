from dash import dcc, callback, html, ctx
from dash.dependencies import Input, Output, State, ALL

from configuration import (
    POLICE,
    COULEURS_GROUPES,
    COULEUR_GROUPE_DEFAUT,
    COULEURS,
    AFFICHAGE
)

from services import (
    obtenir_configuration_toutes,
    message_erreur_saisie
)

PREFIXE_MESSAGE_ERREUR = AFFICHAGE.get("prefixe_message_erreur", "Saisie invalide")

@callback(
    Output("conteneur-configuration", "children")  # même clé de config (10 s)
)
def mettre_a_jour_configuration():
    donnees = obtenir_configuration_toutes()
    return construire_page_configuration(donnees)

from dash.dependencies import Input, Output, State, ALL

@callback(
    Output("message-configuration", "children"),
    Input({"type": "cfg-valeur", "categorie": ALL, "element": ALL}, "n_blur"),
    Input({"type": "cfg-valeur", "categorie": ALL, "element": ALL}, "n_submit"),
    State({"type": "cfg-valeur", "categorie": ALL, "element": ALL}, "value"),
    prevent_initial_call=True
)
def transmettre_modification(n_blurs, n_submits, valeurs):
    """
    Transmet immédiatement la valeur d'un élément de configuration
    dès la validation de sa saisie (sortie de champ ou touche Entrée).
    - Champ identifié par le couple (categorie, element) : ctx.triggered_id
    - Validation par le FORMAT de l'élément (motif fourni par l'API)
    - Valeur transmise telle quelle (chaîne, sans mise en forme)
    - Envoi individuel : POST /configuration/valeur
    - Message : préfixe (configuration) + modele
    """

    # 1. Champ déclencheur : identité (categorie, element)
    identite = ctx.triggered_id
    if not isinstance(identite, dict) or identite.get("type") != "cfg-valeur":
        return ""                                  # Déclenchement non lié à un champ

    nom_categorie = identite["categorie"]
    nom_element = identite["element"]

    # 2. Valeur courante de CE champ (dans les listes des entrées déclenchées)
    valeur_saisie = None
    for groupe in ctx.inputs_list:                 # groupe n_blur puis groupe n_submit
        for entree in groupe:
            if entree["id"] == identite:
                valeur_saisie = entree["value"]
                break
        if valeur_saisie is not None:
            break

    # 3. Descripteur de référence (le couple (categorie, element) est unique)
    donnees_initiales = obtenir_configuration_toutes()
    descripteur = donnees_initiales.get(nom_categorie, {}).get(nom_element)
    if descripteur is None:
        return f"❌ {message_erreur_saisie(PREFIXE_MESSAGE_ERREUR, nom_element)} (élément introuvable)"

    # 4. Les éléments non modifiables (readOnly) ne sont jamais transmis
    if not descripteur.get("modifiable", False):
        return ""

    modele = descripteur.get("modele", "")
    format_configuration = descripteur.get("format")

    # 5. Saisie obligatoire : champ vide -> signalé, rien n'est transmis
    if valeur_saisie is None or str(valeur_saisie).strip() == "":
        return f"❌ {message_erreur_saisie(PREFIXE_MESSAGE_ERREUR, modele)} (saisie obligatoire)"

    # 6. Validation par le FORMAT de l'élément
    valide, valeur_convertie, _ = valider_valeur_configuree(valeur_saisie, format_configuration)
    if not valide:
        return f"❌ {message_erreur_saisie(PREFIXE_MESSAGE_ERREUR, modele)}"

    # 7. Envoi uniquement si la valeur a réellement changé
    valeur_reference = descripteur.get("valeur")
    if isinstance(valeur_convertie, (int, float)) and isinstance(valeur_reference, (int, float)):
        non_modifie = abs(valeur_convertie - float(valeur_reference)) < 1e-9
    else:
        non_modifie = str(valeur_convertie) == str(valeur_reference)
    if non_modifie:
        return ""

    # 8. Transmission individuelle
    try:
        envoyer_configuration_valeur(nom_categorie, nom_element, valeur_convertie)
    except Exception:
        return f"❌ {message_erreur_saisie(PREFIXE_MESSAGE_ERREUR, modele)}"

    return f"✅ {nom_categorie}.{nom_element} = {valeur_convertie} enregistré"

def rendre_champ_configuration(nom_categorie, nom_element, descripteur):
    """
    Élément de configuration rendu avec dcc.Input :
    - modifiable    : champ actif, required, pattern selon le format
    - non-modifiable : même composant avec readOnly=True
    - longueur du composant : basée sur minLength et la longueur de la valeur
    """
    valeur = descripteur.get("valeur")
    unite = descripteur.get("unite", "")
    format_configuration = descripteur.get("format")
    info = descripteur.get("info", "")
    modifiable = descripteur.get("modifiable", False)

    id_element = {"type": "cfg-valeur", "categorie": nom_categorie, "element": nom_element}
    texte = str(valeur)                          # Valeur brute, jamais reformatée

    # --- Type : le format prime (pattern HTML5 actif uniquement en champ texte) ---
    type_entree = "text" if format_configuration else descripteur.get("type", "text")

    # --- Longueur du composant ---
    # minLength = longueur minimale de saisie, calée sur la valeur reçue
    longueur_minimale = max(len(texte), 1)
    # Largeur visuelle (en "ch") : au moins la longueur de la valeur / minLength, plancher 8
    longueur_affichage = max(len(texte), longueur_minimale, 8)

    champ = html.Div([
        dcc.Input(
            id=id_element,
            type=type_entree,
            value=texte,
            required=True,                                        # <-- Saisie obligatoire
            readOnly=not modifiable,                              # <-- Lecture seule
            minLength=longueur_minimale,                          # <-- Longueur minimale
            pattern=format_configuration if modifiable and format_configuration
                    and type_entree == "text" else None,
            debounce=True if modifiable else False,               # Propagation à la validation
            style={
                "border": "none", "outline": "none",
                "backgroundColor": "transparent" if modifiable else "#F5F5F5",
                "textAlign": "left",
                "fontSize": "16px",
                "fontWeight": "normal" if modifiable else "bold",
                "width": f"{longueur_affichage}ch"                # <-- Tous les caractères visibles
            }
        ),
        html.Span(unite, style={
            "fontSize": "14px", "color": "#7F8C8D", "marginLeft": "4px",
            "whiteSpace": "nowrap"
        }) if unite else None,
    ], style={
        "display": "flex", "alignItems": "baseline", "justifyContent": "flex-start",
        "border": f"1px solid {COULEURS['grille']}",
        "borderRadius": "4px", "padding": "4px 8px",
        "backgroundColor": "white", "width": "fit-content"
    })

    return html.Div([
        html.Div([
            html.Span(nom_element, style={"fontSize": "14px", "color": COULEURS["texte"]}),
            html.Abbr("ℹ️", title=info, style={"cursor": "help", "fontSize": "12px",
                                                "marginLeft": "4px", "textDecoration": "none"})
            if info else None,
        ]),
        champ,
        html.Div("" if modifiable else "lecture seule",
                 style={"fontSize": "10px", "fontStyle": "italic",
                        "color": "#7F8C8D", "textAlign": "left"}),
    ], style={
        "backgroundColor": "white",
        "border": f"1px solid {COULEURS['grille']}",
        "borderRadius": "8px",
        "padding": "10px", "margin": "5px", "width": "fit-content",
        "fontFamily": "Segoe UI, sans-serif"
    })

    return html.Div([
        html.Div([
            html.Span(nom_element, style={"fontSize": "14px", "color": COULEURS["texte"]}),
            html.Abbr("ℹ️", title=info, style={"cursor": "help", "fontSize": "12px",
                                                "marginLeft": "4px", "textDecoration": "none"})
            if info else None,
        ]),
        champ,
        html.Div("" if modifiable else "lecture seule",
                 style={"fontSize": "10px", "fontStyle": "italic",
                        "color": "#7F8C8D", "textAlign": "left"}),
    ], style={
        "backgroundColor": "white",
        "border": f"1px solid {COULEURS['grille']}",
        "borderRadius": "8px",
        "padding": "10px", "margin": "5px", "width": "fit-content",
        "fontFamily": "Segoe UI, sans-serif"
    })

    return html.Div([
        html.Div([
            html.Span(nom_element, style={"fontSize": "14px", "color": COULEURS["texte"]}),
            html.Abbr("ℹ️", title=info, style={"cursor": "help", "fontSize": "12px",
                                                "marginLeft": "4px", "textDecoration": "none"})
            if info else None,
        ]),
        champ,
        html.Div("" if modifiable else "lecture seule",
                 style={"fontSize": "10px", "fontStyle": "italic",
                        "color": "#7F8C8D", "textAlign": "left"}),
    ], style={
        "backgroundColor": "white",
        "border": f"1px solid {COULEURS['grille']}",
        "borderRadius": "8px",
        "padding": "10px", "margin": "5px", "width": "fit-content",
        "fontFamily": "Segoe UI, sans-serif"
    })

    return html.Div([
        html.Div([
            html.Span(nom_element, style={"fontSize": "14px", "color": COULEURS["texte"]}),
            html.Abbr("ℹ️", title=info, style={"cursor": "help", "fontSize": "12px",
                                                "marginLeft": "4px", "textDecoration": "none"})
            if info else None,
        ]),
        champ,
        html.Div("" if modifiable else "lecture seule",
                 style={"fontSize": "10px", "fontStyle": "italic",
                        "color": "#7F8C8D", "textAlign": "left"}),
    ], style={
        "backgroundColor": "white",
        "border": f"1px solid {COULEURS['grille']}",
        "borderRadius": "8px",
        "padding": "10px", "margin": "5px", "width": "fit-content",
        "fontFamily": "Segoe UI, sans-serif"
    })

def construire_page_configuration(donnees):
    """
    Niveau 1 : catégories, chaque groupe est ENCADRÉ et porte le NOM de sa catégorie
    Niveau 2 : éléments de configuration affichés horizontalement dans le cadre
    """
    if not donnees:
        return html.Div("Aucune donnée de configuration disponible",
                         style={"textAlign": "center", "marginTop": "50px",
                                "fontSize": "16px", "fontFamily": "Segoe UI, sans-serif"})

    sections = []
    for nom_categorie, elements in donnees.items():

        cartes = [rendre_champ_configuration(nom_categorie, nom_element, descripteur)
                  for nom_element, descripteur in elements.items()]

        sections.append(
            html.Div([
                # --- Titre de la catégorie, À L'INTÉRIEUR du cadre ---
                html.H4(nom_categorie, style={
                    "margin": "0 0 8px 0",
                    "padding": "4px 8px",
                    "fontSize": "16px", "fontWeight": "bold",
                    "color": COULEURS["texte"],
                    "fontFamily": "Segoe UI, sans-serif"
                }),
                # --- Éléments de la catégorie (en ligne, avec retour à la ligne) ---
                html.Div(cartes, style={
                    "display": "flex", "flexDirection": "row",
                    "flexWrap": "wrap",
                    "padding": "5px"
                }),
            ], style={
                "border": f"1px solid {COULEURS['grille']}",
                "borderRadius": "8px",
                "backgroundColor": COULEURS["grille"],   # <-- Fond = couleur de la grille
                "margin": "10px 5px",
                "padding": "10px"
            })
        )

    return html.Div(sections)
