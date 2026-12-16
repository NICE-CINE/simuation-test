# `spray_wait_v3` — Spray and Wait v2, copies portees plus loin

Fichier : `src/festival_ble_sim/routing/spray_wait_v3.py`
Spec : `docs/algorithmes/specs/SPRAY-WAIT-V3.md`

## Principe

`spray_wait_v2` (spray binaire, liens utiles seulement en attente) plus quatre
idees, chacune un argument de constructeur dont la valeur eteinte redonne la v2
au rapport pres. Le diagnostic (estimation, petit run) : la plupart des
messages manques a 2 min le sont parce qu'aucune copie n'est a portee de la
destination, les copies restant collees a la source.

- `spray_band=(0.3, 0.3)` : en spray, les voisins sont classes avec
  `band_ranked` (cible : 30 % de la portee estimee au RSSI bruite). La bande est une bande de MARGE RSSI : « x % de la portée » n'est exact qu'en plein air ; en foule la perte de corps croît avec la distance, donc la bande 0,4 vise environ 0,56 de la portée réelle (chiffre de la relecture, supposé).
- `needed_dials_spare=1` : en spray, au plus `sum(ceil(log2 jetons)) + 1`
  voisins non destinataires (liens deja tenus deduits), sans ceux dont le
  porteur sait qu'ils ont la copie.
- `skip_friends=True` : aucun jeton aux amis du porteur (sauf destinataire).
- `mover_first_s=0.0` (eteint) : pendant ses N premieres secondes, une copie ne
  donne de jetons qu'aux contacts en mouvement (30.0 a tester).

## Diagramme

```mermaid
flowchart TD
    T["select_links du porteur"] --> U{"Une copie a plus d'un jeton ?"}
    U -- non --> V2["Regle v2 : seulement les destinataires"]
    U -- oui --> F["Retirer amis non destinataires et voisins connus pour avoir la copie"]
    F --> R["Classer : destinations, puis bande de portee (RSSI bruite)"]
    R --> C["Plafond : sum(ceil(log2 jetons)) + spare - liens tenus (destinations hors plafond)"]
    C --> D["decide : ami ? IGNORE. Copie jeune et contact immobile ? IGNORE. Sinon partage binaire"]
```

## Forces

- Aucune copie en plus, aucune transmission en plus : le delai se gagne sur la
  dispersion des copies, pas sur le nombre.
- `needed_dials_spare` doit baisser l'energie (ouvertures de spray inutiles,
  ~21 % de l'energie algo selon le diagnostic) et finance les autres idees.
- Aucun oracle : amis et memoire propre du telephone, RSSI des annonces,
  bit de mouvement facture par `connection_table_bytes`.

## Faiblesses

- Gains attendus tous estimes sur un petit run, non confirmes.
- La bande monte l'overhead (perte de signal faible plus loin) : risque de
  depasser x1,10.
- `mover_first_s` retarde le spray de 30 s dans une zone ou personne ne bouge.
- Un ami « exterieur » est aussi exclu du spray.

## References

Idees propres au projet (diagnostic de latence du 14 dec. 2026) ; Spray and
Wait : Spyropoulos, Psounis, Raghavendra, SIGCOMM WDTN 2005. `needed_dials_spare`
reprend le decompte de `dial_link_cap` de `tide_v2` ; `spray_band` s'appuie sur
`band_ranked` (`band_fanout` pour la bande de portee).
