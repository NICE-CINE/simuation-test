# Mesures radio et réglages du simulateur

> **Statut** : valeurs recalées le 16 oct. 2026 sur le banc radio de terrain
> de l'app Nice (Google Nearby Connections, `P2P_CLUSTER`). Chaque paramètre
> indique s'il est **mesuré**, **calculé** ou **estimé**. Depuis le 19 nov.
> 2026 (merge de la PR #51), les commandes simulent par défaut une portée qui dépend de la foule
> (§2, « Portée selon la densité ») ; les valeurs fixes de ce document
> restent celles de `SimulationConfig` et de `--no-body-loss`.
> Code : `BleConfig` et `RadioParams` (`src/festival_ble_sim/config.py`),
> modèle de propagation dans `radio.py`, pertes et débit dans `network.py`.
> L'énergie a sa propre page : `docs/energie/consommation.md`.

## 1. D'où viennent les chiffres

L'outil de mesure tourne dans l'app (dépôt de l'app,
`app/android/app/src/main/kotlin/com/nice/app/bench/`). Les données brutes
(CSV et `NOTES.md` de chaque passe) sont dans le dépôt de l'app, sous
`bench-data/2026-10-16-champ-libre/` et `bench-data/2026-10-16-passes-2-3/`.

- **Ancre** : un Galaxy A56 (Samsung) fixe, posé à plat écran vers le haut.
  Il émet une balise BLE (pour le RSSI), un ping numéroté par seconde de
  1 650 o (la taille d'un vrai message) et un flux de 256 Kio toutes les 20 s.
- **Marcheur** : un Honor 8X tenu devant soi, qui s'arrête 60 s à chaque
  repère (1, 5, 10, 20, 30, 50 m, puis plus loin).
- **Lieu** : campus Leprince-Ringuet, pelouse et parking en plein air,
  passants occasionnels, Wi-Fi coupé.
- **Mesure à la réception** : côté émetteur, Nearby annonce 256 Kio
  « envoyés » en 75 ms alors que le récepteur met 2 à 5 s à les recevoir.

| Passe | Orientation de l'ancre | Conditions |
| --- | --- | --- |
| Libre n°1 | port de charge vers le marcheur | repères jusqu'à 50 m, puis jusqu'à ~150 m |
| Foule | côté droit vers le marcheur, sens de marche inversé | **5 personnes debout devant l'ancre** (à ~1 m), arrêtée à 75 m |
| Libre n°2 | comme la passe foule | repères jusqu'à « 150 m », en réalité ~125 m |

Pertes de pings et débit à la réception (Mbit/s) :

| Distance | Libre n°1 | Libre n°2 | Foule |
| --- | --- | --- | --- |
| 1 m | 0 % / 0,54 | 0 % / 0,37 | 0 % / 0,25 |
| 5 m | 0 % / 0,56 | 0 % / 0,42 | 0 % / 0,22 |
| 10 m | 0 % / 0,52 | 0 % / 0,31 | 5 % / 0,25 |
| 20 m | 0 % / 0,33 | 0 % / 0,25 | 0 % / 0,17 |
| 30 m | 8 % / 0,30 | 38 % (coupure) / 0,27 | 90 % (coupure) |
| 50 m | 0 % / 0,23 | 0 % / 0,14 | 97 % |
| 75 m | — | 32 % / 0,10 | 100 % → arrêt |
| 100 m | — | 63 % / 0,16 | |
| ~125 m | — | 90 % | |
| Fin du lien | jamais déclarée, plus rien au-delà de ~150 m | ~150 m | ~30 m |

RSSI médian de la balise BLE (dBm) :

| Distance | Libre n°1 | Libre n°2 | Foule |
| --- | --- | --- | --- |
| 1 m | −64 | −75 | −94 |
| 5 m | −77 | −83 | −91 |
| 10 m | −82 | −94 | −96 |
| 20 m | −88 | −94 | — |
| 30 m | −92 | −92 | — |
| 50 m | −93 | — | — |

Le RSSI n'est pas fiable avec peu de relevés : au-delà de 50 m pour la
passe n°1, au-delà de 10 m pour la passe n°2 et la passe foule.

**Limites** : une passe par condition, deux modèles de téléphone, des
passants de temps en temps, deux téléphones seulement (rien sur 3 voisins ou
plus).

## 2. Portée et affaiblissement

Le modèle est log-distance (`radio.py`) : la puissance reçue perd
`10 × path_loss_exponent` dB par décade de distance, et le lien existe tant
qu'elle reste au-dessus de la sensibilité. Seuls l'écart puissance −
sensibilité et l'exposant comptent : la puissance (`tx_power_dbm`) est une
puissance *effective* (antenne, main, corps compris), pas celle de la puce.

Ce que disent les mesures :

- **Plein air** (passe n°1) : RSSI ≈ −64 − 18·log₁₀(d), soit un exposant
  d'environ **1,8**. Portée utile ~**50 m**, dernier recours jusqu'à
  100–150 m.
- **5 personnes devant l'ancre** : la portée tombe à ~**30 m** et le débit
  est divisé par ~2, même de près. Sur le RSSI de la balise, ces corps
  coûtent 20 à 30 dB, mais il était au plancher avec peu de relevés ; sur la
  portée du lien Nearby, l'écart (50 → 30 m) ne vaut que ~4 dB. Le
  simulateur suit la portée du lien, c'est ce qu'il utilise.
- **Variabilité** : ~11 dB d'écart à 1 m entre les passes n°1 et n°2, qui
  ne diffèrent que par l'orientation de l'ancre (90°) et le sens de marche.

**Pourquoi le simulateur garde 30 m et l'exposant 2,7.** La passe « foule »
n'est pas une foule de festival : 5 personnes groupées devant un téléphone,
dont la perte est la même à 5 m qu'à 30 m. Sur un site à 3 m² par personne,
un lien de 30 m traverse des dizaines de corps répartis sur tout le trajet,
et la perte croît avec la distance, c'est-à-dire un exposant plus fort que
celui du plein air. Les 30 m mesurés sont donc une **borne haute** pour un
festival ; la vraie portée en foule est inconnue.

| Paramètre | Valeur | Dérivation | Statut |
| --- | --- | --- | --- |
| portée téléphone (`radio.max_range_m`) | **30 m** | `tx_power_dbm=-10`, `reference_loss_db=40`, `receiver_sensitivity_dbm=-90`, exposant 2,7 | **mesurée** avec 5 personnes devant l'ancre, borne haute pour une foule |
| `path_loss_exponent` | **2,7** | corps répartis sur le trajet en foule | **estimé** (plein air mesuré : 1,8) |
| portée borne (`beacon_radio`) | **60 m** | 2 × la portée téléphone, `tx_power_dbm=-2` | **choisi**, non mesuré ; **ne joue qu'entre deux bornes** (voir ci-dessous) |
| `shadowing_std_db` | **4 dB** | littérature BLE en intérieur et en foule | **estimé** ; le banc voit ~11 dB entre passes, mais c'est un effet lent (orientation, terrain) |
| `ble.shadowing_coherence_s` | 0 dans `SimulationConfig`, **20 s** en ligne de commande | durée de mémoire du fading d'une paire (processus de Gauss-Markov, même écart-type) | **estimé** : le banc dit seulement que l'effet est lent. À 0, chaque seconde est un tirage indépendant, et un lien à 30 m, en panne un tick sur deux, finit toujours par passer |

**La portée des bornes ne compte pas face à un téléphone.** La portée d'un
lien est mutuelle (`network._active_nearby`) : un paquet est acquitté par
l'autre côté, donc une borne ne joint un téléphone que si celui-ci peut lui
répondre. Un lien téléphone-borne a donc la portée du téléphone (30 m) et la
radio du téléphone (`_link_radio` prend le côté le plus faible) ; les 60 m de
`beacon_radio` ne servent qu'entre deux bornes, que le backhaul contourne.
Les bornes aident par leur position fixe, leur alimentation et leur backhaul,
pas par leur portée. Un avantage radio (antenne, sensibilité) demanderait une
liaison asymétrique ; un test (`tests/test_network.py`) fixe ce comportement.

### Portée selon la densité (défaut des commandes)

Le réglage fixe ci-dessus donne 30 m partout, sur une pelouse vide comme au
pied de la scène. Les deux passes du banc permettent mieux :

- **plein air** : exposant 1,8, portée 50 m (`tx_power_dbm=-19.4`) ;
- **5 personnes devant l'ancre** : la portée du lien tombe à 30 m, soit
  18·log₁₀(50/30) ≈ **4 dB** pour 5 corps, donc **0,8 dB par corps**.

Le modèle (`radio.crowd_loss_db`, `network._update_crowd`) ajoute à
l'affaiblissement de plein air `body_loss_db` par corps traversé. Un lien de
d mètres dans une foule de ρ personnes par m² en traverse environ
ρ × `body_width_m` × d (une personne barre le trajet sur la largeur de ses
épaules). La densité est comptée à chaque tick dans des cases de
`crowd_density_cell_m`, sur toutes les personnes présentes, avec ou sans
l'app ; le lien prend la densité de son bout le plus dense, et la portée de
chaque téléphone est le point où la marge moyenne s'annule.

| Densité | Exemple | Portée |
| --- | --- | --- |
| 0 | pelouse vide | 50 m |
| 0,1 pers./m² | site peu rempli | 41 m |
| 0,33 pers./m² | 3 m² par personne, moyenne des presets `--size` | **30 m** |
| 0,75 pers./m² | | 22 m |
| 1,5 pers./m² | zone dense des presets (70 % du public sur 15 % du site) | **15 m** |
| 2,5 pers./m² | devant de scène | 11,5 m |
| 4 pers./m² | foule compacte | 8,6 m |

Les 30 m gardés jusqu'ici comme « borne haute » sont donc retrouvés à la
densité moyenne d'un site, et la zone dense tombe à 15 m, la valeur que ce
document conseillait d'essayer à la main.

| Paramètre | Valeur | Dérivation | Statut |
| --- | --- | --- | --- |
| `ble.body_loss_db` | 0 dans `SimulationConfig`, **0,8 dB** en ligne de commande | 4 dB pour les 5 personnes de la passe foule | **extrapolé** d'une passe ; la perte est supposée linéaire avec le nombre de corps, sans saturation |
| `ble.body_width_m` | **0,5 m** | largeur d'épaules | **estimé** |
| `ble.crowd_density_cell_m` | **10 m** | assez grand pour compter des dizaines de personnes, assez petit pour distinguer une zone dense | **choisi** |
| `phone_radio` en ligne de commande | exposant **1,8**, **−19,4 dBm** | passe libre n°1 | **mesuré** |

**Limites** : la densité est celle d'une case de 10 m autour de chaque bout,
pas celle du trajet ; un lien qui sort d'une zone dense est compté comme s'il
la traversait de bout en bout. Les corps ne changent ni le débit de près
(`transfer_rate_bytes_per_s`, déjà mesuré avec 5 personnes) ni la portée
des bornes. La portée reste tronquée : aucun lien au-delà du point où la
marge moyenne s'annule.

**Portée nominale et portée fiable.** À 30 m la marge moyenne est de 0 dB :
avec le shadowing de 4 dB, environ la moitié des ticks y sont en panne
totale et le débit utile tombe à ~30 % de celui de près. Le débit utile reste
au-dessus de 90 % jusqu'à ~12 m, 65 % à 20 m (voir §3).

### Position du téléphone (désactivée par défaut)

Le banc a été mesuré téléphone en main. Un téléphone en poche ou dans un
sac capte moins bien, dans les deux sens. Chaque téléphone tire **une fois**
où il est porté (`ble.carry_loss_bins`, couples (part, perte en dB)) ; un
lien paie la perte de ses deux bouts, en plus des corps, et sa portée
diminue d'autant (`network._pair_reach` : deux téléphones en sac ne se
connectent pas là où rien ne passerait). Par défaut un seul bac à 0 dB :
rien ne change, ni les tirages.

| Position | Part | Perte | Portée plein air (50 m en main) |
| --- | --- | --- | --- |
| main | 50 % | 0 dB | 50 m |
| poche | 35 % | 5 dB | ~26 m |
| sac | 15 % | 10 dB | ~14 m |

| Paramètre | Valeur | Dérivation | Statut |
| --- | --- | --- | --- |
| `ble.carry_loss_bins` | `((1.0, 0.0),)` (désactivé) ; à activer : `((0.5, 0.0), (0.35, 5.0), (0.15, 10.0))` | main = référence du banc | **estimé**, à mesurer (§7) avant de l'activer |

Les pertes s'additionnent : deux téléphones en sac perdent 20 dB, soit
~4 m en plein air. L'effet est fort ; sur un run de test (300 personnes,
poi, `fresh_spray`, 1200 s, graine 3), la latence moyenne passe de 191 à
358 s.

