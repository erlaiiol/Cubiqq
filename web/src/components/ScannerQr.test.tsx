import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ScannerQr } from "./ScannerQr";

// jsdom n'implémente ni `getUserMedia` ni le décodage vidéo réel — la vraie librairie ne doit
// jamais tourner en test, même précédent que `vi.mock("qrcode", ...)` dans
// `ComptesEquipePage.test.tsx` pour la génération de QR.
const { mockStart, mockStop, mockClear, mockConstructeur } = vi.hoisted(() => ({
  mockStart: vi.fn(),
  mockStop: vi.fn(),
  mockClear: vi.fn(),
  mockConstructeur: vi.fn(),
}));

vi.mock("html5-qrcode", () => ({
  Html5Qrcode: class {
    constructor(elementId: string) {
      mockConstructeur(elementId);
    }
    start = mockStart;
    stop = mockStop;
    clear = mockClear;
  },
}));

beforeEach(() => {
  vi.clearAllMocks();
  mockStart.mockResolvedValue(undefined);
  mockStop.mockResolvedValue(undefined);
  mockClear.mockResolvedValue(undefined);
});

afterEach(() => {
  cleanup();
});

describe("ScannerQr", () => {
  it("démarre la caméra au montage et déclenche onScan au décodage", async () => {
    const onScan = vi.fn();
    render(<ScannerQr onScan={onScan} />);

    await waitFor(() => expect(mockStart).toHaveBeenCalledTimes(1));
    expect(mockConstructeur).toHaveBeenCalledTimes(1);

    const callbackSucces = mockStart.mock.calls[0][2] as (texte: string) => void;
    callbackSucces("trajet-123");

    expect(onScan).toHaveBeenCalledWith("trajet-123");
  });

  it("affiche un message d'erreur visible si la caméra est inaccessible, sans planter", async () => {
    mockStart.mockRejectedValue(new Error("Permission denied"));

    render(<ScannerQr onScan={vi.fn()} />);

    expect(await screen.findByRole("alert")).toHaveTextContent(/caméra/i);
  });

  it("arrête et libère la caméra au démontage", async () => {
    const { unmount } = render(<ScannerQr onScan={vi.fn()} />);
    await waitFor(() => expect(mockStart).toHaveBeenCalledTimes(1));

    unmount();

    await waitFor(() => expect(mockStop).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(mockClear).toHaveBeenCalledTimes(1));
  });

  it("ne laisse pas de promesse rejetée non gérée si le démontage survient avant la fin du démarrage", async () => {
    let rejeter!: (raison: unknown) => void;
    mockStart.mockReturnValue(
      new Promise((_resolve, reject) => {
        rejeter = reject;
      }),
    );
    mockStop.mockRejectedValue(new Error("jamais démarré"));

    const { unmount } = render(<ScannerQr onScan={vi.fn()} />);
    unmount();
    rejeter(new Error("permission refusée après démontage"));

    // Si `stop()`/`start()` laissaient une rejection non gérée, vitest la ferait remonter comme
    // une erreur de test non liée à une assertion — l'absence de throw ici est la vérification.
    await waitFor(() => expect(mockStop).toHaveBeenCalledTimes(1));
  });
});
