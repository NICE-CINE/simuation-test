# `gossip_a_v3` et `gossip_a_v3_eco` — GOSSIP-A v3

Fichier : `src/festival_ble_sim/routing/gossip_a_v3.py`
Spec : `docs/algorithmes/specs/GOSSIP-A-V3.md`

## Principe

`gossip_a_v2` / `gossip_a_v2_eco` (`docs/algorithmes/gossip_a_v2.md`) plus deux idees pour livrer plus de messages en 2 min au plus, chacune un parametre du constructeur ; a leur valeur eteinte (`link_band=None`, facteurs a 1,0) les deux classes redonnent la v2 correspondante exactement.

- **Liens longs** (`link_band`) : `select_links` classe les voisins non destinataires par `band_ranked` (`routing/base.py`) : ceux dont la part de portee, estimee au RSSI bruite, tombe dans la bande passent en premier, du plus loin au plus proche. v3 : `(0.4, 0.4)` ; eco v3 : `(0.3, 0.3)`. La bande est une bande de MARGE RSSI : « x % de la portée » n'est exact qu'en plein air ; en foule la perte de corps croît avec la distance, donc la bande 0,4 vise environ 0,56 de la portée réelle (chiffre de la relecture, supposé).
- **Copies jeunes poussees** (`young_age_s`, `young_factor`, `old_age_s`, `old_factor`) : la probabilite de relais est multipliee par 4 pour une copie de moins de 90 s, par 0,5 pour une de plus de 300 s (bornee a 1). Memes valeurs pour eco.

## Diagramme

```mermaid
flowchart TD
    T["Tick : voisins a portee, m places libres"] --> D["Destinataires de mes propres messages d'abord (places reservees v2)"]
    T --> O["Autres voisins : destinataires de copies relayees, puis band_ranked"]
    O --> E{"link_choice"}
    E -- nearest --> B["Rang de bande (au lieu de la distance)"]
    E -- least_recent --> L["Anciennete du dernier lien, puis rang de bande"]
    D --> U["Liens choisis"]
    B --> U
    L --> U
    P["decide : p v2 (H_MAX, K_FLOOD, K_SUP inchanges)"] --> A{"age de la copie"}
    A -- "< young_age_s" --> Y["p x young_factor"]
    A -- "> old_age_s" --> Z["p x old_factor"]
```

## Forces

- Les copies avancent de ~0,4 de portee par saut au lieu de 1,5 a 5 m : le TTL en sauts couvre une zone bien plus large (estimation de petits runs, non confirmee).
- Aucun octet nouveau, aucun oracle, aucun tirage en plus quand les idees sont eteintes (RNG de la bande propre a l'idee).

## Faiblesses

- Liens plus longs : marge de signal plus faible (renvois plus frequents) et sorties de portee plus probables, donc plus d'ouvertures (energie, surtout eco).
- Les copies vieilles sont moins relayees : risque sur les messages lents ; garde-fou livraison >= v2 - 0,2 pt a verifier en campagne.

## References

- Liens longs : bande de relais de `band_fanout` (propre au projet), classement RSSI de `routing/base.py` ; non issu de GOSSIP-A.
- Copies jeunes : propre au projet (inclinaison de la probabilite de GOSSIP-A par l'age `created_at`, champ en clair du bundle, GOSSIP-A.md §3.1).
