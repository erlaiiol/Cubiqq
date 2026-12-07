/* Page de pilotage — démo commerciale Cubiqq (voir
   docs/phase/phase-39-demo-virtuelle-commerciale.md). Surplombe la stack réelle (API démo, web
   manager, app mobile Flutter en cible web) : chaque appel `fetch` ci-dessous touche la vraie
   API démo, jamais une donnée simulée. La navigation (suivant/précédent) ne fait avancer que la
   narration — les actions métier (créer le compte, clôturer le trajet, valider une capture...)
   restent de vraies interactions faites par le présentateur dans les iframes. */

(function () {
  "use strict";

  const STEPS = [
    {
      titre: "Gestion des données sur le web",
      app: "web",
      description:
        "Le manager gère sa flotte, ses blocs et son catalogue produits depuis l'app web dédiée — jamais depuis le mobile.",
      action:
        "Dans le web manager ci-contre, ouvrez <strong>Camions</strong>, <strong>Blocs</strong> ou <strong>Produits</strong> : chaque lecture/écriture y est un vrai appel à l'API démo (base <code>cubiqq_demo</code>).",
      diff: "« Deux interfaces, une par audience — jamais un seul client généraliste qui sert mal les deux usages. » (positioning.md)",
    },
    {
      titre: "Un entrepôt fictif prêt à l'emploi",
      app: "web",
      description:
        "Aucune saisie nécessaire pour démarrer : flotte, blocs et une semaine de missions sont déjà seedés en base.",
      action:
        "Ouvrez <strong>Missions</strong> ou <strong>Journées</strong> : la semaine dense (mission planifiée, en cours, terminée, camion complet…) vient de <code>scripts/seed_demo.py</code>, réellement inséré en base au démarrage.",
      diff: "« Intégré à l'opération réelle, pas un calculateur isolé. » (positioning.md)",
    },
    {
      titre: "Création d'un compte employé",
      app: "web",
      description:
        "Le manager provisionne un compte employé/intérimaire à la volée, sans inscription libre-service.",
      action: "",
      diff: "« Un manager qui gère depuis une app web dédiée, un exécutant terrain sur une app mobile recentrée. » (positioning.md)",
      rendu: rendreEtapeCompte,
    },
    {
      titre: "L'app mobile de l'employé : le trajet du jour",
      app: "mobile",
      description:
        "Connecté avec le compte créé à l'étape précédente, l'employé retrouve son trajet du jour, le contenu du camion et peut faire défiler le chargement arrêt par arrêt.",
      action:
        "Dans l'app mobile ci-contre, ouvrez la mission du jour (« Tournée Marseille », en cours) et faites défiler les arrêts — chaque écran est une vraie lecture de l'API avec ce compte employé.",
      diff: "« Terrain d'abord pour l'exécutant : plan, trajet du jour, en quelques secondes, sans formation. » (positioning.md)",
    },
    {
      titre: "Les fiches PDF, générées en direct",
      app: "mobile",
      description:
        "Fiche trajet (feuille de route) et fiche client sont deux documents imprimables générés à la volée, jamais pré-calculés.",
      action:
        "Depuis l'app mobile, ouvrez la fiche trajet et une fiche client d'un arrêt : chaque PDF est réellement généré par <code>GET /trajets/{id}/fiche-trajet.pdf</code> / <code>GET /arrets/{id}/fiche-client.pdf</code>.",
      diff: "« Rejeu arrêt par arrêt et plan expliqué — un niveau de transparence que les outils desk génériques n'offrent pas. » (positioning.md)",
    },
    {
      titre: "Clôture du trajet + saisie terrain",
      app: "mobile",
      description:
        "L'employé clôture le trajet et peut signaler, en quelques secondes, une observation client, une perte produit ou un incident opérationnel — sans effet immédiat sur le stock ou la marge.",
      action:
        "Dans l'app mobile, clôturez le trajet en cours puis utilisez « Signaler une perte »/la saisie terrain : la capture est réellement écrite en base en statut <code>DECLAREE</code>. Un QR (pointeur du trajet) s'affiche ensuite.",
      diff: "« Le calcul assiste, il ne bride jamais » — même logique appliquée à la saisie terrain : l'employé garde son autonomie de jugement, la validation reste au manager. (positioning.md)",
    },
    {
      titre: "Le manager valide (ou rejette) sur le web",
      app: "web",
      description:
        "De retour à l'entrepôt, le manager ouvre l'écran « À valider » du trajet et décide, ligne par ligne, d'entériner ou de rejeter chaque capture.",
      action:
        "Dans le web manager, ouvrez <strong>À valider</strong> (menu) puis sélectionnez le trajet clôturé à l'étape précédente — pas besoin de caméra ici, la sélection manuelle du trajet ouvre le même écran que le scan du QR affiché côté mobile. Validez une capture, rejetez-en une autre : observez l'effet réel (ou son absence) à l'étape suivante.",
      diff: "« Un plan peut être audité et expliqué, pas juste \"fait confiance\" à une boîte noire » — le mandat de validation du manager applique le même principe de traçabilité. (positioning.md)",
    },
    {
      titre: "La base réagit : stock, marge, historique",
      app: "web",
      description:
        "Les validations de l'étape précédente se répercutent immédiatement : stock décrémenté pour une perte validée, coût intégré à la marge pour un incident validé, observation visible dans l'historique client.",
      action:
        "Comparez le panneau d'état ci-dessous avant/après l'étape 7, puis ouvrez <strong>Produits</strong>, <strong>Statistiques</strong> ou <strong>Clients</strong> dans le web manager pour le confirmer dans l'interface elle-même.",
      diff: "« Intégré à l'opération réelle, pas un calculateur isolé. » (positioning.md)",
    },
    {
      titre: "Recommencer",
      app: "page",
      description:
        "La démo se boucle à volonté : le bouton ci-dessous vide la base de démo et rejoue le peuplement initial, sans redémarrage manuel en ligne de commande.",
      action:
        "Cliquez sur « ↺ Recommencer » (en haut de la page) pour repartir de l'étape 1 avec des données fraîches — l'API, le web manager et l'app mobile restent allumés pendant toute l'opération.",
      diff: "",
    },
  ];

  const etat = {
    config: null,
    jeton: null,
    etape: 1,
    managerToken: null,
    dernierProduits: null,
  };

  const els = {};

  function q(id) {
    return document.getElementById(id);
  }

  function initEls() {
    [
      "progression-texte",
      "barre-progression-remplie",
      "etiquette-app-active",
      "etape-titre",
      "etape-description",
      "etape-action",
      "etape-differenciation",
      "bouton-precedent",
      "bouton-suivant",
      "liste-etapes",
      "cadre-web-manager",
      "cadre-mobile",
      "iframe-web-manager",
      "iframe-mobile",
      "mobile-en-attente",
      "bouton-reset",
      "voile-reset",
      "voile-reset-message",
      "bouton-rafraichir-etat",
      "etat-corps",
      "etat-erreur",
      "etat-horodatage",
    ].forEach((id) => {
      els[id] = q(id);
    });
  }

  const LIBELLES_APP = {
    web: "Web manager actif",
    mobile: "App mobile active",
    page: "Page de pilotage",
  };

  function rendreListeEtapes() {
    els["liste-etapes"].innerHTML = "";
    STEPS.forEach((etapeInfo, index) => {
      const li = document.createElement("li");
      const numero = index + 1;
      li.textContent = `${numero}. ${etapeInfo.titre}`;
      if (numero === etat.etape) li.classList.add("active");
      if (numero < etat.etape) li.classList.add("faite");
      li.addEventListener("click", () => allerA(numero));
      els["liste-etapes"].appendChild(li);
    });
  }

  function rendreEtape() {
    const index = etat.etape - 1;
    const info = STEPS[index];

    els["progression-texte"].textContent = `Étape ${etat.etape}/${STEPS.length}`;
    els["barre-progression-remplie"].style.width = `${(etat.etape / STEPS.length) * 100}%`;
    els["etiquette-app-active"].textContent = LIBELLES_APP[info.app];
    els["etape-titre"].textContent = `${etat.etape}. ${info.titre}`;
    els["etape-description"].textContent = info.description;
    els["etape-differenciation"].textContent = info.diff;
    els["etape-differenciation"].hidden = !info.diff;

    if (typeof info.rendu === "function") {
      info.rendu(els["etape-action"]);
    } else {
      els["etape-action"].innerHTML = info.action;
    }

    els["bouton-precedent"].disabled = etat.etape === 1;
    els["bouton-suivant"].disabled = etat.etape === STEPS.length;

    els["cadre-web-manager"].classList.toggle("actif", info.app === "web");
    els["cadre-mobile"].classList.toggle("actif", info.app === "mobile");

    rendreListeEtapes();
  }

  function allerA(numero) {
    if (numero < 1 || numero > STEPS.length) return;
    etat.etape = numero;
    rendreEtape();
  }

  function suivant() {
    allerA(etat.etape + 1);
  }

  function precedent() {
    allerA(etat.etape - 1);
  }

  // --- Étape 3 : création réelle d'un compte employé provisionné -----------------------------

  function rendreEtapeCompte(conteneur) {
    if (etat.compteCree) {
      conteneur.innerHTML = `
        <p><strong>Compte créé.</strong> Identifiant : <code>${escapeHtml(etat.compteCree.identifiant)}</code></p>
        <p>Mot de passe : <code>${escapeHtml(etat.compteCree.motDePasse)}</code></p>
        <p>Lien de connexion (fonctionne aussi tel quel sur un vrai téléphone) :<br />
          <code class="lien-connexion">${escapeHtml(etat.compteCree.lienConnexion)}</code></p>
        <div id="qr-compte" class="qr-compte"></div>
        <p class="astuce">L'app mobile ci-contre s'est connectée automatiquement avec ce compte
          (même appel <code>/auth/lien/{jeton}</code> que le scan du QR, injecté directement
          puisque les deux apps partagent cet écran).</p>
      `;
      dessinerQr(q("qr-compte"), etat.compteCree.lienConnexion);
      return;
    }

    conteneur.innerHTML = `
      <form id="form-compte-employe">
        <label class="champ">
          Libellé (optionnel)
          <input type="text" id="champ-libelle-compte" placeholder="Ex. Intérimaire du jour" maxlength="120" />
        </label>
        <label class="champ">
          Durée de validité
          <select id="champ-duree-compte">
            <option value="1">1 jour (intérimaire)</option>
            <option value="7">7 jours</option>
            <option value="90" selected>90 jours (poste régulier)</option>
          </select>
        </label>
        <button type="submit" class="bouton bouton-primaire">Créer le compte employé (appel API réel)</button>
      </form>
      <p id="erreur-compte" class="etat-erreur" hidden></p>
    `;

    q("form-compte-employe").addEventListener("submit", async (evenement) => {
      evenement.preventDefault();
      const bouton = evenement.target.querySelector("button");
      const erreurEl = q("erreur-compte");
      erreurEl.hidden = true;
      bouton.disabled = true;
      bouton.textContent = "Création en cours…";
      try {
        const libelle = q("champ-libelle-compte").value.trim();
        const duree = Number(q("champ-duree-compte").value);
        const cree = await creerCompteEmploye(libelle || null, duree);
        etat.compteCree = {
          identifiant: cree.secrets.identifiant,
          motDePasse: cree.secrets.mot_de_passe,
          lienConnexion: cree.secrets.lien_connexion,
        };
        connecterAppMobile(cree.secrets.lien_connexion);
        rendreEtape();
      } catch (erreur) {
        erreurEl.textContent = `Échec de la création : ${erreur.message}`;
        erreurEl.hidden = false;
        bouton.disabled = false;
        bouton.textContent = "Créer le compte employé (appel API réel)";
      }
    });
  }

  function escapeHtml(valeur) {
    const div = document.createElement("div");
    div.textContent = valeur;
    return div.innerHTML;
  }

  function dessinerQr(cible, contenu) {
    if (!cible || typeof QRCode === "undefined") return;
    cible.innerHTML = "";
    new QRCode(cible, { text: contenu, width: 140, height: 140 });
  }

  async function creerCompteEmploye(libelle, dureeExpirationJours) {
    const reponse = await appelApi("/comptes-provisionnes", {
      method: "POST",
      body: JSON.stringify({ libelle, duree_expiration_jours: dureeExpirationJours }),
    });
    return reponse;
  }

  function extraireJeton(lienConnexion) {
    const segments = lienConnexion.split("/").filter(Boolean);
    return segments[segments.length - 1];
  }

  function connecterAppMobile(lienConnexion) {
    const jeton = extraireJeton(lienConnexion);
    if (!jeton) return;
    els["mobile-en-attente"].hidden = true;
    els["iframe-mobile"].hidden = false;
    els["iframe-mobile"].src = `${etat.config.mobileUrl}/?jeton=${encodeURIComponent(jeton)}`;
  }

  // --- Authentification manager (pour le panneau d'état + la création de compte) -------------

  async function connecterManager() {
    const corps = new URLSearchParams();
    corps.set("username", etat.config.demoEmail);
    corps.set("password", etat.config.demoMotDePasse);
    const reponse = await fetch(`${etat.config.apiBaseUrl}/auth/connexion`, {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: corps.toString(),
    });
    if (!reponse.ok) throw new Error(`connexion manager (${reponse.status})`);
    const jeton = await reponse.json();
    etat.managerToken = jeton.access_token;
  }

  async function appelApi(chemin, options) {
    options = options || {};
    const headers = Object.assign(
      { "Content-Type": "application/json", Authorization: `Bearer ${etat.managerToken}` },
      options.headers || {},
    );
    const reponse = await fetch(`${etat.config.apiBaseUrl}${chemin}`, {
      ...options,
      headers,
    });
    if (reponse.status === 401 && !options._reessaye) {
      await connecterManager();
      return appelApi(chemin, Object.assign({}, options, { _reessaye: true }));
    }
    if (!reponse.ok) {
      const detail = await reponse.text().catch(() => "");
      throw new Error(`${reponse.status} ${detail}`.trim());
    }
    return reponse.json();
  }

  // --- Panneau d'état : stock produits, lu en direct sur l'API démo --------------------------

  async function rafraichirEtat() {
    try {
      const produits = await appelApi("/produits");
      const parId = new Map(produits.map((p) => [p.id, p]));
      const corps = els["etat-corps"];
      corps.innerHTML = "";
      produits
        .slice()
        .sort((a, b) => a.nom.localeCompare(b.nom))
        .forEach((produit) => {
          const precedent = etat.dernierProduits ? etat.dernierProduits.get(produit.id) : null;
          const tr = document.createElement("tr");
          const delta = precedent ? produit.stock_total - precedent.stock_total : 0;
          let deltaTexte = "—";
          let classeDelta = "";
          if (delta > 0) {
            deltaTexte = `+${delta}`;
            classeDelta = "delta-hausse";
          } else if (delta < 0) {
            deltaTexte = `${delta}`;
            classeDelta = "delta-baisse";
          }
          tr.innerHTML = `<td>${escapeHtml(produit.nom)}</td><td>${produit.stock_total}</td><td class="${classeDelta}">${deltaTexte}</td>`;
          corps.appendChild(tr);
        });
      etat.dernierProduits = parId;
      els["etat-horodatage"].textContent = `Dernière lecture : ${new Date().toLocaleTimeString("fr-FR")}`;
      els["etat-erreur"].hidden = true;
    } catch (erreur) {
      els["etat-erreur"].textContent = `Lecture impossible : ${erreur.message}`;
      els["etat-erreur"].hidden = false;
    }
  }

  // --- Réinitialisation --------------------------------------------------------------------

  async function reinitialiser() {
    els["voile-reset"].hidden = false;
    els["voile-reset-message"].textContent = "Réinitialisation de la base de démo en cours…";
    try {
      const reponse = await fetch("/reset", { method: "POST" });
      const resultat = await reponse.json();
      if (!resultat.ok) throw new Error(resultat.erreur || "échec inconnu");

      etat.compteCree = null;
      etat.dernierProduits = null;
      els["iframe-mobile"].hidden = true;
      els["iframe-mobile"].src = "about:blank";
      els["mobile-en-attente"].hidden = false;
      els["iframe-web-manager"].src = etat.config.webManagerUrl;

      await connecterManager();
      await rafraichirEtat();
      allerA(1);
    } catch (erreur) {
      els["voile-reset-message"].textContent = `Échec de la réinitialisation : ${erreur.message}`;
      await new Promise((resolve) => setTimeout(resolve, 3000));
    } finally {
      els["voile-reset"].hidden = true;
    }
  }

  // --- Démarrage -----------------------------------------------------------------------------

  async function demarrer() {
    initEls();
    const reponse = await fetch("/config");
    etat.config = await reponse.json();

    els["iframe-web-manager"].src = etat.config.webManagerUrl;

    els["bouton-precedent"].addEventListener("click", precedent);
    els["bouton-suivant"].addEventListener("click", suivant);
    els["bouton-reset"].addEventListener("click", reinitialiser);
    els["bouton-rafraichir-etat"].addEventListener("click", rafraichirEtat);
    document.addEventListener("keydown", (evenement) => {
      if (evenement.target.tagName === "INPUT" || evenement.target.tagName === "SELECT") return;
      if (evenement.key === "ArrowRight") suivant();
      if (evenement.key === "ArrowLeft") precedent();
    });

    rendreEtape();

    try {
      await connecterManager();
      await rafraichirEtat();
      setInterval(rafraichirEtat, 5000);
    } catch (erreur) {
      els["etat-erreur"].textContent = `Connexion au compte démo impossible : ${erreur.message}`;
      els["etat-erreur"].hidden = false;
    }
  }

  demarrer();
})();
