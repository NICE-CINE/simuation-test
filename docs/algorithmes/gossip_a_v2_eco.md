# `gossip_a_v2_eco` — GOSSIP-A v2, version energie

Fichier : `src/festival_ble_sim/routing/gossip_a_v2.py` (`GossipAV2EcoRouting`)
Spec : `docs/algorithmes/specs/GOSSIP-A-V2.md`

Sous-classe de `gossip_a_v2` dont seuls les defauts changent :
`reserved_dst_slots=3` (au plus 3 liens appeles vers des non-destinataires)
et `link_choice="least_recent"` (les places restantes vont d'abord aux pairs
pas relies depuis 600 s). Au scenario de reglage : energie algo x0,64,
overhead x0,73, livraison et part en 2 min inchangees.

Principe, diagramme, forces, faiblesses et references : fiche commune
`docs/algorithmes/gossip_a_v2.md`.

## Validation

Graine 42 seule, scenario de reglage (adoption 0,25), chiffres du CSV de `archives/2026-12-02_22-56-29_comparaison_small.csv` : energie algo x0,63, overhead x0,72, livraison -0,06 point, <= 2 min -1,05 point, p95 x1,06, sans alerte de latence. Une seule graine : le sens est confirme, pas la marge.
