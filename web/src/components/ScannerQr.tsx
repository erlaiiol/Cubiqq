import { Html5Qrcode } from "html5-qrcode";
import { useEffect, useId, useRef, useState } from "react";

interface ScannerQrProps {
  /** Appelé avec le texte décodé du QR (un `trajet_id`, voir
   * docs/phase/phase-41-capture-terrain-validation-qr.md — le QR est un pointeur, jamais un
   * transport de données, donc toujours une simple chaîne). */
  onScan: (decodedText: string) => void;
}

/** Lecture QR par webcam (voir docs/phase/phase-41-capture-terrain-validation-qr.md) — le QR est
 * affiché sur le mobile de l'employé à la clôture d'un trajet, scanné ici côté web manager pour
 * ouvrir directement l'écran "à valider" filtré sur ce trajet. Aucune librairie de lecture QR
 * n'existait côté web avant cette phase (`qrcode`, utilisé par `ComptesEquipePage.tsx`, ne fait
 * que générer un QR, jamais le lire) — `html5-qrcode` ajouté à cet effet.
 *
 * La caméra est démarrée au montage et **doit** être arrêtée/libérée au démontage (`stop()` puis
 * `clear()`) — sans quoi le flux webcam continue de tourner en arrière-plan même après que ce
 * composant a disparu de l'écran. */
export function ScannerQr({ onScan }: ScannerQrProps) {
  // `useId` peut contenir des `:` (non valides comme id DOM utilisé par `html5-qrcode` pour
  // cibler l'élément de rendu) — remplacés par des `-`.
  const elementId = `scanner-qr-${useId().replace(/:/g, "-")}`;
  const [erreur, setErreur] = useState<string | null>(null);
  // Toujours la dernière version de `onScan` sans redémarrer le scanner à chaque rendu (`start`
  // n'est appelé qu'une fois au montage, voir effet ci-dessous).
  const onScanRef = useRef(onScan);
  onScanRef.current = onScan;

  useEffect(() => {
    const scanner = new Html5Qrcode(elementId);
    setErreur(null);

    scanner
      .start(
        { facingMode: "environment" },
        { fps: 10, qrbox: 250 },
        (decodedText) => onScanRef.current(decodedText),
        undefined,
      )
      .catch(() => {
        setErreur(
          "Impossible d'accéder à la caméra (autorisation refusée ou aucune caméra détectée). " +
            "Utilisez la sélection manuelle du trajet ci-dessous.",
        );
      });

    return () => {
      // `stop()` échoue silencieusement si la caméra n'a jamais démarré (permission refusée,
      // ou démontage avant la résolution de `start()`) — capturé pour ne jamais laisser un flux
      // webcam actif ni une promesse rejetée non gérée.
      scanner
        .stop()
        .then(() => scanner.clear())
        .catch(() => {});
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [elementId]);

  return (
    <div className="scanner-qr">
      <div id={elementId} className="scanner-qr__zone" />
      {erreur && (
        <p role="alert" className="message-erreur">
          {erreur}
        </p>
      )}
    </div>
  );
}