### Recettes

- **Défaut des commandes** : portée selon la densité, rien à ajouter.
- **Plein air partout** (passe n°1, 50 m, sans effet des corps) :
  `--set ble.body_loss_db=0`. Les bornes ne sont pas ajustées.
- **Corps plus ou moins opaques** : `--set ble.body_loss_db=1.6` (23 m à
  3 m² par personne, 10 m en zone dense) ou `0.4` (37 m et 21 m).
- **Portée fixe, comme avant** : `--no-body-loss` (30 m), avec
  `--phone-tx-power -15` pour 20 m ou `-18` pour 15 m.
- **Main, poche, sac** (valeurs estimées) :
  `--set 'ble.carry_loss_bins=((0.5,0.0),(0.35,5.0),(0.15,10.0))'`.

## 3. Débit

Le débit est **global à chaque téléphone** (partagé par toutes ses
connexions), pas propre à chaque lien. La règle « débit ÷ n » avec plusieurs
voisins vient de la documentation de Nearby, pas d'une mesure.

| Paramètre | Ancienne valeur | Nouvelle valeur | Dérivation | Statut |
| --- | --- | --- | --- | --- |
| `transfer_rate_bytes_per_s` | 37 000 (banc à moins d'1 m, 12 oct.) | **31 000** | 0,25 Mbit/s de 1 à 10 m avec 5 personnes devant l'ancre (plein air : 0,37 à 0,54 Mbit/s, soit 46 à 68 ko/s) | **mesuré**, sans doute optimiste pour une vraie foule |
| `signal_margin_cutoff_db` | 6 dB | **10 dB** | calé sur la baisse du débit avec la distance (ci-dessous) | **ajusté** sur une passe par condition |
| `weak_signal_max_probability` | 0,30 | **0,60** | idem | **ajusté** |

Les autres téléphones qui émettent (la charge du canal) font encore baisser
ce débit dans le simulateur : ce sont les collisions et retransmissions de
`network.py`. Les 5 personnes du banc n'avaient pas l'app : leur effet est
celui des corps, d'où la baisse de `transfer_rate_bytes_per_s`, sans double
compte avec les collisions.

**Baisse avec la distance.** Près du bord de portée, une part p des paquets
est renvoyée (perte « signal faible », de 0 à la marge
`signal_margin_cutoff_db` jusqu'à `weak_signal_max_probability` à la
sensibilité), ce qui coûte 1/(1−p) fois le temps d'antenne. Débit utile
moyen simulé (hasard de 4 dB compris, coupures comptées à 0), rapporté au
débit de près, contre le mesuré :

| Distance | Simulé, réglage par défaut | Mesuré, 5 personnes | Simulé, plein air | Mesuré, plein air (passes 1 / 2) |
| --- | --- | --- | --- | --- |
| 10 m | 0,96 | 1,0 | 0,95 | 0,95 / 0,78 |
| 20 m | 0,64 | 0,7 | 0,78 | 0,6 / 0,63 |
| 30 m | 0,30 | coupure (90 % de pertes) | 0,59 | 0,55 / 0,68 |
| 50 m | hors portée | 97 % de pertes | 0,30 | 0,42 / 0,35 |

## 4. Connexion et coupures

- **Reconnexion** : pendant la passe libre n°2 et la passe foule, quand le
  marcheur revient à portée après une coupure, Nearby se reconnecte en
  ~**12 s** ; plus loin (vers 100 m, ou pendant la passe foule) en 26 à
  80 s. Les heures exactes sont dans `samsung_anchor.csv`. Au banc, à moins
  d'un mètre, la découverte puis la connexion prenaient ~7 s, et un essai de
  reconnexion au bureau a donné 1 réussite en 1,4 s et 2 échecs à 60 s (dus
  au Bluetooth du Honor).
- **Lien fantôme** : pendant la passe n°1, hors de portée, Nearby n'a
  **jamais déclaré la coupure** (rien en 300 s) ; les messages attendaient
  dans la file et sont arrivés d'un coup au retour, retardés mais pas
  perdus. Pendant la passe n°2, les coupures ont bien été déclarées : les
  deux comportements existent.

| Paramètre | Ancienne valeur | Nouvelle valeur | Dérivation | Statut |
| --- | --- | --- | --- | --- |
| `connection_setup_s` | 7 s (banc, < 1 m) | **12 s** | reconnexion au retour à portée, sur le terrain | **mesuré** (quelques coupures, 2 passes) ; les 26–80 s plus loin ne sont pas modélisés |
| `connection_setup_mah` (`EnergyConfig`) | 0,028 mAh | **0,048 mAh** | 12 s à +14,5 mA, voir `docs/energie/consommation.md` | durée mesurée, courant mesuré au banc |
| `connection_idle_timeout_s` | 30 s | 30 s | — | **estimé**, inchangé |
| `reconnect_backoff_s` | — (rappel immédiat) | **300 s** | délai avant de rappeler un voisin dont la connexion s'est fermée faute d'échange ; levé dès que le téléphone reçoit un nouveau message | **estimé** (12 nov. 2026) |
| `max_concurrent_links` | 6 | 6 | — | **estimé**, inchangé (il faut 3 téléphones ou plus pour le mesurer) |

**Tick en panne et connexion.** Un tick où le fading fait tomber la marge
sous zéro ne transporte rien, mais ne ferme pas la connexion : seuls la sortie
de la portée déterministe, un téléphone inactif ou les 30 s sans données la
ferment. C'est cohérent avec le banc, où Nearby n'a jamais déclaré la
coupure, et le lien garde sa place pendant ces ticks.

**Non modélisé** : le lien fantôme. Le simulateur ferme toujours une
connexion dès que la paire sort de portée, et le message reste chez
l'émetteur, libre de passer par un autre voisin. Dans l'app, un lien
fantôme peut au contraire retenir des messages et occuper une place de
connexion.

## 5. Taille des messages sur le fil

Calculée depuis le code de l'app (pas mesurée à l'antenne) :

