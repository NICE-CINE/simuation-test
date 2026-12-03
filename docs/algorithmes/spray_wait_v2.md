# `spray_wait_v2` — Spray and Wait a liens utiles

Fichier : `src/festival_ble_sim/routing/spray_wait_v2.py`
Spec : `docs/algorithmes/specs/SPRAY-WAIT-V2.md`

## Principe

`spray_wait` (`L` jetons, `--spray-initial-copies`, defaut 8, partage
binaire puis phase *wait*), plus une regle sur les connexions
(`useful_links_only`, active par defaut) : un porteur dont **toutes** les
copies attendent (1 jeton chacune) ne compose plus que vers les voisins qui
sont la destination d'un de ses messages. Ces liens-la etaient 92 % des
ouvertures de la v1 et ne transportaient rien (`decide` renvoie `IGNORE`),
tout en prenant des places de connexion chez le porteur comme chez ses
voisins, destinations comprises. Tant qu'une copie a plus d'un jeton, le
choix des liens est celui de la classe de base (destinations d'abord, puis
les plus proches). `useful_links_only=False` redonne exactement
`spray_wait`.

## Diagramme

Choix des liens du porteur a chaque tick, puis decision par message :

```mermaid
flowchart TD
    T["Tick : voisins a portee avec une place libre"] --> U{"Une copie du porteur a plus d'un jeton ?"}
    U -- oui --> B["Liens de base : destinations d'abord, puis les plus proches"]
    U -- "non : tout attend" --> D["Seuls les voisins destinataires restent candidats"]
    D --> V{"Liste vide ?"}
    V -- oui --> N["Aucun lien ouvert ce tick"]
    V -- non --> B
    B --> C["Contact entre porteur et voisin"]
    C --> E{"Voisin = destination ?"}
    E -- oui --> L["Livraison (moteur)"]
    E -- non --> H{"Voisin a deja le message ?"}
    H -- oui --> I["IGNORE"]
    H -- non --> J{"Jetons restants > 1 ?"}
    J -- "non : phase wait" --> I
    J -- "oui : phase spray" --> F["FORWARD, partage n/2 + n - n/2"]
```

## Forces

- Livraison 95,9 % contre 91,4 % pour la v1 au scenario de reglage
  (+4,56 points, positif sur chaque graine), latence moyenne 307 s contre
  433 s, 37 % livres en 2 min au plus contre 22 %.
- Energie algo divisee par 3,9 (11,2 contre 43,2 mAh/tel.) : les liens
  inutiles, et leur mise en connexion de 12 s, disparaissent.
- Rien de nouveau a facturer, aucun etat : le filtre ne lit que le buffer
  du porteur et l'identifiant des voisins, vu dans leurs annonces.

## Faiblesses

- Reste aveugle : les copies vont au premier venu pendant le spray, puis
  attendent la destination.
- Aucune purge apres livraison : les copies livrees restent en buffer et
  rappellent encore la destination (les acks n'ont pas passe l'ablation).
- `L` fixe, independant de la densite.
- N'exploite pas les bornes.
- **Le gain depend de la decouverte parfaite du simulateur.** Un porteur en
  attente ne compose que vers ses destinations *visibles* : le moteur donne a
  chaque telephone, a chaque seconde, tous ses voisins a portee, et le
  destinataire y est reconnu sans delai ni cout (limite n° 2 de
  `docs/revue/2026-11-12-realisme.md`). Un vrai telephone decouvre ses voisins
  avec retard et en rate : les +4,6 points de livraison mesures sont une borne
  haute, a confirmer avec un modele de decouverte (scan BLE intermittent,
  annonces perdues). Les regles anti-oracle de `CLAUDE.md` autorisent cette
  lecture des voisins, d'ou l'absence de signalement en relecture.

## References

Origine : Spray and Wait de la litterature ; la regle sur les liens est
propre au projet (diagnostic de `docs/superpowers/specs/2026-11-30-spray_wait-v2-design.md`).

- T. Spyropoulos, K. Psounis, C. S. Raghavendra, *Spray and Wait: An Efficient Routing Scheme for Intermittently Connected Mobile Networks*, ACM SIGCOMM WDTN, p. 252-259, 2005. — article d'origine : phases spray et wait, division binaire des jetons.
- `useful_links_only` — propre au projet : revue de realisme (`docs/revue/2026-11-12-realisme.md`, §3.3 et §7) et run de diagnostic de la spec de design (§2.3).
