import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";

// Onglets livrés en phase 36 (voir docs/phase/phase-36-app-web-parite-manager.md). "Employés"
// n'était pas listé dans le périmètre technique initial mais s'est révélé nécessaire à la
// vérification du code réel : Flutter a un écran Employés (CRUD + habilitations/
// indisponibilités, phase 31) que la parité manager doit couvrir, et Missions/Tâches ont
// besoin de cette liste pour leurs sélecteurs.
const ONGLETS = [
  { chemin: "/camions", libelle: "Camions" },
  { chemin: "/produits", libelle: "Produits" },
  { chemin: "/boites", libelle: "Boîtes" },
  { chemin: "/blocs", libelle: "Blocs" },
  { chemin: "/clients", libelle: "Clients" },
  { chemin: "/lieux", libelle: "Lieux" },
  { chemin: "/journees", libelle: "Journées" },
  { chemin: "/employes", libelle: "Employés" },
  { chemin: "/missions", libelle: "Missions" },
  { chemin: "/pertes-a-valider", libelle: "Pertes à valider" },
  { chemin: "/a-valider", libelle: "À valider" },
  { chemin: "/comptes-equipe", libelle: "Comptes équipe" },
  { chemin: "/statistiques", libelle: "Statistiques" },
  { chemin: "/calculs", libelle: "Calculs" },
  { chemin: "/parametres", libelle: "Paramètres" },
];

export function AppLayout() {
  const { utilisateur, deconnecter } = useAuth();

  return (
    <div className="app-layout">
      <header className="app-layout__entete">
        <h1>Cubiqq</h1>
        <nav className="app-layout__onglets">
          {ONGLETS.map((onglet) => (
            <NavLink
              key={onglet.chemin}
              to={onglet.chemin}
              className={({ isActive }) => (isActive ? "onglet onglet--actif" : "onglet")}
            >
              {onglet.libelle}
            </NavLink>
          ))}
        </nav>
        <div className="app-layout__compte">
          <span>{utilisateur?.email}</span>
          <button type="button" onClick={deconnecter}>
            Déconnexion
          </button>
        </div>
      </header>
      <main className="app-layout__contenu">
        <Outlet />
      </main>
    </div>
  );
}
