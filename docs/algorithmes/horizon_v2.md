# `horizon_v2` — horizon + liens utiles seulement

Fichier : `src/festival_ble_sim/routing/horizon_v2.py`
Spec : `docs/algorithmes/specs/HORIZON-V2.md`

## Principe

Sous-classe de `horizon` (champ de distances, tirage, reserve de sauts :
inchanges) avec une seule regle de plus, retenue par l'ablation :

1. **Liens utiles seulement** (`useful_links_only`, `True` par defaut) : un
   porteur dont **aucune** copie ne peut plus se repandre (un jeton ou
   moins, ou dans la reserve de sauts `hops >= ttl_hops - horizon_hops`, et
   pas de prochain saut de tirage) ne compose plus que vers les
   destinations de ses copies et leurs prochains sauts de tirage. Les liens ecartes ne
   sont pas tous inutiles : une copie a un jeton pourrait encore passer a un
   voisin qui a vu la destination (`met_dst`), a un voisin plus frais
   (focus) ou a une borne, mais on ne sait pas avant la connexion qui est
   ce voisin (sa table n'est lue, et facturee, qu'une fois connecte) :
   filtrer dessus serait un oracle. La regle abandonne donc aussi ces
   liens composes a l'aveugle, et gagne quand meme (voir Forces). Les bornes
   ne sont pas filtrees (pas de batterie a economiser). Des qu'une
   copie peut se repandre, le choix des liens est celui de `horizon`.
   `useful_links_only=False` redonne exactement `horizon`. C'est l'idee de
   `spray_wait_v2`, transposee.

Deux autres idees (periode d'annonce adaptee a la densite, troncature
equitable du vecteur) ont ete testees puis retirees du code : chacune seule
faisait perdre 4 points de livraison en 2 min et cassait le garde-fou de
livraison.

## Diagramme

```mermaid
flowchart TD
    T["Tick : voisins a portee avec une place libre"] --> U{"Une copie peut se repandre ?<br/>(plus d'un jeton, hors reserve de sauts, pas de prochain saut de tirage)"}
    U -- oui --> B["Liens de horizon : prochains sauts d'abord, puis les plus proches"]
    U -- "non : tout attend" --> D["Candidats : destinations et prochains sauts de tirage seulement"]
    D --> B
    B --> C["Contact porteur-voisin : decision de horizon (tirage, reserve de sauts, fresh_spray)"]
```

## Forces

Scenario de reglage (4 000 festivaliers dont 1 000 avec l'appli, graines
1 a 4, apparie par graine contre `horizon`) :

- Part livree en 2 min au plus : 45,43 % contre 30,52 %, soit +14,92 points
  (+11,84 / +17,27 / +13,69 / +16,87 sur les graines 1 a 4) ; en 10 min au
  plus : 98,76 % contre 97,44 %.
- Latence moyenne 149 s contre 198 s, p95 324 s contre 442 s.
- Energie algo 31,24 contre 43,01 mAh par telephone (x0,73), dont
  connexions 27,45 contre 39,06 (x0,70) : moins de liens ouverts, donc
  moins de mises en connexion de 12 s et de places occupees.
- Livraison 99,33 % contre 99,19 % (+0,14 point), overhead 154,1 contre
  184,7 (x0,83).
- Temps de calcul d'un run : 89 min contre 100 (`wall_s`).
- Rien a facturer de plus : le filtre ne lit que le buffer du porteur, les
  identifiants des voisins et les vecteurs deja recus.

## Faiblesses

- **Le gain depend de la decouverte parfaite du simulateur.** Un porteur en
  attente ne compose que vers ses destinations *visibles* : le moteur donne a
  chaque telephone, a chaque seconde, tous ses voisins a portee, et le
  destinataire y est reconnu sans delai ni cout (limite n° 2 de
  `docs/revue/2026-11-12-realisme.md`). Un vrai telephone decouvre ses
  voisins avec retard et en rate : les gains de latence et d'energie mesures
  sont une borne haute. Les regles anti-oracle de `CLAUDE.md` autorisent
  cette lecture des voisins.
- Energie de connexion estimee, pas mesuree (`docs/energie/consommation.md`) :
  elle fait 27,45 des 31,24 mAh restants et porte tout le gain d'energie.
- Un porteur en attente ne compose plus vers un voisin qui a vu le
  destinataire (replique `met_dst`) ni vers un voisin plus frais : ces
  transferts n'ont plus lieu que sur les liens ouverts par les autres. Le
  garde-fou de livraison tient (+0,14 point). Les balises sont exclues du
  filtre, mais le scenario n'en a pas : non mesure avec balises.
- Purge par acks plus lente : moins de connexions, donc des acks qui
  circulent moins vite (evictions : voir la spec).
- Herite de `horizon` : cout des annonces, reserve de sauts qui bride le
  spray, `_next_hop` qui departage a distance egale avec `node.position`
  (un RSSI sans bruit, oracle de la v1).

## Validation

Validée (adoption 0,5, graines 42 1 2 3, contre `horizon` v1) : part livrée
en 2 min +10,16 points (23,11 % → 33,27 %), livraison +0,48 point, latence
moyenne −53 s, overhead ×0,89, énergie algo ×0,87. Archive
`archives/2026-12-02_23-50-32_comparaison_small.csv`, chiffres dans la spec.

## References

Origine : sous-classe de `horizon` (voir ses references) ; la regle sur les
liens est reprise de `spray_wait_v2`, propre au projet.

- `useful_links_only` — `docs/algorithmes/specs/SPRAY-WAIT-V2.md` ; phase d'attente de T. Spyropoulos, K. Psounis, C. S. Raghavendra, *Spray and Wait: An Efficient Routing Scheme for Intermittently Connected Mobile Networks*, ACM SIGCOMM WDTN, p. 252-259, 2005 ; diagnostic dans `docs/superpowers/specs/2026-11-30-horizon-v2-design.md` (§3, H6).
