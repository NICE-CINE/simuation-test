# `tide_v2` — TIDE v2

Fichier : `src/festival_ble_sim/routing/tide_v2.py`
Spec : `docs/algorithmes/specs/TIDE-V2.md`

## Principe

`tide` (voir `docs/algorithmes/tide.md`), plus trois regles retenues par
l'ablation du critere latence ou energie (`docs/superpowers/specs/2026-11-30-tide-v2-design.md`, §4.2) :
- **porteurs passifs** (`passive_dst_links_only`, `True`) : un porteur dont
  toutes les copies ont 0 jeton (copie d'ilot, fantome de la source hors
  reinjection due) ne compose plus que vers les voisins qui sont la
  destination d'un de ses messages. Les liens ecartes ne sont pas tous
  inutiles : une copie a 0 jeton peut encore passer a un contact qui voit
  la destination (regle d'ilot de `tide`, appliquee avant le compte de
  jetons), mais savoir avant la connexion qu'un voisin la voit est la vue a
  2 sauts (oracle herite de la v1) : filtrer dessus l'etendrait. La regle
  abandonne donc aussi des liens composes a l'aveugle qui auraient servi a
  l'ilot (il ne se fait plus que sur les liens que d'autres ouvrent), et
  gagne quand meme (voir Forces) ;
- **plafond de liens composes** (`dial_link_cap`, `3`) : un porteur qui tient
  deja 3 liens (`max_concurrent_links` moins les creneaux libres que le
  moteur lui passe) ne compose plus vers des non-destinataires ; les
  destinataires restent composes en premier ;
- **reinjection plus tot** (`reinjection_schedule_s`, `(60, 120, 600)` au lieu
  de `(180, 360, 1200)`) : deux paliers tombent avant 2 min.

`TideRouting`, `tide_g` et `tide_g2` ne changent pas d'une ligne ni d'un
defaut ; toutes les regles desactivees (et la reinjection a `(180, 360, 1200)`)
redonnent `tide` au rapport pres.

## Diagramme

Choix des liens du porteur a chaque tick, puis decision de `tide` par message :

```mermaid
flowchart TD
    T["Tick : voisins a portee avec une place libre"] --> P{"Toutes les copies du porteur ont 0 jeton, sans reinjection due ?"}
    P -- oui --> D["Porteur passif : seuls les voisins destinataires restent candidats"]
    P -- non --> B["Liens de base : destinations d'abord, puis les plus proches"]
    D --> B
    B --> H{"Porteur tient deja 3 liens ?"}
    H -- oui --> K["Seuls les destinataires sont composes"]
    H -- non --> C["Contact entre porteur et voisin"]
    K --> C
    C --> R{"Source, message sans ACK, palier de 60 / 120 / 600 s atteint ?"}
    R -- oui --> J["Reinjection de jetons, puis decision de tide"]
    R -- non --> J
    J --> Z["Decision de tide : livraison, ilot, spray, focus (voir tide.md)"]
```

## Forces

- Energie algo divisee par 2,06 au scenario de reglage (18,8 contre
  38,8 mAh/tel., baisse sur chaque graine) : l'essentiel vient des
  ouvertures de lien (98 % de l'energie algo), que H2 et H5 suppriment.
- Meme livraison (99,41 % contre 99,27 %, +0,14 point), part livree en
  2 min au plus de 54,7 % contre 53,2 % (+1,47 point), latence moyenne
  150 s contre 166 s, p95 445 s contre 525 s, overhead x0,78.
- Rien de nouveau a facturer, aucun etat : les regles ne lisent que le
  buffer du porteur, le nombre de creneaux libres et l'identifiant des
  voisins.

## Faiblesses

- **Le gain depend de la decouverte parfaite du simulateur.** Un porteur
  passif et un porteur au plafond ne composent que vers des destinataires
  *visibles* : le moteur donne a chaque telephone, a chaque seconde, tous ses
  voisins a portee, et le destinataire y est reconnu sans delai ni cout
  (limite n° 2 de `docs/revue/2026-11-12-realisme.md`). Un vrai telephone
  decouvre ses voisins avec retard et en rate : les gains mesurés sont des
  bornes hautes, a confirmer avec un modele de decouverte.
- **Energie de connexion estimee** (`docs/energie/consommation.md`) : H2 et H5
  n'agissent que sur elle (mise en connexion de 12 s, 3 mA par lien en plus
  du premier) ; leur gain en herite.
- Aucune idee ne vise la livraison, deja a 99,3 % : la part livree en
  2 min ne gagne que 1,5 point, et seule la reinjection plus tot la fait
  monter (seules, H2 la baisse de 2,5 points).
- Critere retenu sur l'energie (E) : le plafond n'apporte rien si les
  liens entrants remplissent deja les creneaux.
- Validation sur adoption 0,5, graines 42 1 2 3 : **validée**, CONFIRMÉE
  (archive `archives/2026-12-03_09-04-24_comparaison_small.csv`, baseline
  `archives/2026-11-30_17-59-16_comparaison_small.csv`). Moyennes ± IC 95 % :
  livraison 98,90 → 99,20 % ; ≤ 2 min 45,11 → 48,92 % (+3,82 points) ;
  ≤ 10 min 93,07 → 95,57 % ; latence moyenne 207 → 175 s ; overhead
  152,8 → 97,3 (×0,64) ; énergie algo 38,33 → 17,60 mAh (×0,459, baisse
  4/4 graines).

## References

Origine : `tide` ; les trois regles sont propres au projet (diagnostic et
ablation de `docs/superpowers/specs/2026-11-30-tide-v2-design.md`). Celles de
`tide.md`, plus :

- T. Spyropoulos, K. Psounis, C. S. Raghavendra, *Spray and Wait: An Efficient Routing Scheme for Intermittently Connected Mobile Networks*, ACM SIGCOMM WDTN, p. 252-259, 2005. — phase *wait* : une copie sans jeton ne va plus qu'a sa destination (`passive_dst_links_only`).
- `passive_dst_links_only` — meme famille que la regle `useful_links_only` de `spray_wait_v2` (`docs/algorithmes/spray_wait_v2.md`).
- `dial_link_cap` — propre au projet ; meme famille que le plafond de liens simultanes des piles BLE (`docs/radio/mesures.md`).
- `reinjection_schedule_s` — reinjection par la source de la spec TIDE (`docs/algorithmes/specs/TIDE.md` §2.5), paliers avances.
