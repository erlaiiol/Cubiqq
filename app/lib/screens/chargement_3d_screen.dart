import 'dart:convert';
import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:webview_flutter/webview_flutter.dart';

import '../models/calcul.dart';
import '../models/camion.dart';

/// Vue 3D interactive du chargement — on peut tourner autour du centre du chargement pour
/// mieux le visualiser (demande du client, voir docs/phase/phase-5-application-mobile.md).
/// Portage du prototype validé ("Chargement 3D") en WebView Flutter avec les vraies données du
/// plan calculé, plutôt que les données de démonstration du prototype initial.
///
/// Depuis la phase 11 (voir docs/phase/phase-11-rejeu-trajet.md) : `etapeIndex`, si fourni,
/// filtre les blocs affichés à ceux encore à bord à cette étape (rejeu "swipe", synchronisé
/// avec les flèches de l'AppBar) ; un tap sur un bloc affiche son explication de placement.
class Chargement3DScreen extends StatefulWidget {
  const Chargement3DScreen({
    super.key,
    required this.camion,
    required this.plan,
    this.etapeIndex,
  });

  final Camion camion;
  final PlanCamion plan;
  final int? etapeIndex;

  @override
  State<Chargement3DScreen> createState() => _Chargement3DScreenState();
}

class _Chargement3DScreenState extends State<Chargement3DScreen> {
  late final WebViewController _controller;
  late int? _etapeIndex;

  @override
  void initState() {
    super.initState();
    _etapeIndex = widget.etapeIndex;
    _controller = WebViewController()
      ..setJavaScriptMode(JavaScriptMode.unrestricted)
      ..setBackgroundColor(const Color(0xFF10141C))
      ..addJavaScriptChannel(
        'ChargementExplication',
        onMessageReceived: (message) => _afficherExplication(message.message),
      )
      ..loadHtmlString(_html());
  }

  String _html() => _construireHtml(widget.camion, widget.plan, _etapeIndex);

  void _afficherExplication(String blocId) {
    final texte = widget.plan.explications[blocId];
    if (texte == null || !mounted) return;
    ScaffoldMessenger.of(
      context,
    ).showSnackBar(SnackBar(content: Text('$blocId — $texte')));
  }

  void _changerEtape(int delta) {
    final etapes = widget.plan.etapes;
    if (etapes.isEmpty) return;
    final index = (_etapeIndex ?? 0) + delta;
    if (index < 0 || index >= etapes.length) return;
    setState(() => _etapeIndex = index);
    _controller.loadHtmlString(_html());
  }

  @override
  Widget build(BuildContext context) {
    final etapes = widget.plan.etapes;
    final indexActuel = _etapeIndex ?? 0;
    return Scaffold(
      appBar: AppBar(
        title: Text(
          etapes.isNotEmpty ? etapes[indexActuel].libelle : 'Chargement 3D',
        ),
        actions: etapes.isEmpty
            ? null
            : [
                IconButton(
                  icon: const Icon(Icons.chevron_left_rounded),
                  onPressed: indexActuel > 0
                      ? () => _changerEtape(-1)
                      : null,
                ),
                IconButton(
                  icon: const Icon(Icons.chevron_right_rounded),
                  onPressed: indexActuel < etapes.length - 1
                      ? () => _changerEtape(1)
                      : null,
                ),
              ],
      ),
      body: WebViewWidget(controller: _controller),
    );
  }
}

/// Pavé aligné sur les axes (coordonnées camion, cm) — pas de rendu ici, juste la géométrie
/// partagée par le clustering et la marge sûre ci-dessous.
class _Boite {
  _Boite(this.x0, this.x1, this.y0, this.y1, this.z0, this.z1);

  factory _Boite.duBloc(PositionBloc p) => _Boite(
    p.xCm,
    p.xCm + p.longueurCm,
    p.yCm,
    p.yCm + p.largeurCm,
    p.zCm,
    p.zCm + p.hauteurCm,
  );

  final double x0, x1, y0, y1, z0, z1;

  _Boite union(_Boite b) => _Boite(
    math.min(x0, b.x0),
    math.max(x1, b.x1),
    math.min(y0, b.y0),
    math.max(y1, b.y1),
    math.min(z0, b.z0),
    math.max(z1, b.z1),
  );