| Contenu | Taille sur le fil |
| --- | --- |
| « ok » | ~1 000 o |
| texte typique (52 o) | ~1 650 o |
| texte de 200 o | ~3 800 o |
| accusé de réception | ~210 o |

La cause est un double JSON où les octets sont écrits comme des listes de
nombres, plus le chiffrement (X25519 et XChaCha20-Poly1305, ~72 o). L'en-tête
propre à Nearby n'est pas compté. Un format binaire ou base64 diviserait ces
tailles par ~4, mais casserait la compatibilité entre deux versions de
l'app : décision en attente.

| Paramètre | Ancienne valeur | Nouvelle valeur | Dérivation | Statut |
| --- | --- | --- | --- | --- |
| `TrafficConfig.payload_size_range_bytes` | 20 à 512 o (le texte) | **1 000 à 3 800 o** | de « ok » à un texte de 200 o, tirage uniforme (moyenne 2 400 o, un peu au-dessus du message typique de 1 650 o) | **calculé** |
| `RoutingAlgorithm.ack_size_bytes` | 8 o | **210 o** | un accusé de réception de l'app | **calculé** |
| `ack_size_bytes` de `tide_g2` et `geo_spray_focus` | 20 o | **222 o** | 210 + 12 o de position | **calculé** pour 210, position **estimée** |
| `GossipARouting.purge_sync_bytes` | 128 o | **2 000 o** | son Bloom de 128 o écrit au format de l'app : 210 + 14 o par octet de contenu (la pente des tailles de messages : (3 800 − 1 000) / 198 ≈ 14) | **extrapolé** depuis les tailles calculées |
| `ManagedFloodRouting(ack_size_bytes=...)` (`managed_flood`, `bitchat`) | 16 o | 16 o | accusés inondés en diffusion (`control_broadcasts`) : paquets binaires, pas le JSON de l'app | **estimé**, inchangé |
| `BleConfig.summary_id_bytes` | 4 o | 4 o | — | **estimé**, inchangé |

