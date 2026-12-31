import dash
from dash import (
    Dash, dcc, callback, html, ctx, no_update
)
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
    message_erreur_saisie,
    valider_valeur_configuree,
    envoyer_configuration_valeur
)

PREFIXE_MESSAGE_ERREUR = AFFICHAGE.get("prefixe_message_erreur", "Saisie invalide")

@callback(
    Output("conteneur-configuration", "children")  # même clé de config (10 s)
)
def mettre_a_jour_configuration():
    donnees = obtenir_configuration_toutes()
    return construire_page_configuration(donnees)

@callback(
    Output({"type": "cfg-valeur", "categorie": ALL, "element": ALL}, "style"),
    Input({"type": "cfg-valeur", "categorie": ALL, "element": ALL}, "n_submit"),
    State({"type": "cfg-valeur", "categorie": ALL, "element": ALL}, "value"),
    State({"type": "cfg-valeur", "categorie": ALL, "element": ALL}, "style"),
    prevent_initial_call=True
)
def transmettre_modification(n_submits, valeurs, styles):
    """
    Transmet immédiatement la valeur d'un élément de configuration
    dès la validation de sa saisie (sortie de champ ou touche Entrée).
    La valeur saisie est retrouvée à partir des paramètres du callback :
    l'ordre des champs (pattern matching) correspond à l'ordre des clés
    reconstruites depuis /configuration/toutes.
    """

    # 1. Champ déclencheur : identité (categorie, element) + propriété déclenchée
    identite = ctx.triggered_id
    if not isinstance(identite, dict) or identite.get("type") != "cfg-valeur":
        return [dash.no_update] * len(styles)

    nom_categorie = identite["categorie"]
    nom_element = identite["element"]

    # 2. Clés des champs dans l'ordre du pattern matching :
    #    même construction que la page -> même ordre que les listes de paramètres
    # donnees_initiales = obtenir_configuration_toutes()
    # cles_elements = [
    #     (nom_cat, nom_el)
    #     for nom_cat, elements in donnees_initiales.items()
    #     for nom_el in elements
    # ]
    #
    # try:
    #     index = cles_elements.index((nom_categorie, nom_element))
    # except ValueError:
    #     return f"❌ {message_erreur_saisie(PREFIXE_MESSAGE_ERREUR, nom_element)} (élément introuvable)"

    # 3. Recherche de la valeur saisie A PARTIR DES PARAMÈTRES :
    #    valeurs[i] = valeur du champ i (State ALL, même ordre que cles_elements)
    # valeur_saisie = valeurs[index] if index < len(valeurs) else None
    for i, n_submit in enumerate(n_submits):
        if n_submit:
            break
    # if not n_submit:
    #     for i, n_blur in enumerate(n_blurs):
    #         if n_blur:
    #             break
    valeur = None
    style = None
    if n_submit:
        valeur = valeurs[i]
        style = styles[i]
    else:
        return [no_update] * len(styles)

    # 4. Descripteur de référence
    # descripteur = donnees_initiales[nom_categorie][nom_element]

    # 5. Les éléments non modifiables (readOnly) ne sont jamais transmis
    # if not descripteur.get("modifiable", False):
    #     return ""

    # format_configuration = descripteur.get("format")

    # 6. Saisie obligatoire : champ vide -> signalé, rien n'est transmis
    # if valeur_saisie is None or str(valeur_saisie).strip() == "":
    #     return f"❌ {message_erreur_saisie(PREFIXE_MESSAGE_ERREUR, modele)} (saisie obligatoire)"

    # 7. Validation par le FORMAT de l'élément
    # valide, valeur_convertie, _ = valider_valeur_configuree(valeur_saisie, format_configuration)
    # if not valide:
    #     return f"❌ {message_erreur_saisie(PREFIXE_MESSAGE_ERREUR, modele)}"

    # 8. Envoi uniquement si la valeur a réellement changé
    # valeur_reference = descripteur.get("valeur")
    # if isinstance(valeur_convertie, (int, float)) and isinstance(valeur_reference, (int, float)):
    #     non_modifie = abs(valeur_convertie - float(valeur_reference)) < 1e-9
    # else:
    #     non_modifie = str(valeur_convertie) == str(valeur_reference)
    # if non_modifie:
    #     return ""

    # 9. Transmission individuelle
    try:
        etat, message = envoyer_configuration_valeur(nom_categorie, nom_element, valeur)
    except Exception as e:
        return [no_update] * len(styles)

    if etat:
        style["color"] = COULEURS["valeur_valide"]
    else:
        style["color"] = COULEURS["valeur_invalide"]

    return styles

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
    modele = f'{PREFIXE_MESSAGE_ERREUR} {descripteur.get("modele", "")}'
    info = descripteur.get("info", "")
    modifiable = descripteur.get("modifiable", False)

    id_element = {"type": "cfg-valeur", "categorie": nom_categorie, "element": nom_element}
    texte = str(valeur)                          # Valeur brute, jamais reformatée

    # --- Type : le format prime (pattern HTML5 actif uniquement en champ texte) ---
    type_valeur = descripteur.get("type", "text")
    type_entree = "text" if format_configuration else type_valeur

    # Largeur visuelle (en "ch") : au moins la longueur de la valeur / minLength, plancher 8
    longueur_affichage = max(len(texte), 8)

    champ = html.Div([
        dcc.Input(
            id=id_element,
            type=type_entree,
            value=texte,
            inputMode="numeric" if type_valeur == "number" else "verbatim",
            required=True,                                        # <-- Saisie obligatoire
            readOnly=not modifiable,                              # <-- Lecture seule
            pattern=format_configuration if modifiable and format_configuration
                    and type_entree == "text" else None,
            debounce=True if modifiable else False,               # Propagation à la validation
            style={
                "border": "none", "outline": "none",
                "backgroundColor": "transparent" if modifiable else "#F5F5F5",
                "textAlign": "right" if type_entree == "number" else "left",
                "fontSize": "16px",
                "fontWeight": "normal" if modifiable else "bold",
                "width": f"{longueur_affichage}ch",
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
        html.Div(modele if modifiable else "lecture seule",
                 style={"fontSize": "12px", "fontStyle": "italic",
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
