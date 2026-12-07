"""Fixtures de test : base PostgreSQL réelle dédiée aux tests (voir development-rules.md —
ne jamais faire confiance à une simulation pour valider le comportement réel de la base).
Chaque test s'exécute dans une transaction annulée à la fin, pour rester isolé et rapide.
"""

from __future__ import annotations

from collections.abc import Generator

import psycopg
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from api.database import Base, get_db
from api.main import app
from api.models import EntrepriseORM, RoleUtilisateur, Utilisateur
from api.security import creer_jeton_acces, hacher_mot_de_passe

_DATABASE_URL_ADMIN = "postgresql://cubiqq:cubiqq@localhost:5432/cubiqq"
_TEST_DATABASE_NAME = "cubiqq_test"
_TEST_DATABASE_URL = f"postgresql+psycopg://cubiqq:cubiqq@localhost:5432/{_TEST_DATABASE_NAME}"


@pytest.fixture(scope="session", autouse=True)
def _base_de_test() -> Generator[None]:
    with psycopg.connect(_DATABASE_URL_ADMIN, autocommit=True) as connexion:
        connexion.execute(f"DROP DATABASE IF EXISTS {_TEST_DATABASE_NAME}")
        connexion.execute(f"CREATE DATABASE {_TEST_DATABASE_NAME}")

    test_engine = create_engine(_TEST_DATABASE_URL)
    Base.metadata.create_all(test_engine)
    test_engine.dispose()
    yield


@pytest.fixture
def db_session() -> Generator[Session]:
    engine = create_engine(_TEST_DATABASE_URL)
    connexion = engine.connect()
    transaction = connexion.begin()
    session_locale = sessionmaker(bind=connexion, autoflush=False, autocommit=False)
    session = session_locale()

    yield session

    session.close()
    transaction.rollback()
    connexion.close()
    engine.dispose()


@pytest.fixture
def client(db_session: Session) -> Generator[TestClient]:
    def _get_db_de_test() -> Generator[Session]:
        yield db_session

    app.dependency_overrides[get_db] = _get_db_de_test
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _nouveau_client(db_session: Session) -> TestClient:
    """Un `TestClient` indépendant lié à la même session de base — utilisé par
    `en_tant_que_responsable`/`en_tant_qu_employe` pour que chaque rôle ait ses propres
    en-têtes d'authentification (partager le `client` mutable entre les deux ferait que le
    dernier jeton défini écrase l'autre, les deux fixtures étant mises en cache pour le test).
    """

    def _get_db_de_test() -> Generator[Session]:
        yield db_session

    app.dependency_overrides[get_db] = _get_db_de_test
    return TestClient(app)


@pytest.fixture
def entreprise(db_session: Session) -> EntrepriseORM:
    """L'entreprise cliente utilisée par la plupart des tests (voir
    [phase 24](../../docs/phase/phase-24-multi-tenant-fondations.md)) — `autre_entreprise`
    ci-dessous sert spécifiquement aux tests d'isolation cross-tenant.
    """
    entreprise = EntrepriseORM(nom="Acme Logistique", actif=True)
    db_session.add(entreprise)
    db_session.flush()
    return entreprise


@pytest.fixture
def autre_entreprise(db_session: Session) -> EntrepriseORM:
    """Une seconde entreprise cliente, distincte de `entreprise` — sert de "compte B" dans les
    tests d'isolation cross-tenant (un compte de cette entreprise ne doit jamais lire ni
    modifier une ressource de `entreprise`, voir
    [phase 24](../../docs/phase/phase-24-multi-tenant-fondations.md))."""
    entreprise = EntrepriseORM(nom="Concurrence SAS", actif=True)
    db_session.add(entreprise)
    db_session.flush()
    return entreprise


def _creer_utilisateur(
    db_session: Session, role: RoleUtilisateur, entreprise_id: object, suffixe: str = ""
) -> tuple[Utilisateur, str]:
    domaine = "plateforme-cubiqq.fr" if role == RoleUtilisateur.ADMIN else "acme-logistique.fr"
    utilisateur = Utilisateur(
        email=f"{role.value}{suffixe}@{domaine}",
        mot_de_passe_hache=hacher_mot_de_passe("mot-de-passe-test"),
        role=role,
        entreprise_id=entreprise_id,
    )
    db_session.add(utilisateur)
    db_session.flush()
    jeton = creer_jeton_acces(utilisateur.id, utilisateur.entreprise_id)
    return utilisateur, jeton


@pytest.fixture
def responsable(
    db_session: Session, entreprise: EntrepriseORM
) -> tuple[Utilisateur, str]:
    return _creer_utilisateur(db_session, RoleUtilisateur.RESPONSABLE_LOGISTIQUE, entreprise.id)


@pytest.fixture
def employe(db_session: Session, entreprise: EntrepriseORM) -> tuple[Utilisateur, str]:
    return _creer_utilisateur(db_session, RoleUtilisateur.EMPLOYE, entreprise.id)


@pytest.fixture
def admin(db_session: Session) -> tuple[Utilisateur, str]:
    return _creer_utilisateur(db_session, RoleUtilisateur.ADMIN, None)


@pytest.fixture
def autre_responsable(
    db_session: Session, autre_entreprise: EntrepriseORM
) -> tuple[Utilisateur, str]:
    """Un responsable logistique de `autre_entreprise` — le compte "B" des tests d'isolation
    cross-tenant."""
    return _creer_utilisateur(
        db_session, RoleUtilisateur.RESPONSABLE_LOGISTIQUE, autre_entreprise.id, suffixe="-autre"
    )


@pytest.fixture
def en_tant_que_responsable(
    db_session: Session, responsable: tuple[Utilisateur, str]
) -> TestClient:
    _, jeton = responsable
    test_client = _nouveau_client(db_session)
    test_client.headers["Authorization"] = f"Bearer {jeton}"
    return test_client


@pytest.fixture
def en_tant_qu_employe(db_session: Session, employe: tuple[Utilisateur, str]) -> TestClient:
    _, jeton = employe
    test_client = _nouveau_client(db_session)
    test_client.headers["Authorization"] = f"Bearer {jeton}"
    return test_client


@pytest.fixture
def en_tant_qu_admin(db_session: Session, admin: tuple[Utilisateur, str]) -> TestClient:
    _, jeton = admin
    test_client = _nouveau_client(db_session)
    test_client.headers["Authorization"] = f"Bearer {jeton}"
    return test_client


@pytest.fixture
def en_tant_que_autre_responsable(
    db_session: Session, autre_responsable: tuple[Utilisateur, str]
) -> TestClient:
    _, jeton = autre_responsable
    test_client = _nouveau_client(db_session)
    test_client.headers["Authorization"] = f"Bearer {jeton}"
    return test_client
