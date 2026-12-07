import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../models/incident_operationnel.dart';
import '../models/observation_client.dart';
import '../models/observation_lieu.dart';
import '../models/tache.dart';
import '../state/capture_terrain_provider.dart';
import '../theme.dart';

/// Type de capture terrain sélectionné dans le formulaire — trois cibles distinctes
/// (client/lieu/exécution) réunies dans un seul écran avec un sélecteur, plutôt que trois
/// écrans séparés : les trois formes de saisie (catégorie + texte daté) sont trop proches pour
/// justifier trois fichiers, contrairement à `DeclarationPerteFormScreen` (phase 40) dont le
/// formulaire produits/quantités n'a pas d'équivalent ici.
enum _TypeCapture { observationClient, observationLieu, incident }

/// Formulaire « Signaler une observation/un incident » (voir
/// docs/phase/phase-41-capture-terrain-validation-qr.md) — accessible aux comptes `EMPLOYE`
/// depuis une tâche de dépôt/récupération. `clientId`/`lieuId` (dérivés de l'arrêt de la tâche
/// par l'appelant) déterminent quelles observations sont proposées ; l'incident reste toujours
/// disponible (rattaché à `tache.id`, seul champ de rattachement renseigné depuis le mobile).
class CaptureTerrainFormScreen extends StatefulWidget {
  const CaptureTerrainFormScreen({
    super.key,
    required this.tache,
    this.clientId,
    this.lieuId,
    this.libelleContexte,
  });

  final Tache tache;
  final String? clientId;
  final String? lieuId;

  /// Résumé lisible (trajet · arrêt) affiché sous le titre, purement informatif.
  final String? libelleContexte;

  @override
  State<CaptureTerrainFormScreen> createState() =>
      _CaptureTerrainFormScreenState();
}

class _CaptureTerrainFormScreenState extends State<CaptureTerrainFormScreen> {
  late _TypeCapture _type;
  CategorieObservationClient _categorieObservationClient =
      CategorieObservationClient.qualite;
  CategorieObservationLieu _categorieObservationLieu =
      CategorieObservationLieu.qualite;
  CategorieIncidentOperationnel _categorieIncident =
      CategorieIncidentOperationnel.retard;
  final _texteControleur = TextEditingController();
  final _coutControleur = TextEditingController();
  bool _enregistrement = false;

  List<_TypeCapture> get _typesDisponibles => [
    if (widget.clientId != null) _TypeCapture.observationClient,
    if (widget.lieuId != null) _TypeCapture.observationLieu,
    _TypeCapture.incident,
  ];

  @override
  void initState() {
    super.initState();
    _type = _typesDisponibles.first;
    _texteControleur.addListener(() => setState(() {}));
  }

  @override
  void dispose() {
    _texteControleur.dispose();
    _coutControleur.dispose();
    super.dispose();
  }

