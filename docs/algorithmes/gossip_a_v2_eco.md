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
