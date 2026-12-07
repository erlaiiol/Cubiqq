import { useState, type FormEvent } from "react";
import { Navigate } from "react-router-dom";
import { ApiError } from "../api/client";
import { useAuth } from "../auth/AuthContext";

export function LoginPage() {
  const { statut, connecter } = useAuth();
  const [email, setEmail] = useState("");
  const [motDePasse, setMotDePasse] = useState("");
  const [erreur, setErreur] = useState<string | null>(null);
  const [envoiEnCours, setEnvoiEnCours] = useState(false);

  // Identifiants du compte de démonstration, injectés par `make demo-commerciale` via
  // `VITE_DEMO_EMAIL`/`VITE_DEMO_MOT_DE_PASSE` (voir Makefile) — vides en dev/prod, le bouton de
  // connexion en un clic ne s'affiche donc que pour cette démo. Même principe que
  // `app/lib/screens/login_screen.dart` côté mobile (`DEMO_EMAIL`/`DEMO_MOT_DE_PASSE`). Lus ici
  // (pas au niveau module) pour rester réactifs à `import.meta.env` dans les tests.
  const demoEmail = (import.meta.env.VITE_DEMO_EMAIL as string | undefined) ?? "";
  const demoMotDePasse = (import.meta.env.VITE_DEMO_MOT_DE_PASSE as string | undefined) ?? "";

  if (statut === "authentifie") {
    return <Navigate to="/camions" replace />;
  }

  async function soumettre(evenement: FormEvent<HTMLFormElement>): Promise<void> {
    evenement.preventDefault();
    setErreur(null);
    setEnvoiEnCours(true);
    try {
      await connecter(email, motDePasse);
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Connexion impossible.");
    } finally {
      setEnvoiEnCours(false);
    }
  }

  async function connexionDemo(): Promise<void> {
    setErreur(null);
    setEnvoiEnCours(true);
    try {
      await connecter(demoEmail, demoMotDePasse);
    } catch (exc) {
      setErreur(exc instanceof ApiError ? exc.message : "Connexion impossible.");
    } finally {
      setEnvoiEnCours(false);
    }
  }

  return (
    <div className="page-connexion">
      <form onSubmit={soumettre}>
        <h1>Cubiqq</h1>
        <p className="page-connexion__sous-titre">App web manager</p>
        <label htmlFor="champ-email">Email</label>
        <input
          id="champ-email"
          type="email"
          autoComplete="username"
          value={email}
          onChange={(evenement) => setEmail(evenement.target.value)}
          required
        />
        <label htmlFor="champ-mot-de-passe">Mot de passe</label>
        <input
          id="champ-mot-de-passe"
          type="password"
          autoComplete="current-password"
          value={motDePasse}
          onChange={(evenement) => setMotDePasse(evenement.target.value)}
          required
        />
        {erreur && (
          <p role="alert" className="message-erreur">
            {erreur}
          </p>
        )}
        <button type="submit" disabled={envoiEnCours}>
          {envoiEnCours ? "Connexion..." : "Se connecter"}
        </button>
        {demoEmail && demoMotDePasse && (
          <>
            <p className="page-connexion__separateur">DÉMONSTRATION</p>
            <button type="button" disabled={envoiEnCours} onClick={connexionDemo}>
              Découvrir avec le compte démo
            </button>
          </>
        )}
      </form>
    </div>
  );
}