  Future<void> _soumettre() async {
    final texte = _texteControleur.text.trim();
    if (texte.isEmpty) return;

    setState(() => _enregistrement = true);
    final maintenant = DateTime.now();
    final provider = context.read<CaptureTerrainProvider>();
    final String? erreur;
    switch (_type) {
      case _TypeCapture.observationClient:
        erreur = await provider.creerObservationClient(
          widget.clientId!,
          ObservationClient(
            categorie: _categorieObservationClient,
            constateLe: maintenant,
            texte: texte,
            tacheId: widget.tache.id,
          ),
        );
      case _TypeCapture.observationLieu:
        erreur = await provider.creerObservationLieu(
          widget.lieuId!,
          ObservationLieu(
            categorie: _categorieObservationLieu,
            constateLe: maintenant,
            texte: texte,
            tacheId: widget.tache.id,
          ),
        );
      case _TypeCapture.incident:
        erreur = await provider.creerIncident(
          IncidentOperationnel(
            categorie: _categorieIncident,
            constateLe: maintenant,
            texte: texte,
            coutEstimeEur: double.tryParse(
              _coutControleur.text.trim().replaceAll(',', '.'),
            ),
            tacheId: widget.tache.id,
          ),
        );
    }
    if (!mounted) return;
    setState(() => _enregistrement = false);

    if (erreur == null) {
      Navigator.of(context).pop();
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Signalement envoyé.')),
      );
    } else {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(erreur)));
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Signaler')),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(20, 16, 20, 32),
        children: [
          if (widget.libelleContexte != null) ...[
            Text(
              widget.libelleContexte!,
              style: const TextStyle(
                color: CubiqqColors.textSecondary,
                fontSize: 13,
              ),
            ),
            const SizedBox(height: 12),
          ],
          if (_typesDisponibles.length > 1) ...[
            _sectionHeader('QUOI SIGNALER'),
            const SizedBox(height: 8),
            SegmentedButton<_TypeCapture>(
              segments: [
                if (widget.clientId != null)
                  const ButtonSegment(
                    value: _TypeCapture.observationClient,
                    label: Text('Client'),
                  ),
                if (widget.lieuId != null)
                  const ButtonSegment(
                    value: _TypeCapture.observationLieu,
                    label: Text('Lieu'),
                  ),
                const ButtonSegment(
                  value: _TypeCapture.incident,
                  label: Text('Incident'),
                ),
              ],
              selected: {_type},
              onSelectionChanged: (selection) =>
                  setState(() => _type = selection.first),
            ),
            const SizedBox(height: 20),
          ],
          _sectionHeader('CATÉGORIE'),
          const SizedBox(height: 8),
          _construireSelecteurCategorie(),
          const SizedBox(height: 20),
          _sectionHeader('DESCRIPTION'),
          const SizedBox(height: 8),
          TextFormField(
            key: const Key('texte_capture_terrain'),
            controller: _texteControleur,
            maxLines: 4,
            decoration: const InputDecoration(
              hintText: 'Décrivez ce que vous constatez...',
            ),
          ),
          if (_type == _TypeCapture.incident) ...[
            const SizedBox(height: 20),
            _sectionHeader('COÛT ESTIMÉ (optionnel)'),
            const SizedBox(height: 8),
            TextFormField(
              key: const Key('cout_capture_terrain'),
              controller: _coutControleur,
              keyboardType: const TextInputType.numberWithOptions(decimal: true),
              decoration: const InputDecoration(hintText: '0', suffixText: '€'),
            ),
          ],
          const SizedBox(height: 24),
          ElevatedButton(
            onPressed: (!_enregistrement && _texteControleur.text.trim().isNotEmpty)
                ? _soumettre
                : null,
            child: _enregistrement
                ? const SizedBox(
                    width: 20,
                    height: 20,
                    child: CircularProgressIndicator(
                      color: Colors.white,
                      strokeWidth: 2,
                    ),
                  )
                : const Text('Envoyer le signalement'),
          ),
        ],
      ),
    );
  }

  Widget _sectionHeader(String titre) => Text(
    titre,
    style: const TextStyle(
      fontSize: 13,
      fontWeight: FontWeight.w800,
      color: CubiqqColors.textSecondary,
      letterSpacing: 0.5,
    ),
  );

  Widget _construireSelecteurCategorie() {
    switch (_type) {
      case _TypeCapture.observationClient:
        return DropdownButtonFormField<CategorieObservationClient>(
          key: const Key('categorie_observation_client'),
          initialValue: _categorieObservationClient,
          items: CategorieObservationClient.values
              .map(
                (c) => DropdownMenuItem(value: c, child: Text(c.libelle)),
              )
              .toList(),
          onChanged: (valeur) {
            if (valeur != null) {
              setState(() => _categorieObservationClient = valeur);
            }
          },
        );
      case _TypeCapture.observationLieu:
        return DropdownButtonFormField<CategorieObservationLieu>(
          key: const Key('categorie_observation_lieu'),
          initialValue: _categorieObservationLieu,
          items: CategorieObservationLieu.values
              .map(
                (c) => DropdownMenuItem(value: c, child: Text(c.libelle)),
              )
              .toList(),
          onChanged: (valeur) {
            if (valeur != null) {
              setState(() => _categorieObservationLieu = valeur);
            }
          },
        );
      case _TypeCapture.incident:
        return DropdownButtonFormField<CategorieIncidentOperationnel>(
          key: const Key('categorie_incident'),
          initialValue: _categorieIncident,
          items: CategorieIncidentOperationnel.values
              .map(
                (c) => DropdownMenuItem(value: c, child: Text(c.libelle)),
              )
              .toList(),
          onChanged: (valeur) {
            if (valeur != null) {
              setState(() => _categorieIncident = valeur);
            }
          },
        );
    }
  }
}
