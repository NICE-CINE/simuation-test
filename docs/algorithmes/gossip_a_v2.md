# `gossip_a_v2` et `gossip_a_v2_eco` — GOSSIP-A v2

Fichier : `src/festival_ble_sim/routing/gossip_a_v2.py`
Spec : `docs/algorithmes/specs/GOSSIP-A-V2.md`

## Principe

`gossip_a` (`docs/algorithmes/gossip_a.md`) plus deux regles sur le choix
des liens, chacune un parametre du constructeur ; a leurs valeurs v1
(`reserved_dst_slots=0`, `link_choice="nearest"`) les deux classes
redonnent `gossip_a` exactement. Deux versions, au choix de l'utilisateur
(2 dec. 2026) :

- **`gossip_a_v2`** (orientee latence) : `reserved_dst_slots=1`,
  `link_choice="nearest"`. Un telephone qui tient deja
  `max_concurrent_links - 1` liens (5 sur 6) n'appelle plus que les
  destinataires de ses propres messages (B4).
- **`gossip_a_v2_eco`** (orientee energie, sous-classe) :
  `reserved_dst_slots=3`, `link_choice="least_recent"`. Plafond de 3 liens
  appeles (B4), et les places restantes vont d'abord aux pairs dont le
  dernier lien a ete ouvert il y a plus de `link_memory_s` (600 s) ou
  jamais (B1), la distance departageant.

## Diagramme

Choix des liens du porteur a chaque tick (`select_links`), `r` =
`reserved_dst_slots` :

```mermaid
flowchart TD
    T["Tick : voisins a portee, m places libres"] --> D["Destinataires de mes propres messages, les plus proches d'abord"]
    T --> O["Autres voisins"]
    O --> R["Destinataires de copies relayees d'abord (heritage v1)"]
    R --> S{"link_choice"}
    S -- nearest --> N["Tri par distance"]
    S -- least_recent --> L["Tri par anciennete du dernier lien, puis distance"]
    N --> C["Garder au plus m - r autres voisins"]
    L --> C
    D --> U["Liens = destinataires + autres, au plus m"]
    C --> U
```

## Forces

Scenario de reglage, graines 1 a 4, contre la v1 (archive
`archives/2026-12-02_20-26-50_sweep_gossip_a_v2.csv`) :

- `gossip_a_v2` : livres en 2 min au plus 54,8 % contre 49,2 % (+5,57
  points, positif sur chaque graine : +5,16 / +3,86 / +7,22 / +6,05),
  latence moyenne 130 s contre 143 s, p95 325 s contre 347 s, energie
  algo x0,92, overhead x0,84, livraison 99,68 % contre 99,58 %. Passe le
  critere L.
- `gossip_a_v2_eco` : energie algo 25,1 mAh/tel. contre 39,5 (x0,64, sur
  chaque graine), energie de connexion x0,63, overhead x0,73, livraison
  inchangee (99,58 %). Passe le critere E, sans alerte de latence : la part
  en 2 min au plus bouge de -0,24 point (49,0 % contre 49,2 %), le p95 de
  x1,04.
- Rien de nouveau a facturer : le choix des liens ne lit que le buffer du
  porteur, les identifiants des voisins et ses propres ouvertures de lien.

## Faiblesses

- **Le gain depend de la decouverte parfaite du simulateur.** Une place
  reservee ou un plafond ne servent que si le destinataire est reconnu
  parmi les voisins : le moteur donne a chaque telephone, a chaque seconde,
  tous ses voisins a portee, sans delai ni cout (limite n° 2 de
  `docs/revue/2026-11-12-realisme.md`). Un vrai telephone decouvre ses
  voisins avec retard et en rate : les gains en latence sont une borne
  haute.
- **Adressage anonyme.** Dans GOSSIP-A un relais ne voit qu'une etiquette
  HMAC, pas le destinataire. B4 ne reserve des places que pour les messages
  propres de la source. Pour une copie relayee, la `select_links` de base
  (heritee de la v1) reconnait quand meme sa destination et la passe en
  tete, dans les places plafonnees : limite heritee de la v1, que B4
  n'etend pas.
- **B1 a echoue de justesse au test de retrait**, et n'est gardee que dans
  `gossip_a_v2_eco`, par decision de l'utilisateur. Dans l'ensemble B4=3 :
  +2,37 points en 2 min contre B4=3 seule, mais -0,12 sur la graine 4,
  overhead x1,22 (garde-fou a x1,20). Dans l'ensemble B4=1 : +0,60 point
  seulement.
- B1 date un lien des que `select_links` l'appelle, avant ses 12 s de mise
  en connexion : un pair sorti de portee pendant ce temps passe quand meme
  en fin de liste pour `link_memory_s` (600 s). Gardee telle quelle, car
  c'est la version mesuree.
- Plafond souple : les appels entrants remplissent encore les places. Sans
  plafond de liens (`ble.max_concurrent_links=None`), la reserve ne
  s'applique pas.
- Energie de connexion sur des couts estimes (`docs/energie/consommation.md`).
- `gossip_a_v2_eco` : les 3 places reservees ralentissent la propagation
  (part en 2 min inchangee, pas amelioree) ; le gain est d'energie.

## Validation

Archive : `archives/2026-12-02_22-56-29_comparaison_small.csv` (+ `.json`, commit `4e88ec4`, `dirty: False`). Scenario de **reglage** (adoption 0,25), **graine 42 seule**, n = 1. Chiffres recalcules depuis le CSV ; ecarts contre la v1 entre parenthèses.

| Variante | Livraison | <= 2 min | <= 10 min | Latence / p95 | Overhead | Energie algo (mAh) | Verdict |
|---|---|---|---|---|---|---|---|
| v1 (`gossip_a`) | 99,57 % | 53,7 % | 99,4 % | 134 s / 333 s | x1,00 | 39,83 | - |
| `gossip_a_v2` | 99,57 % (+0) | 58,2 % (+4,44) | 99,3 % (-0,12) | 125 s / 329 s | x0,81 | 36,49 (x0,92) | PASS L |
| `gossip_a_v2_eco` | 99,51 % (-0,06) | 52,7 % (-1,05) | 99,1 % (-0,37) | 140 s / 355 s (p95 x1,06) | x0,72 | 25,26 (x0,63) | PASS E |

Le sens est confirme pour les deux versions (L pour `gossip_a_v2`, E pour `gossip_a_v2_eco`), garde-fous tenus, sans alerte de latence. Limite : une seule graine, sans marge graine par graine ; le scénario de validation de la mission (adoption 0,5, graines 42 1 2 3) n'est pas fait (plus de 10 h par run pour `gossip_a`).

## References

Origine : `gossip_a` (`docs/algorithmes/gossip_a.md`).

- Reservation de places de lien (B4) : propre au projet (`BleConfig.max_concurrent_links`), meme levier que `spray_wait_v2` (`useful_links_only`).
- Choix par anciennete du dernier lien (B1) : terme « nouveaute » du §6.1 de `docs/algorithmes/specs/GOSSIP-A.md` ; A. Demers et al., *Epidemic Algorithms for Replicated Database Maintenance*, PODC 1987 ; R. Karp, C. Schindelhauer, S. Shenker, B. Vöcking, *Randomized Rumor Spreading*, FOCS 2000.
- Design et ablation : `docs/superpowers/specs/2026-11-30-gossip_a-v2-design.md`.
