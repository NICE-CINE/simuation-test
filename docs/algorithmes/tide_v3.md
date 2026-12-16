# `tide_v3` — TIDE v3

Fichier : `src/festival_ble_sim/routing/tide_v3.py`
Spec : `docs/algorithmes/specs/TIDE-V3.md`

## Principe

`tide_v2` (voir `docs/algorithmes/tide_v2.md`), plus deux idees pour livrer
plus de messages en 2 min au plus. Le diagnostic montre que le retard est la
phase de recherche : les copies restent pres de la source, car `select_links`
relie les voisins les plus proches (souvent le meme groupe).

- **bande de spray** (`spray_band`, `(0.3, 0.45)`) : un porteur qui a une copie
  en phase spray (plus d'un jeton) classe ses voisins avec `band_ranked` :
  destinataires, puis voisins dont la part de portee estimee au RSSI bruite
  tombe dans la bande, du plus loin au plus proche, puis les autres. La bande est une bande de MARGE RSSI : « x % de la portée » n'est exact qu'en plein air ; en foule la perte de corps croît avec la distance, donc la bande 0,4 vise environ 0,56 de la portée réelle (chiffre de la relecture, supposé). Défaut ramené de (0.4, 0.7) à (0.3, 0.45) par décision de l'utilisateur le 15 déc. 2026, après la relecture : « le plus loin d'abord » dans 0,4–0,7 choisit des liens au bord de la portée (~2,8 dB de marge avec la radio de la CLI, pertes et renvois élevés, liens qui sortent de portée pendant les 12 s de mise en connexion ; calcul, non simulé). (0.4, 0.7) reste une variante à tester. Chaque
  saut eloigne la copie de la source ;
- **budget pour destinataire lointain** (`far_dst_factor` 1,5,
  `near_window_s` 300) : si la source n'a pas eu le destinataire a portee
  depuis 300 s selon sa propre memoire, le budget initial est multiplie par
  1,5 (plafonne a `l_max`).

Eteintes (`spray_band=None`, `far_dst_factor=1.0`), les deux idees redonnent
`tide_v2` au rapport pres.

## Diagramme

```mermaid
flowchart TD
    M["Creation du message par la source"] --> F{"Destinataire vu par la source depuis moins de 300 s ?"}
    F -- non --> L1["Budget initial x 1,5 (au plus l_max)"]
    F -- oui --> L0["Budget initial de tide"]
    L1 --> T["Tick : voisins a portee"]
    L0 --> T
    T --> S{"Une copie en phase spray (plus d'1 jeton) ?"}
    S -- oui --> B["Classement : destinataires, bande 0,3-0,45 du plus loin au plus proche, reste"]
    S -- non --> N["Classement de tide_v2 : destinataires, plus proches"]
    B --> C["Porteurs passifs puis plafond de 3 liens (tide_v2)"]
    N --> C
```

## Forces

- Aucun etat ni octet a facturer : la bande lit le RSSI des annonces et le
  buffer du porteur, le budget lit la memoire de rencontres de la source.
- Les copies de spray couvrent plus de surface pendant la recherche, la
  detection en ilot atteint plus tot le destinataire.
- Estimation de petits runs, non confirmee : +5,5 points en 2 min, overhead
  x0,94, energie algo x0,86 pour la bande (une graine, small).

## Faiblesses

- En foule dense la portee est courte (environ 15 m) : la bande y fait 6 a
  10 m et des liens peuvent casser pendant les 12 s de mise en place.
- Le budget en plus coute de l'overhead (+5 a +10 % attendu), au bord du
  garde-fou x1,10 ; seul il ajoute des copies pres de la source, a tester
  avec la bande.
- Decouverte parfaite des voisins du simulateur : gains en borne haute.

## References

Origine : `tide_v2`. Les deux idees sont propres au projet (diagnostic du
14 dec. 2026). La bande reprend celle de `band_fanout`
(`docs/algorithmes/band_fanout.md`) via `routing.base.band_ranked`.

- T. Spyropoulos et al., *Spray and Wait*, ACM SIGCOMM WDTN, 2005. — nombre de copies fixe a la creation.