  /// Chevauchement volumique strict — deux boîtes qui se touchent exactement sur une face
  /// (cas normal de deux blocs empilés) ne comptent pas comme chevauchant.
  bool chevauche(_Boite b) =>
      x0 < b.x1 && x1 > b.x0 && y0 < b.y1 && y1 > b.y0 && z0 < b.z1 && z1 > b.z0;

  _Boite copierAvec({
    double? x0,
    double? x1,
    double? y0,
    double? y1,
    double? z0,
    double? z1,
  }) => _Boite(
    x0 ?? this.x0,
    x1 ?? this.x1,
    y0 ?? this.y0,
    y1 ?? this.y1,
    z0 ?? this.z0,
    z1 ?? this.z1,
  );
}

/// Partitionne les blocs d'un arrêt en le moins de pavés disjoints possible — un seul pavé
/// dans l'immense majorité des cas, plusieurs seulement quand deux blocs d'arrêts différents
/// sont imbriqués (ex. empilés l'un sur l'autre, voir
/// `engine/placement.py::_avertissements_manutention` et l'avertissement
/// `MANUTENTION_INTERMEDIAIRE_REQUISE` qu'il génère déjà pour ce cas). Fusion gloutonne : deux
/// pavés du même arrêt ne fusionnent que si le résultat n'engloberait aucun bloc d'un autre
/// arrêt — jamais de pavé qui prétendrait à tort englober le bloc d'un autre client.
List<_Boite> _clusteriser(List<_Boite> mien, List<_Boite> autres) {
  final clusters = List<_Boite>.from(mien);
  var fusionne = true;
  while (fusionne) {
    fusionne = false;
    for (var i = 0; i < clusters.length && !fusionne; i++) {
      for (var j = i + 1; j < clusters.length; j++) {
        final union = clusters[i].union(clusters[j]);
        if (!autres.any(union.chevauche)) {
          clusters[i] = union;
          clusters.removeAt(j);
          fusionne = true;
          break;
        }
      }
    }
  }
  return clusters;
}

/// Marge visuelle autour d'un pavé, appliquée indépendamment sur chacune des 6 faces (jamais un
/// facteur unique pour les 6 à la fois) : la seule limite dure est de ne jamais empiéter sur le
/// bloc d'un autre arrêt, jamais le pavé (transparent, arêtes seules) d'un autre arrêt — deux
/// pavés voisins peuvent donc se chevaucher un peu dans l'espace vide qui les sépare, quitte à
/// ce qu'un pavé soit un peu trop généreux, plutôt que de rétrécir tout le pavé (et le faire
/// quasi disparaître visuellement contre ses blocs) juste parce qu'une seule face est gênée.
/// Chaque face est cherchée par dichotomie sur le pavé déjà élargi par les faces précédentes
/// (pas sur le pavé d'origine) : la dernière face traitée vérifie donc toujours la combinaison
/// réelle des 6 faces, ce qui exclut aussi le cas d'un bloc étranger logé en diagonale, à la
/// jonction de deux faces qui, testées isolément, auraient semblé chacune sans danger.
_Boite _avecMargeSure(
  _Boite boite,
  List<_Boite> autres,
  double maxL,
  double maxW,
  double maxH,
  double padSouhaite,
) {
  var b = boite;
  double margeSurFace(_Boite Function(double pad) candidat) {
    var lo = 0.0, hi = padSouhaite;
    for (var i = 0; i < 12; i++) {
      final mid = (lo + hi) / 2;
      if (autres.any(candidat(mid).chevauche)) {
        hi = mid;
      } else {
        lo = mid;
      }
    }
    return lo;
  }

  final px0 = margeSurFace((p) => b.copierAvec(x0: math.max(0, b.x0 - p)));
  b = b.copierAvec(x0: math.max(0, b.x0 - px0));
  final px1 = margeSurFace((p) => b.copierAvec(x1: math.min(maxL, b.x1 + p)));
  b = b.copierAvec(x1: math.min(maxL, b.x1 + px1));
  final py0 = margeSurFace((p) => b.copierAvec(y0: math.max(0, b.y0 - p)));
  b = b.copierAvec(y0: math.max(0, b.y0 - py0));
  final py1 = margeSurFace((p) => b.copierAvec(y1: math.min(maxW, b.y1 + p)));
  b = b.copierAvec(y1: math.min(maxW, b.y1 + py1));
  final pz0 = margeSurFace((p) => b.copierAvec(z0: math.max(0, b.z0 - p)));
  b = b.copierAvec(z0: math.max(0, b.z0 - pz0));
  final pz1 = margeSurFace((p) => b.copierAvec(z1: math.min(maxH, b.z1 + p)));
  return b.copierAvec(z1: math.min(maxH, b.z1 + pz1));
}

