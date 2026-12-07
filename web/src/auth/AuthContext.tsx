import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { connecter as connecterApi, effacerJeton, jetonStocke, lireProfil, stockerJeton } from "../api/auth";
import { definirJeton } from "../api/client";
import type { Utilisateur } from "../api/types";

export type StatutAuth = "chargement" | "authentifie" | "non_authentifie";

interface AuthContextValeur {
  statut: StatutAuth;
  utilisateur: Utilisateur | null;
  connecter: (email: string, motDePasse: string) => Promise<void>;
  deconnecter: () => void;
}

const AuthContext = createContext<AuthContextValeur | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [statut, setStatut] = useState<StatutAuth>("chargement");
  const [utilisateur, setUtilisateur] = useState<Utilisateur | null>(null);

  useEffect(() => {
    const jeton = jetonStocke();
    if (!jeton) {
      setStatut("non_authentifie");
      return;
    }
    // Un jeton en `localStorage` peut être expiré ou révoqué depuis la dernière visite —
    // `/auth/moi` sert ici de vérification, pas seulement de lecture de profil.
    definirJeton(jeton);
    lireProfil()
      .then((profil) => {
        setUtilisateur(profil);
        setStatut("authentifie");
      })
      .catch(() => {
        effacerJeton();
        setStatut("non_authentifie");
      });
  }, []);

  async function connecter(email: string, motDePasse: string): Promise<void> {
    const jeton = await connecterApi(email, motDePasse);
    stockerJeton(jeton);
    const profil = await lireProfil();
    setUtilisateur(profil);
    setStatut("authentifie");
  }

  function deconnecter(): void {
    effacerJeton();
    setUtilisateur(null);
    setStatut("non_authentifie");
  }

  return (
    <AuthContext.Provider value={{ statut, utilisateur, connecter, deconnecter }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValeur {
  const contexte = useContext(AuthContext);
  if (!contexte) {
    throw new Error("useAuth doit être appelé à l'intérieur d'un AuthProvider.");
  }
  return contexte;
}