**Règle : la taille suit le canal.**

- **Sur une connexion Nearby**, tout passe par le format JSON de l'app :
  messages, accusés de réception du moteur, PURGE_SYNC de `gossip_a`. On les
  compte à la taille de l'app (calculée, ou extrapolée avec ~14 o par octet
  de contenu).
- **En diffusion BLE** (`control_broadcasts`, `advertising_bearer`), les
  paquets sont binaires et bornés par la radio. On garde des tailles
  compactes : accusés inondés de `managed_flood` et `bitchat` (16 o),
  annonces de `bitchat` (150 o), beacons d'`eco_sf` (64 o), vecteurs de
  `horizon`. Ces valeurs restent estimées.

**Limites connues** :

- **Les résumés du moteur sont sous-estimés.** Le moteur échange des
  résumés (4 o par message, `summary_id_bytes`) et des tables (8 o par
  destination, `per_destination_table_bytes`) sur chaque connexion. Ils sont
  comptés en binaire, alors qu'ils passent par une connexion : dans le
  format de l'app, ils seraient plusieurs fois plus gros. Comme ils touchent
  tous les algos à peu près de la même façon, ils faussent peu la
  comparaison ; on les garde tels quels.
- **`managed_flood` reste un « et si »** sur un autre transport. Ses
  messages (1 000 à 3 800 o) partent eux aussi en diffusion, alors que
  l'app Nice ne diffuse pas, et ils ne tiendraient pas dans des paquets
  d'annonce.