/// Regroupe les blocs par arrêt de livraison, pour la vue 3D : le lot retiré à un arrêt
/// (différence entre les blocs à bord juste avant et juste après cet arrêt, voir
/// `EtapeChargement`/`api/mission_taches.py::sequence_retrait_de_la_mission`) devient un ou
/// plusieurs pavés englobants affichés en fil de fer (voir `_clusteriser`). Vide pour un calcul
/// ad hoc (sans mission, `plan.etapes` vide) — voir la docstring d'`EtapeChargement`.
/// `blocsVisibles` restreint le résultat aux blocs affichés à l'étape de rejeu courante, pour
/// que le pavé d'un arrêt déjà livré disparaisse comme les blocs qu'il englobait.
List<Map<String, dynamic>> _groupesParArret(
  Camion camion,
  PlanCamion plan,
  Set<String> blocsVisibles,
) {
  if (plan.etapes.isEmpty) return const [];
  final resultat = <Map<String, dynamic>>[];
  final padSouhaite =
      math.min(
        camion.longueurIntCm,
        math.min(camion.largeurIntCm, camion.hauteurIntCm),
      ) *
          0.02 +
      3;
  var precedent = <String>{};
  var indexGroupe = 0;
  for (final etape in plan.etapes) {
    final actuel = etape.blocsABord.toSet();
    final retires = precedent.difference(actuel).intersection(blocsVisibles);
    precedent = actuel;
    if (retires.isEmpty) continue;

    final mien = retires
        .map((id) => plan.positions[id])
        .whereType<PositionBloc>()
        .map(_Boite.duBloc)
        .toList();
    if (mien.isEmpty) continue;
    final autres = blocsVisibles
        .difference(retires)
        .map((id) => plan.positions[id])
        .whereType<PositionBloc>()
        .map(_Boite.duBloc)
        .toList();

    final clusters = _clusteriser(mien, autres);
    for (var i = 0; i < clusters.length; i++) {
      final boite = _avecMargeSure(
        clusters[i],
        autres,
        camion.longueurIntCm,
        camion.largeurIntCm,
        camion.hauteurIntCm,
        padSouhaite,
      );
      resultat.add({
        'libelle': clusters.length > 1
            ? '${etape.libelle} (${i + 1}/${clusters.length})'
            : etape.libelle,
        'groupe': indexGroupe,
        'x0': boite.x0,
        'x1': boite.x1,
        'y0': boite.y0,
        'y1': boite.y1,
        'z0': boite.z0,
        'z1': boite.z1,
      });
    }
    indexGroupe++;
  }
  return resultat;
}