- **Le PURGE_SYNC est une extrapolation.** Il faudrait que l'équipe de
  l'app calcule, depuis son code, la taille d'un bloc de 128 o et d'une
  liste d'identifiants dans son format, comme elle l'a fait pour les
  messages.

**Effet sur `gossip_a`** : son budget par voisin et par minute
(`session_budget_bytes`) passe de 32 Ko (valeur de sa spec) à 256 Ko. À
~2 400 o par message, 32 Ko n'en laissaient passer que ~13 par minute,
contre 50 avant le recalage ; avec 256 Ko, c'est de nouveau la limite de 50
messages (`max_bundles_per_peer_per_session`) qui joue.

**Format allégé** (÷4) : `--set traffic.payload_size_range_bytes=250,950`.
Les accusés n'ont pas de raccourci, il faut changer `ack_size_bytes` dans le
code.

## 6. Population

- **iPhones** : aucun dans le réseau. L'app est Android uniquement, iOS est
  hors du projet ; un festivalier avec un iPhone est simplement un
  non-utilisateur (le taux d'adoption n'est pas encore modélisé, voir la
  TODO du README).
- **Honor (EMUI)** : l'app est gelée écran éteint, sauf réglage manuel. Non
  simulé.
- **Samsung avec les réglages d'usine** : pas encore testé.

## 7. Ce qui reste à mesurer

Par ordre d'importance pour le simulateur :

1. **Une vraie foule**, les corps répartis sur tout le trajet (sortie
   d'amphi, file de cantine, concert) : portée, exposant et débit. C'est la
   mesure qui manque le plus.
2. **Main, poche, sac** : les deux téléphones du banc à distance fixe
   (10 m), l'un en main, puis en poche avant, poche arrière, sac à dos ;
   RSSI et débit. Une quinzaine de minutes, et c'est ce qui manque pour
   activer `ble.carry_loss_bins`.
3. **3 téléphones ou plus** : connexions simultanées (`max_concurrent_links`)
   et débit avec 2 ou 3 voisins. Il faut emprunter des Android (Nearby
   n'existe que sur Android, un émulateur n'a pas de vrai Bluetooth).
4. **Reconnexion ×10** à 1, 10 et 30 m, pour une distribution du délai de
   connexion plutôt qu'une valeur fixe.
5. **Une passe libre n°3**, sens de la passe n°2 mais port de charge vers le
   marcheur : départage l'orientation et le terrain dans les ~11 dB d'écart.
6. **Usage en festival** : temps écran, messages par heure (relevés
   « Bien-être numérique », sondage).

## 8. Comparabilité avec les archives

**Depuis le 19 nov. 2026 (merge de la PR #51), les commandes simulent par
défaut une autre radio, sans option à ajouter** (`main.py`,
`compare_algorithms.py`, les sweeps) :

- la portée dépend de la foule : 50 m en plein air, ~30 m à 3 m² par
  personne, ~15 m en zone dense (§2) ;
- l'aléa radio d'un lien dure ~20 s (`ble.shadowing_coherence_s`) au lieu
  d'être retiré à chaque seconde ;
- un voisin dont la connexion s'est fermée faute d'échange n'est rappelé
  qu'au bout de 5 min (`ble.reconnect_backoff_s`), au lieu de toutes les
  42 s.

**Ne pas mélanger** un CSV archivé avant le 19 nov. 2026 avec un run
d'aujourd'hui, même à graine égale : livraison, latence, overhead et
énergie changent (l'énergie « algo » plus que toute autre). Pour savoir de
quel côté est une archive, son `.json` donne la config résolue :
`ble.body_loss_db` absent ou à 0 = ancienne radio (sauf `--no-body-loss`
explicite, visible dans les arguments). Une branche partie d'un `main`
antérieur simule encore l'ancienne radio : la rebaser sur `main` avant de
lancer des runs à comparer aux nouveaux. Pour rejouer l'ancien moteur avec
le code actuel :
`--no-body-loss --fading-coherence 0 --set ble.reconnect_backoff_s=0`.

Les runs archivés avant le 24 oct. 2026 tiraient un fading indépendant à
chaque appel (un pour les résumés d'un lien, un autre pour ses données, un
par sens) et ne facturaient à l'accusé de réception de livraison ni temps
d'antenne, ni renvois, ni charge de canal. Un accusé pèse 210 o pour 31 ko/s
par tick, donc l'effet sur une moyenne de graines est petit (écarts mesurés
dans `docs/revue/2026-10-24-realisme.md`), mais les mêmes graines ne rejouent
plus les mêmes trajectoires : comparer des runs d'avant et d'après sur une
graine seule n'a pas de sens.

Les runs archivés avant le 16 oct. 2026 utilisaient 37 ko/s,
`signal_margin_cutoff_db=6` et `weak_signal_max_probability=0.30`, 7 s de
connexion (0,028 mAh), des messages de 20 à 512 o et des accusés de 8 o
(20 o pour `tide_g2`/GSF, 16 o pour `managed_flood`/`bitchat`). Leurs
colonnes de livraison, de latence, d'overhead et d'énergie mesh ne sont pas
comparables aux nouvelles : les messages sont ~9 fois plus lourds en moyenne (2 400 o contre 266), les
accusés 26 fois plus, et les connexions mettent plus longtemps à s'ouvrir.
Pour `gossip_a`, le PURGE_SYNC est passé de 128 à 2 000 o et le budget par
session de 32 à 256 Ko. La config exacte de chaque run est dans son `.json`
(sauf ces deux réglages d'algorithme, qui n'y figurent pas). La portée
(30 m, 60 m) n'a pas changé.