String _construireHtml(Camion camion, PlanCamion plan, int? etapeIndex) {
  final blocsABord =
      etapeIndex != null && etapeIndex >= 0 && etapeIndex < plan.etapes.length
      ? plan.etapes[etapeIndex].blocsABord.toSet()
      : null;
  final blocs = plan.positions.entries
      .where((e) => blocsABord == null || blocsABord.contains(e.key))
      .map(
        (e) => {
          'id': e.key,
          'x': e.value.xCm,
          'y': e.value.yCm,
          'z': e.value.zCm,
          'dx': e.value.longueurCm,
          'dy': e.value.largeurCm,
          'dz': e.value.hauteurCm,
          'color': plan.couleurs[e.key] ?? '#8FA6C9',
        },
      )
      .toList();
  final ordre = {
    for (var i = 0; i < plan.ordreChargement.length; i++)
      plan.ordreChargement[i]: i + 1,
  };
  final blocsVisibles = blocs.map((b) => b['id'] as String).toSet();
  final groupes = _groupesParArret(camion, plan, blocsVisibles);

  final donnees = jsonEncode({
    'truck': {
      'l': camion.longueurIntCm,
      'w': camion.largeurIntCm,
      'h': camion.hauteurIntCm,
    },
    'blocks': blocs,
    'ordre': ordre,
    'groupes': groupes,
  });

  return '''
<!doctype html>
<html>
<head>
<meta charset="utf-8">
<style>
  html, body { margin:0; height:100%; background:#10141C; overflow:hidden; }
  .stage { width:100%; height:100%; display:flex; align-items:center; justify-content:center;
           perspective:1400px; touch-action:none; }
  .world { position:absolute; left:50%; top:50%; transform-style:preserve-3d; }
  .cuboid { position:absolute; left:50%; top:50%; transform-style:preserve-3d; }
  .face { position:absolute; border:1px solid rgba(0,0,0,0.25); }
  .edge { position:absolute; background:#4C5566; opacity:0.6; left:50%; top:50%; }
  .hint { position:absolute; left:50%; bottom:20px; transform:translateX(-50%);
          font:12px -apple-system,sans-serif; color:#9AA3B5; background:#1A2029D9;
          border:1px solid #2C3340; padding:7px 12px; border-radius:999px; }
  .label { position:absolute; left:50%; top:50%; white-space:nowrap; pointer-events:none;
           font:11px -apple-system,sans-serif; font-weight:500; color:#E7EAF2;
           background:#12161FE6; border-width:1.5px; border-style:solid; border-radius:6px;
           padding:3px 9px; opacity:1; transition:opacity 0.15s ease; }
  .label.hidden { opacity:0; }
  .toggle-noms { position:absolute; top:14px; right:14px;
                 font:12px -apple-system,sans-serif; color:#E7EAF2; background:#1A2029D9;
                 border:1px solid #2C3340; border-radius:999px; padding:7px 14px;
                 -webkit-tap-highlight-color:transparent; }
  .toggle-noms.active { background:#2C3340; border-color:#4C5566; }
</style>
</head>
<body>
<div class="stage" id="stage">
  <div class="world" id="world"></div>
  <div class="hint" id="hint">Glisser pour tourner · Pincer pour zoomer · Toucher un bloc pour savoir pourquoi</div>
  <button class="toggle-noms" id="toggleNoms" type="button">Noms des lots</button>
</div>
<script>
  var DATA = $donnees;
  var TRUCK = DATA.truck, BLOCKS = DATA.blocks, ORDRE = DATA.ordre, GROUPES = DATA.groupes || [];
  var GROUP_COLORS = ['#E2574C', '#4FA3E3', '#E0A83A', '#59C48A', '#B579E0', '#E0D23A'];
  // Cabine et roues schématiques (cubes, dans le thème de l'appli) ajoutées devant le plateau —
  // x croissant va du fond du camion vers la porte (voir engine/rendering.py), donc la cabine se
  // place en x négatif. Elles entrent dans le calcul de SCALE/centre pour que la vue reste
  // cadrée sur l'ensemble du véhicule, pas seulement la caisse.
  var CAB_D = TRUCK.h * 0.85, CAB_H = TRUCK.h * 0.85;
  var WHEEL = Math.min(TRUCK.w, TRUCK.h) * 0.22;
  var totalL = TRUCK.l + CAB_D, totalH = TRUCK.h + WHEEL;
  var SCALE = Math.min(0.75, 650 / Math.max(totalL, TRUCK.w, totalH));
  var cx = (TRUCK.l - CAB_D)/2, cy = TRUCK.w/2, cz = (TRUCK.h - WHEEL)/2;
  var world = document.getElementById('world');
  var stage = document.getElementById('stage');
  var hint = document.getElementById('hint');

  function shade(hex, f) {
    var c = hex.replace('#','');
    var r = parseInt(c.substr(0,2),16), g = parseInt(c.substr(2,2),16), b = parseInt(c.substr(4,2),16);
    r = Math.max(0, Math.min(255, Math.round(r*f)));
    g = Math.max(0, Math.min(255, Math.round(g*f)));
    b = Math.max(0, Math.min(255, Math.round(b*f)));
    return 'rgb('+r+','+g+','+b+')';
  }
  function face(w,h,t,bg) {
    var f = document.createElement('div');
    f.className = 'face';
    f.style.width = w+'px'; f.style.height = h+'px';
    f.style.marginLeft = (-w/2)+'px'; f.style.marginTop = (-h/2)+'px';
    f.style.transform = t; f.style.background = bg;
    return f;
  }
  function addCuboid(b) {
    var w = b.dx*SCALE, h = b.dz*SCALE, d = b.dy*SCALE;
    var tx = (b.x + b.dx/2 - cx)*SCALE;
    var ty = -((b.z + b.dz/2 - cz)*SCALE);
    var tz = (b.y + b.dy/2 - cy)*SCALE;
    var wrap = document.createElement('div');
    wrap.className = 'cuboid';
    if (b.id) wrap.dataset.blocId = b.id;
    wrap.style.transform = 'translate3d('+tx+'px,'+ty+'px,'+tz+'px)';
    wrap.appendChild(face(w,h,'translateZ('+d/2+'px)', shade(b.color,0.92)));
    wrap.appendChild(face(w,h,'rotateY(180deg) translateZ('+d/2+'px)', shade(b.color,0.78)));
    wrap.appendChild(face(d,h,'rotateY(90deg) translateZ('+w/2+'px)', shade(b.color,0.85)));
    wrap.appendChild(face(d,h,'rotateY(-90deg) translateZ('+w/2+'px)', shade(b.color,0.7)));
    wrap.appendChild(face(w,d,'rotateX(90deg) translateZ('+h/2+'px)', shade(b.color,1.12)));
    wrap.appendChild(face(w,d,'rotateX(-90deg) translateZ('+h/2+'px)', shade(b.color,0.6)));
    world.appendChild(wrap);
  }
  // Fil de fer d'un pavé quelconque (arêtes seules, pas de face) — utilisé pour la caisse du
  // camion et pour les pavés englobants par arrêt. Les bornes sont en coordonnées camion
  // (x=0 au fond, croissant vers la porte), reprojetées ici plutôt que de recevoir des tx/ty/tz
  // déjà calculés : la caisse du camion en a longtemps reçu de figés (tx/ty à 0), ce qui la
  // désynchronisait du centre réel (cx/cz) dès que la cabine/les roues l'ont décalé.
  function addWireBox(x0, x1, y0, y1, z0, z1, thick, color) {
    var L = (x1-x0)*SCALE, W = (y1-y0)*SCALE, H = (z1-z0)*SCALE;
    var midX = (x0+x1)/2, midY = (y0+y1)/2, midZ = (z0+z1)/2;
    function bar(w,h,d,tx,ty,tz,rotY) {
      var e = document.createElement('div');
      e.className = 'edge';
      if (color) { e.style.background = color; e.style.opacity = '0.9'; }
      if (rotY === undefined) {
        e.style.width = w+'px'; e.style.height = h+'px';
        e.style.marginLeft = (-w/2)+'px'; e.style.marginTop = (-h/2)+'px';
        e.style.transform = 'translate3d('+tx+'px,'+ty+'px,'+tz+'px)';
      } else {
        e.style.width = d+'px'; e.style.height = h+'px';
        e.style.marginLeft = (-d/2)+'px'; e.style.marginTop = (-h/2)+'px';
        e.style.transform = 'translate3d('+tx+'px,'+ty+'px,'+tz+'px) rotateY('+rotY+'deg)';
      }
      world.appendChild(e);
    }
    [y0, y1].forEach(function(y){ [z0, z1].forEach(function(z){
      bar(L, thick, null, (midX-cx)*SCALE, -((z-cz)*SCALE), (y-cy)*SCALE);
    })});
    [x0, x1].forEach(function(x){ [y0, y1].forEach(function(y){
      bar(thick, H, null, (x-cx)*SCALE, -((midZ-cz)*SCALE), (y-cy)*SCALE);
    })});
    [x0, x1].forEach(function(x){ [z0, z1].forEach(function(z){
      bar(null, thick, W, (x-cx)*SCALE, -((z-cz)*SCALE), (midY-cy)*SCALE, 90);
    })});
  }
  function buildWireframe() {
    addWireBox(0, TRUCK.l, 0, TRUCK.w, 0, TRUCK.h, 2, null);
  }
  var labels = [];
  function addLabel(x, y, z, texte, color) {
    var el = document.createElement('div');
    el.className = 'label hidden';
    el.style.borderColor = color;
    el.textContent = texte;
    world.appendChild(el);
    labels.push({
      el: el,
      tx: (x-cx)*SCALE,
      ty: -((z-cz)*SCALE),
      tz: (y-cy)*SCALE,
    });
  }
  function buildGroupes() {
    // Pavé englobant (fil de fer, arêtes colorées) autour des blocs livrés à chaque arrêt — un
    // arrêt peut correspondre à plusieurs pavés disjoints (`g.groupe` partage alors la même
    // couleur) quand ses blocs sont imbriqués avec ceux d'un autre arrêt ; la marge est déjà
    // calculée côté Dart, bornée pour ne jamais chevaucher le bloc d'un autre arrêt.
    GROUPES.forEach(function(g){
      var color = GROUP_COLORS[g.groupe % GROUP_COLORS.length];
      addWireBox(g.x0, g.x1, g.y0, g.y1, g.z0, g.z1, 3, color);
      addLabel((g.x0+g.x1)/2, (g.y0+g.y1)/2, g.z1, g.libelle, color);
    });
  }

  function addBox(x,y,z,dx,dy,dz,color) {
    addCuboid({x:x, y:y, z:z, dx:dx, dy:dy, dz:dz, color:color});
  }
  function buildWindows() {
    // Fenêtres : de fines plaques bleues quasi affleurantes à la surface de la cabine (à peine
    // en saillie, juste assez pour éviter le scintillement de rendu sur des faces coplanaires) —
    // elles se lisent comme creusées dans le cube plutôt que posées par-dessus.
    var winColor = '#7FB3E0', t = CAB_D * 0.02;
    addBox(-(CAB_D + t), TRUCK.w*0.08, CAB_H*0.5, t, TRUCK.w*0.84, CAB_H*0.32, winColor);
    var sx = -CAB_D*0.78, sdx = CAB_D*0.5, sz = CAB_H*0.48, sdz = CAB_H*0.32;
    addBox(sx, -t, sz, sdx, t, sdz, winColor);
    addBox(sx, TRUCK.w, sz, sdx, t, sdz, winColor);
  }
  function buildCabAndWheels() {
    // Cabine : un simple cube collé devant le plateau (x négatif), pleine largeur du camion.
    addBox(-CAB_D, 0, 0, CAB_D, TRUCK.w, CAB_H, '#5B6478');
    buildWindows();
    // Roues : cubes suspendus sous le plancher (z négatif) plutôt que des cylindres, pour rester
    // dans le langage visuel "boîtes" de l'appli — trois essieux, comme sur un vrai tracteur +
    // semi-remorque : direction sous la cabine, moteur en tandem juste à l'avant de la caisse
    // (distinct des roues de la cabine), et tridem groupé à l'arrière près de la porte.
    var leftY = -WHEEL*0.3, rightY = TRUCK.w - WHEEL*0.7;
    var steerX = -CAB_D/2 - WHEEL/2;
    [leftY, rightY].forEach(function(wy){
      addBox(steerX, wy, -WHEEL, WHEEL, WHEEL, WHEEL, '#2A2F3A');
    });
    var driveGap = WHEEL * 1.15, driveBaseX = WHEEL*0.4;
    [0, 1].forEach(function(i){
      var wx = driveBaseX + i*driveGap;
      [leftY, rightY].forEach(function(wy){
        addBox(wx, wy, -WHEEL, WHEEL, WHEEL, WHEEL, '#2A2F3A');
      });
    });
    var gap = WHEEL * 1.15, rearBaseX = TRUCK.l - WHEEL*1.3;
    [0, 1, 2].forEach(function(i){
      var wx = rearBaseX - i*gap;
      [leftY, rightY].forEach(function(wy){
        addBox(wx, wy, -WHEEL, WHEEL, WHEEL, WHEEL, '#2A2F3A');
      });
    });
  }

  buildWireframe();
  buildCabAndWheels();
  buildGroupes();
  BLOCKS.slice().sort(function(a,b){ return (ORDRE[a.id]||0) - (ORDRE[b.id]||0); }).forEach(addCuboid);

  var ZOOM_MIN = 0.35, ZOOM_MAX = 2.2;
  var rotX = -22, rotY = -35, zoom = 0.92, dragging = false, lastX=0, lastY=0, downX=0, downY=0;
  // Deux doigts posés = pincement (zoom) plutôt que rotation ; on suit chaque pointeur actif par
  // id pour calculer l'écart entre les deux et en déduire le facteur de zoom, `setPointerCapture`
  // ne suffisant pas à lui seul (il ne gère qu'un pointeur à la fois).
  var pointers = {}, pinchDist = 0, pinchZoom = 1;
  function apply() {
    world.style.transform = 'translate(-50%,-50%) scale('+zoom+') rotateX('+rotX+'deg) rotateY('+rotY+'deg)';
    // Les noms des lots doivent rester lisibles quelle que soit la rotation de la scène : on
    // contrecarre ici la rotation du parent (billboard) plutôt que de figer leur orientation.
    labels.forEach(function(l){
      l.el.style.transform = 'translate3d('+l.tx+'px,'+l.ty+'px,'+l.tz+'px) '
        + 'rotateY('+(-rotY)+'deg) rotateX('+(-rotX)+'deg) translate(-50%,-50%)';
    });
  }
  apply();
  function dismiss() { hint.style.opacity = '0'; }
  var toggleNoms = document.getElementById('toggleNoms');
  if (labels.length === 0) {
    toggleNoms.style.display = 'none';
  } else {
    var nomsVisibles = false;
    toggleNoms.addEventListener('click', function(e){
      e.stopPropagation();
      nomsVisibles = !nomsVisibles;
      toggleNoms.classList.toggle('active', nomsVisibles);
      labels.forEach(function(l){ l.el.classList.toggle('hidden', !nomsVisibles); });
    });
  }
  function activePointers() { return Object.keys(pointers).map(function(k){ return pointers[k]; }); }
  function pointerDistance() {
    var p = activePointers();
    return Math.hypot(p[0].x-p[1].x, p[0].y-p[1].y);
  }
  stage.addEventListener('pointerdown', function(e){
    // Ne pas capturer le pointeur sur un tap du bouton "Noms des lots", sous peine que la
    // capture empêche son propre événement `click` de se déclencher normalement.
    if (e.target.closest && e.target.closest('.toggle-noms')) return;
    pointers[e.pointerId] = {x:e.clientX, y:e.clientY};
    stage.setPointerCapture(e.pointerId);
    dismiss();
    var count = Object.keys(pointers).length;
    if (count === 1) {
      dragging = true; lastX = downX = e.clientX; lastY = downY = e.clientY;
    } else if (count === 2) {
      dragging = false; pinchDist = pointerDistance(); pinchZoom = zoom;
    }
  });
  stage.addEventListener('pointermove', function(e){
    if (!pointers[e.pointerId]) return;
    pointers[e.pointerId] = {x:e.clientX, y:e.clientY};
    var count = Object.keys(pointers).length;
    if (count === 2) {
      var dist = pointerDistance();
      if (pinchDist > 0) {
        zoom = Math.max(ZOOM_MIN, Math.min(ZOOM_MAX, pinchZoom * (dist/pinchDist)));
        apply();
      }
      return;
    }
    if (!dragging) return;
    var dx = e.clientX-lastX, dy = e.clientY-lastY;
    lastX = e.clientX; lastY = e.clientY;
    rotY += dx*0.4; rotX = Math.max(-85, Math.min(85, rotX - dy*0.4));
    apply();
  });
  function endPointer(e){
    var wasSingle = Object.keys(pointers).length === 1;
    delete pointers[e.pointerId];
    var count = Object.keys(pointers).length;
    dragging = false;
    if (count === 1) {
      // Il reste un doigt après un pincement : on reprend la rotation depuis sa position actuelle.
      var p = pointers[Object.keys(pointers)[0]];
      dragging = true; lastX = downX = p.x; lastY = downY = p.y;
      return;
    }
    if (count > 0 || !wasSingle) return;
    // Un tap (peu de mouvement depuis le pointerdown) sur un bloc affiche son explication —
    // `setPointerCapture` redirige `e.target` vers `stage`, donc on retrouve l'élément
    // réellement sous le doigt/curseur via `elementFromPoint` plutôt que `e.target`.
    var moved = Math.abs(e.clientX-downX) + Math.abs(e.clientY-downY);
    if (moved > 6 || !window.ChargementExplication) return;
    var sous = document.elementFromPoint(e.clientX, e.clientY);
    var cuboid = sous && sous.closest ? sous.closest('.cuboid') : null;
    if (cuboid && cuboid.dataset.blocId) {
      ChargementExplication.postMessage(cuboid.dataset.blocId);
    }
  }
  stage.addEventListener('pointerup', endPointer);
  stage.addEventListener('pointercancel', endPointer);
  stage.addEventListener('wheel', function(e){
    e.preventDefault(); dismiss();
    zoom = Math.max(ZOOM_MIN, Math.min(ZOOM_MAX, zoom - e.deltaY*0.001));
    apply();
  }, {passive:false});
</script>
</body>
</html>
''';
}
